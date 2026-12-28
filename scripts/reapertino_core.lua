-- Shared code of the "Logic keys" scripts. Each reapertino_*.lua file next to it calls one function of this module.
-- Rules: no dialogs; every change of the project is one named undo step (REAPER counts selections as such a change
-- too, see Preferences > Undo); moving the playhead or the locators, zooming and opening windows
-- make none. The small script files call L.begin
-- first, see there.
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
-- global: a panel needs to know when its key was pressed, and its files can take long to load
reapertino_started = r.time_precise()
local L = {}
local EXT = "ReaPertino"

-- every command begins here. reaper.defer: only with it does REAPER add no step "ReaScript: Run" of
-- its own, which would also throw Redo away.
-- set_action_options(3) belongs to it: a held key starts the script while it still runs for this
-- moment. REAPER would open its "task control"
-- window; so it ends the first run and starts the next one, but does not tell that one about the
-- key. The first run leaves word
local pressed
function L.begin()
  pressed = select(8, r.get_action_context()) or ""
  if pressed == "" then
    pressed = r.GetExtState("ReaPertinoLive", "again")
  end
  r.DeleteExtState("ReaPertinoLive", "again", false)
  local over = false
  r.set_action_options(3)
  r.defer(function()
    over = true
  end)
  r.atexit(function()
    if not over then
      r.SetExtState("ReaPertinoLive", "again", pressed, false)
    end
  end)
end
-- helpers
-- ---------------------------------------------------------------------------------------------------------------
local function main(id)
  r.Main_OnCommand(id, 0)
end
local function on(id)
  return r.GetToggleCommandState(id) == 1
end
local function edit(name, fn) -- one undo step, also when fn fails
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local ok, res = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  r.UpdateArrange()
  -- nothing changed
  if ok and res == false then
    r.Undo_EndBlock2(0, "", 0)
    return
  end
  r.Undo_EndBlock2(0, "ReaPertino: " .. name, -1)
  if not ok then
    error(res, 0)
  end
end
local function view(fn) -- windows, zoom, track heights: no undo step
  if reapertino_compat.view then
    return reapertino_compat.view(fn)
  end
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local ok, res = xpcall(fn, debug.traceback)
  -- no name and flag 8: REAPER adds no "ReaScript: Run" either
  r.PreventUIRefresh(-1)
  r.Undo_EndBlock2(0, "", 8)
  if not ok then
    error(res, 0)
  end
end
-- no step "ReaScript: Run" for a command that changes nothing in the project
local function quiet()
  if reapertino_compat.view then
    return reapertino_compat.view(function() end)
  end
  r.Undo_BeginBlock2(0)
  r.Undo_EndBlock2(0, "", 0)
end
local function tell(s) -- a hint instead of a change
  -- the helper takes it away again
  quiet()
  local x, y = r.GetMousePosition()
  r.TrackCtl_SetToolTip(s, x + 12, y + 12, true)
  r.SetExtState("ReaPertinoLive", "Tip", tostring(r.time_precise()), false)
end
-- cut, copy and delete follow the last click; this points them at the regions
local function arrange_focus()
  r.SetCursorContext(1, nil)
end
-- the selected regions; by track, because GetSelectedMediaItem gets slow with thousands
local function items()
  local o, n = {}, r.CountSelectedMediaItems(0)
  if n == 0 then
    return o
  end
  if n < 50 then
    for i = 0, n - 1 do
      o[#o + 1] = r.GetSelectedMediaItem(0, i)
    end
    return o
  end
  for i = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, i)
    for k = 0, r.CountTrackMediaItems(t) - 1 do
      local it = r.GetTrackMediaItem(t, k)
      if r.IsMediaItemSelected(it) then
        o[#o + 1] = it
      end
    end
  end
  return o
end
local function tracks()
  local t = {}
  for i = 0, r.CountSelectedTracks(0) - 1 do
    t[#t + 1] = r.GetSelectedTrack(0, i)
  end
  return t
end
local function all_tracks()
  local t = {}
  for i = 0, r.CountTracks(0) - 1 do
    t[#t + 1] = r.GetTrack(0, i)
  end
  return t
end
local function track_items(t)
  local o = {}
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    o[#o + 1] = r.GetTrackMediaItem(t, i)
  end
  return o
end
local function pos(it)
  return r.GetMediaItemInfo_Value(it, "D_POSITION")
end
local function len(it)
  return r.GetMediaItemInfo_Value(it, "D_LENGTH")
end
local function track_of(it)
  return r.GetMediaItem_Track(it)
end
local function locked(it)
  return math.floor(r.GetMediaItemInfo_Value(it, "C_LOCK")) & 1 == 1
end
local function free_items()
  local o = {}
  for _, it in ipairs(items()) do
    if not locked(it) then
      o[#o + 1] = it
    end
  end
  return o
end
-- regions grouped with these ones (when REAPER's item grouping is on): {[region] = its regions that
-- are not in the list}
local function followers(list)
  local o, ids, seen = {}, {}, {}
  if not on(1156) then
    return o
  end
  for _, it in ipairs(list) do
    local g = r.GetMediaItemInfo_Value(it, "I_GROUPID")
    seen[it] = true
    if g > 0 and not ids[g] then
      ids[g] = it
      o[it] = {}
    end
  end
  if not next(ids) then
    return o
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local it = r.GetMediaItem(0, i)
    local a = ids[r.GetMediaItemInfo_Value(it, "I_GROUPID")]
    if a and not seen[it] and not locked(it) then
      table.insert(o[a], it)
    end
  end
  return o
end
local function with_group(list)
  local o = { table.unpack(list) }
  for _, f in pairs(followers(list)) do
    for _, it in ipairs(f) do
      o[#o + 1] = it
    end
  end
  return o
end
local function beside(it, dir) -- the next (1) or previous (-1) region on the same track
  local i = math.floor(r.GetMediaItemInfo_Value(it, "IP_ITEMNUMBER")) + dir
  return i >= 0 and r.GetTrackMediaItem(track_of(it), i) or nil
end
local function guid(t)
  return r.GetTrackGUID(t)
end
-- the playhead: play position while playing, else the edit cursor
local function cursor()
  if r.GetPlayState() & 1 == 1 then
    return r.GetPlayPosition()
  end
  return r.GetCursorPosition()
end
local function bar_at(t) -- number and start of the bar that holds time t
  local _, m = r.TimeMap2_timeToBeats(0, t + 1e-7)
  return m, r.TimeMap2_beatsToTime(0, 0, m)
end
local function bar_start(m)
  return r.TimeMap2_beatsToTime(0, 0, m)
end
local function round_bar(t)
  local m, a = bar_at(t)
  local b = bar_start(m + 1)
  return (t - a < b - t) and a or b
end
local function qn(t)
  return r.TimeMap2_timeToQN(0, t)
end
local function at_qn(q)
  return r.TimeMap2_QNToTime(0, q)
end
-- REAPER's commands work at the edit cursor. While playing, Logic's playhead is somewhere else:
-- they get it for a moment, the sound goes on
local function at_playhead(fn)
  if r.GetPlayState() & 1 == 0 then
    return fn()
  end
  local c = r.GetCursorPosition()
  r.SetEditCurPos2(0, r.GetPlayPosition(), false, false)
  local res = fn()
  r.SetEditCurPos2(0, c, false, false)
  return res
end
local function locators()
  local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  return a, b
end
local function set_locators(a, b)
  if b <= a then
    return
  end
  -- for the helper: this is no drag in the ruler
  r.SetExtState("ReaPertinoLive", "Locators", tostring(r.time_precise()), false)
  r.GetSet_LoopTimeRange2(0, true, true, a, b, false)
  -- linked: move the time selection too
  if on(40621) then
    r.GetSet_LoopTimeRange2(0, true, false, a, b, false)
  end
end
-- runs a command that works on the time selection with the cycle range, also when REAPER does not link the two
local function in_cycle(fn)
  local a, b = locators()
  if b <= a then
    return false
  end
  -- set again afterwards: cutting a section clears the range, Logic keeps the locators
  if on(40621) then
    r.GetSet_LoopTimeRange2(0, true, false, a, b, false)
    local res = fn()
    r.GetSet_LoopTimeRange2(0, true, false, a, b, false)
    return res
  end
  local x, y = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  r.GetSet_LoopTimeRange2(0, true, false, a, b, false)
  local res = fn()
  r.GetSet_LoopTimeRange2(0, true, false, x, y, false)
  return res
end
local function cycle_on()
  r.GetSetRepeatEx(0, 1)
end
-- last touched track, else the first selected, else the first
local function focused_track()
  local t = r.GetLastTouchedTrack()
  if t and t ~= r.GetMasterTrack(0) then
    return t
  end
  return r.GetSelectedTrack(0, 0) or r.GetTrack(0, 0)
end
local function razor() -- first start and last end of all razor areas, or nil
  local a, b
  for _, t in ipairs(all_tracks()) do
    local _, s = r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS", "", false)
    for x, y in s:gmatch('([%d%.]+) ([%d%.]+) "[^"]*"') do
      x, y = tonumber(x), tonumber(y)
      a = math.min(a or x, x)
      b = math.max(b or y, y)
    end
  end
  return a, b
end
local function midi_take(section)
  if section == 32060 or section == 32061 then
    local e = r.MIDIEditor_GetActive()
    return e and r.MIDIEditor_GetTake(e), e
  end
end
local function notes(tk) -- all notes as {i=, sel=, mute=, a=, b=, ch=, p=, v=}
  local o = {}
  local _, n = r.MIDI_CountEvts(tk)
  for i = 0, n - 1 do
    local _, s, m, a, b, c, p, v = r.MIDI_GetNote(tk, i)
    o[#o + 1] = { i = i, sel = s, mute = m, a = a, b = b, ch = c, p = p, v = v }
  end
  return o
end
-- before REAPER drops the razor areas itself: it makes a step "Clear razor edits"
local function no_marquee()
  for i = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, i)
    if select(2, r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS_EXT", "", false)) ~= "" then
      r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS_EXT", "", true)
    end
  end
end
function L.clear_marquee()
  view(no_marquee)
end
local function select_only(list)
  no_marquee()
  r.SelectAllMediaItems(0, false)
  for _, it in ipairs(list) do
    r.SetMediaItemSelected(it, true)
  end
end

-- not hidden. A track in a closed stack counts as shown, like in Select All
local function in_view(t)
  return r.GetMediaTrackInfo_Value(t, "B_SHOWINTCP") > 0
end
local function without_ripple(fn)
  local track, all = on(40310), on(40311)
  if not (track or all) then
    return fn()
  end
  main(40309)
  local ok, res = xpcall(fn, debug.traceback)
  main(all and 40311 or 40310)
  if not ok then
    error(res, 0)
  end
  return res
end
-- one region by itself, at x with REAPER's own command: no group, no ripple editing. The selection changes
local function alone(it, x, id)
  local g, c = r.GetMediaItemInfo_Value(it, "I_GROUPID"), r.GetCursorPosition()
  r.SetMediaItemInfo_Value(it, "I_GROUPID", 0)
  select_only({ it })
  r.SetEditCurPos2(0, x, false, false)
  without_ripple(function()
    main(id)
  end)
  r.SetEditCurPos2(0, c, false, false)
  r.SetMediaItemInfo_Value(it, "I_GROUPID", g)
end
-- the region starts at x, its sound stays where it is. REAPER's own trim: takes, their automation,
-- stretch markers and the snap point all fit afterwards
local function start_at(it, x)
  alone(it, x, 41305)
end
-- the region goes to x. REAPER's own move: the automation of the track goes along (menu Drag), and
-- over a change of tempo it keeps its beats
local function move_to(it, x)
  if math.abs(x - pos(it)) < 1e-9 then
    return
  end
  -- REAPER would put the snap point there
  local s = r.GetMediaItemInfo_Value(it, "D_SNAPOFFSET")
  r.SetMediaItemInfo_Value(it, "D_SNAPOFFSET", 0)
  alone(it, x, 41205)
  r.SetMediaItemInfo_Value(it, "D_SNAPOFFSET", s)
end
-- takes all points and automation items out of an envelope
-- keep: REAPER leaves one point behind, at the default (0 dB). It gets the level at the playhead,
-- so nothing jumps
local function empty_envelope(e, keep)
  local _, level = r.Envelope_Evaluate(
    e,
    r.GetPlayState() & 1 == 1 and r.GetPlayPosition() or r.GetCursorPosition(),
    0,
    0
  )
  -- the command takes all selected ones, also those of other lanes
  if r.CountAutomationItems(e) > 0 then
    local back, env = {}, r.GetSelectedEnvelope(0)
    for i = -1, r.CountTracks(0) - 1 do
      local t = i < 0 and r.GetMasterTrack(0) or r.GetTrack(0, i)
      for k = 0, r.CountTrackEnvelopes(t) - 1 do
        local x = r.GetTrackEnvelope(t, k)
        for n = 0, r.CountAutomationItems(x) - 1 do
          if x == e then
            r.GetSetAutomationItemInfo(x, n, "D_UISEL", 1, true)
          elseif r.GetSetAutomationItemInfo(x, n, "D_UISEL", 0, false) > 0 then
            back[#back + 1] = { x, n }
            r.GetSetAutomationItemInfo(x, n, "D_UISEL", 0, true)
          end
        end
      end
    end
    -- in a hidden line the command does nothing
    local ctx, _, v = r.GetCursorContext(), r.GetSetEnvelopeInfo_String(e, "VISIBLE", "", false)
    r.GetSetEnvelopeInfo_String(e, "VISIBLE", "1", true)
    r.SetCursorContext(2, e)
    main(42086)
    for _, q in ipairs(back) do
      r.GetSetAutomationItemInfo(q[1], q[2], "D_UISEL", 1, true)
    end
    -- the keys stay where they were
    r.GetSetEnvelopeInfo_String(e, "VISIBLE", v, true)
    r.SetCursorContext(env and ctx or ctx == 0 and 0 or 1, env)
  end
  r.DeleteEnvelopePointRange(e, -1e9, 1e9)
  if keep and r.CountEnvelopePoints(e) > 0 then
    r.SetEnvelopePoint(e, 0, 0, level, 0, 0, false, true)
  end
  r.Envelope_SortPoints(e)
end

-- transport, cycle, markers
-- -----------------------------------------------------------------------------------------------
-- U and Command-U: locators from the marquee (razor area), the selected regions or, in the piano
-- roll, the selected notes
function L.cycle_from_selection(rounded, section)
  view(function()
    local a, b
    local tk = midi_take(section)
    if tk then
      for _, n in ipairs(notes(tk)) do
        if n.sel then
          local x, y = r.MIDI_GetProjTimeFromPPQPos(tk, n.a), r.MIDI_GetProjTimeFromPPQPos(tk, n.b)
          a = math.min(a or x, x)
          b = math.max(b or y, y)
        end
      end
    else
      a, b = razor()
      if not a then
        for _, it in ipairs(items()) do
          local x, y = pos(it), pos(it) + len(it)
          a = math.min(a or x, x)
          b = math.max(b or y, y)
        end
      end
    end
    if not a then
      return false
    end
    if rounded then
      -- the nearest bars; when both ends go to the same one: the bar that holds the start
      local x, y = round_bar(a), round_bar(b)
      if y <= x then
        local m
        m, x = bar_at(a)
        y = bar_start(m + 1)
      end
      a, b = x, y
    end
    set_locators(a, b)
    cycle_on()
  end)
end
-- all markers and regions as sections {a, b}; a marker lasts until the next marker, region or the project end
local function sections()
  local m = {}
  local _, nm, nr = r.CountProjectMarkers(0)
  for i = 0, nm + nr - 1 do
    local _, isr, a, b = r.EnumProjectMarkers3(0, i)
    m[#m + 1] = { a = a, b = isr and b or nil }
  end
  table.sort(m, function(x, y)
    return x.a < y.a
  end)
  for i, s in ipairs(m) do
    if not s.b then
      for j = i + 1, #m do
        if m[j].a > s.a + 1e-6 then
          s.b = m[j].a
          break
        end
      end
      s.b = s.b or math.max(r.GetProjectLength(0), s.a)
      if s.b <= s.a + 1e-6 then
        s.b = bar_start(bar_at(s.a) + 1)
      end
    end
  end
  return m
end
-- dir: -1 previous, 0 the section at the playhead, 1 next. move: also move the playhead. cyc: also switch the cycle on
function L.marker_locators(dir, move, cyc)
  view(function()
    local c, m, hit = cursor(), sections(), nil
    if dir == 0 then
      for _, s in ipairs(m) do
        if s.a <= c + 1e-6 and c < s.b then
          hit = s
        end
      end
    elseif dir > 0 then
      for _, s in ipairs(m) do
        if s.a > c + 1e-6 then
          hit = s
          break
        end
      end
    else
      for _, s in ipairs(m) do
        if s.a < c - 1e-6 then
          hit = s
        end
      end
    end
    if not hit then
      return false
    end
    set_locators(hit.a, hit.b)
    if move then
      r.SetEditCurPos2(0, hit.a, true, true)
    end
    if cyc then
      cycle_on()
    end
  end)
end
function L.move_bars(n)
  local c = cursor()
  local m, a = bar_at(c)
  local t
  -- playing: time for the next press
  local late = r.GetPlayState() & 1 == 1 and math.min(0.4, (bar_start(m + 1) - a) / 2) or 1e-3
  -- inside a bar: its own start counts as one step
  if n < 0 and c - a > late then
    n = n + 1
  end
  t = bar_start(math.max(0, m + n))
  r.SetEditCurPos2(0, t, true, true)
end
-- where the mouse was when the right-click menu opened: time and track. The helper
-- reapertino_control_bar_state.lua notes the place, it does not follow the mouse while a menu is
-- open
local function click_place()
  local x, y = r.GetExtState("ReaPertinoLive", "Mouse"):match("^(-?%d+) (-?%d+)$")
  if not x then
    return
  end
  x, y = math.tointeger(tonumber(x)), math.tointeger(tonumber(y))
  local a = r.GetSet_ArrangeView2(0, false, x, x + 1, 0, 0)
  return math.max(0, a), (r.GetTrackFromPoint(x, y))
end
function L.region_here() -- one bar long, at the bar and on the track of the click
  local t, tr = click_place()
  t, tr = t or cursor(), tr or focused_track()
  if not tr or tr == r.GetMasterTrack(0) then
    return
  end
  edit("Create empty MIDI region", function()
    local m, a = bar_at(t)
    local b = bar_start(m + 1)
    -- only the free part of the bar
    for _, x in ipairs(track_items(tr)) do
      local p, q = pos(x), pos(x) + len(x)
      if p <= t and t < q then
        tell("There is already a region here")
        return false
      end
      if q <= t then
        a = math.max(a, q)
      else
        b = math.min(b, p)
      end
    end
    local it = r.CreateNewMIDIItemInProj(tr, a, b, false)
    if not it then
      return false
    end
    select_only({ it })
    r.SetOnlyTrackSelected(tr)
    arrange_focus()
  end)
end
-- a marker reaches to the next one, as in Logic: the one of the click is the last one before it
local function new_marker(t) -- on the nearest bar; one is enough there
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, rgn, p = r.EnumProjectMarkers2(0, i)
    if not rgn and math.abs(qn(p) - qn(t)) < 0.5 then
      tell("There is already a marker here")
      return
    end
  end
  edit("Create marker", function()
    r.AddProjectMarker2(0, false, t, 0, "", -1, 0)
  end)
end
function L.marker_here(what, at_cursor)
  local t = not at_cursor and click_place() or cursor()
  if what == "new" then
    new_marker(round_bar(t))
    return
  end
  local a, b = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  local near, id = nil, nil
  -- the index: numbers may occur twice
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, rgn, p = r.EnumProjectMarkers2(0, i)
    if not rgn and p <= t + (b - a) / 400 then
      near, id = p, i
    end
  end
  if not near then
    tell("There is no marker here")
    return
  end
  if what == "delete" then
    edit("Delete marker", function()
      return r.DeleteProjectMarkerByIndex(0, id)
    end)
    return
  end
  local c = r.GetCursorPosition()
  r.SetEditCurPos2(0, near, false, false)
  main(40614)
  r.SetEditCurPos2(0, c, false, false)
end
local function box_at(env, t) -- the automation item at this place, -1: the line itself
  local box = -1
  for i = 0, r.CountAutomationItems(env) - 1 do
    local p = r.GetSetAutomationItemInfo(env, i, "D_POSITION", 0, false)
    if p <= t and t < p + r.GetSetAutomationItemInfo(env, i, "D_LENGTH", 0, false) then
      box = i
    end
  end
  return box
end
function L.point_here() -- double click on an automation line: a new point on it
  if not r.APIExists("BR_GetMouseCursorContext_Envelope") then
    return
  end
  r.BR_GetMouseCursorContext()
  local env, take = r.BR_GetMouseCursorContext_Envelope()
  local t = r.BR_GetMouseCursorContext_Position()
  if not env or take or t < 0 then
    return
  end
  edit("Create automation point", function()
    local _, v = r.Envelope_Evaluate(env, t, 0, 0)
    local box = box_at(env, t)
    -- the rest of the line keeps its shape
    local ok, _, _, shape, tension =
      r.GetEnvelopePointEx(env, box, r.GetEnvelopePointByTimeEx(env, box, t))
    -- no other point stays selected, else they all move together
    main(40331)
    r.InsertEnvelopePointEx(env, box, t, v, ok and shape or 0, ok and tension or 0, true, false)
  end)
end
-- the marker list and the project bay take the keyboard when they open: the next keys would be typed into their filter
function L.window(id)
  main(id)
  if not on(id) then
    return
  end
  if r.BR_Win32_SetFocus then
    r.BR_Win32_SetFocus(r.GetMainHwnd())
  end
  arrange_focus()
end
-- while the cycle is on, playing and recording start at the left locator
local function to_cycle_start()
  local a, b = locators()
  if r.GetSetRepeatEx(0, -1) == 1 and b > a then
    r.SetEditCurPos2(0, a, false, false)
  end
end
function L.play(toggle)
  if r.GetPlayState() == 0 then
    -- a marquee is played from its start
    local a = razor()
    if a then
      r.SetEditCurPos2(0, a, false, false)
    else
      to_cycle_start()
    end
    main(1007)
  elseif toggle then
    main(40328) -- stop, the playhead stays here
  -- paused: go on
  elseif r.GetPlayState() & 2 == 2 then
    main(1007)
  end
end
-- autopunch records inside the time selection: that is the cycle range here
local function punch_range()
  local a, b = locators()
  if b > a and not on(40621) then
    r.GetSet_LoopTimeRange2(0, true, false, a, b, false)
  end
end
function L.record()
  if r.GetPlayState() & 4 == 0 then
    -- Logic records the selected track when you armed none yourself; REAPER would only show a
    -- warning. The tracks armed here are remembered: the next
    -- recording goes to the tracks selected then. No B_AUTO_RECARM for this: it disarms a track,
    -- and ends its take, as soon as another one is selected
    local ours, own, any, list = r.GetExtState("ReaPertinoLive", "Armed"), false, false, {}
    for _, t in ipairs(all_tracks()) do
      if r.GetMediaTrackInfo_Value(t, "I_RECARM") > 0 then
        any = true
        if ours:find(r.GetTrackGUID(t), 1, true) then
          list[#list + 1] = t
        elseif r.GetMediaTrackInfo_Value(t, "B_AUTO_RECARM") == 0 then
          own = true
        end
      end
    end
    local sel = tracks()
    if not any and #sel == 0 then
      return
    end
    if own or #sel > 0 then
      local off, new = {}, {}
      for _, t in ipairs(list) do
        if not r.IsTrackSelected(t) then
          off[#off + 1] = t
        end
      end
      if not own then
        for _, t in ipairs(sel) do
          if r.GetMediaTrackInfo_Value(t, "I_RECARM") == 0 then
            new[#new + 1] = t
          end
        end
      end
      if #off + #new > 0 then
        edit("Record enable", function()
          for _, t in ipairs(off) do
            r.SetMediaTrackInfo_Value(t, "I_RECARM", 0)
          end
          for _, t in ipairs(new) do
            r.SetMediaTrackInfo_Value(t, "I_RECARM", 1)
          end
        end)
      end
      local o = {}
      for _, t in ipairs(list) do
        if r.IsTrackSelected(t) then
          o[#o + 1] = r.GetTrackGUID(t)
        end
      end
      for _, t in ipairs(new) do
        o[#o + 1] = r.GetTrackGUID(t)
      end
      r.SetExtState("ReaPertinoLive", "Armed", table.concat(o), false)
    end
    if on(40076) then
      punch_range()
    end
  end
  -- with autopunch the punch range decides
  if r.GetPlayState() == 0 and not on(40076) then
    to_cycle_start()
  end
  main(1013)
end
-- first press stops and keeps the playhead, second press returns to the cycle start or the project start
function L.stop()
  if r.GetPlayState() ~= 0 then
    if r.GetPlayState() & 4 == 4 then
      main(1016)
    else
      main(40328)
    end
  else
    local a, b = locators()
    local t = (r.GetSetRepeatEx(0, -1) == 1 and b > a) and a or 0
    r.SetEditCurPos2(0, t, true, false)
  end
end
function L.play_from_selection()
  local a = razor()
  if not a then
    for _, it in ipairs(items()) do
      a = math.min(a or pos(it), pos(it))
    end
  end
  if a then
    r.SetEditCurPos2(0, a, false, true)
  end
  if r.GetPlayState() & 1 == 0 then
    main(1007)
  end
end
function L.play_from_left_edge()
  r.SetEditCurPos2(0, (r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)), false, true)
  if r.GetPlayState() & 1 == 0 then
    main(1007)
  end
end
function L.set_locator(which, rounded)
  view(function()
    local t = cursor()
    if rounded then
      t = round_bar(t)
    end
    local a, b = locators()
    local d = b > a and b - a or bar_start(bar_at(t) + 1) - t
    if which == "in" then
      a = t
      if b <= a then
        b = a + d
      end
    else
      b = t
      if b <= a then
        a = math.max(0, b - d)
      end
    end
    set_locators(a, b)
  end)
end
-- lengths count in beats, so bars stay bars when the tempo changes
function L.scale_locators(f)
  view(function()
    local a, b = locators()
    if b <= a then
      return false
    end
    set_locators(a, at_qn(qn(a) + (qn(b) - qn(a)) * f))
  end)
end
function L.shift_locators(dir)
  view(function()
    local a, b = locators()
    if b <= a then
      return false
    end
    local d = (qn(b) - qn(a)) * dir
    if qn(a) + d < -1e-6 then
      return false
    end
    set_locators(at_qn(qn(a) + d), at_qn(qn(b) + d))
  end)
end
-- does an edge of the marquee cut a region? If not, REAPER's commands would still leave a step for
-- nothing. An automation lane in it: true, its points are not looked at here
local function marquee_cuts()
  for _, t in ipairs(all_tracks()) do
    local _, s = r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS", "", false)
    for x, y, lane in s:gmatch('([%d%.]+) ([%d%.]+) "([^"]*)"') do
      if lane ~= "" then
        return true
      end
      for i = 0, r.CountTrackMediaItems(t) - 1 do
        local it = r.GetTrackMediaItem(t, i)
        local a = pos(it)
        local b = a + len(it)
        for _, e in ipairs({ tonumber(x), tonumber(y) }) do
          if e > a + 1e-6 and e < b - 1e-6 then
            return true
          end
        end
      end
    end
  end
  return false
end
-- commands of REAPER for the time selection, used for the cycle range. marquee: a marquee goes first
function L.cycle_command(id, name, marquee)
  -- REAPER would cut the regions of all tracks
  if marquee and not razor() and r.CountSelectedMediaItems(0) == 0 then
    tell("Select regions or a marquee first")
    return
  end
  local function regions()
    local o = {}
    for i = 0, r.CountMediaItems(0) - 1 do
      local it = r.GetMediaItem(0, i)
      o[#o + 1] = pos(it) .. " " .. len(it)
    end
    return table.concat(o, ",")
  end
  local function go()
    local before = marquee and regions()
    if marquee and razor() then
      if not marquee_cuts() then
        return false
      end
      arrange_focus()
      main(id)
    elseif in_cycle(function()
      main(id)
    end) == false then
      return false
    end
    -- no region was touched: no undo step
    if before == regions() then
      return false
    end
  end
  if name then
    edit(name, go)
  else
    view(go)
  end
end
function L.toggle_autopunch()
  if on(40076) then
    main(40252)
  else
    punch_range()
    main(40076)
  end
end
-- "tape mode" or "adds takes"
function L.toggle_replace()
  main(on(41186) and 41330 or 41186)
end
function L.marker_rounded()
  new_marker(round_bar(cursor()))
end
-- one arrangement marker (REAPER: region) as long as the marquee, or one for every selected region,
-- with its name and colour
function L.marker_selection()
  local a, b = razor()
  local have, new = {}, {}
  local function key(x, y)
    return string.format("%.4f %.4f", x, y)
  end
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, rgn, x, y = r.EnumProjectMarkers2(0, i)
    if rgn then
      have[key(x, y)] = true
    end
  end
  local function add(x, y, name, colour)
    if not have[key(x, y)] then
      have[key(x, y)] = true
      new[#new + 1] = { x, y, name, colour }
    end
  end
  if a then
    add(a, b, "", 0)
  else
    for _, it in ipairs(items()) do
      local tk = r.GetActiveTake(it)
      local c = r.GetDisplayedMediaItemColor(it)
      add(pos(it), pos(it) + len(it), tk and r.GetTakeName(tk) or "", c ~= 0 and c | 0x1000000 or 0)
    end
  end
  if #new == 0 then
    if not a and r.CountSelectedMediaItems(0) == 0 then
      tell("Select regions or a marquee first")
    end
    return
  end
  edit("Create marker for selection", function()
    for _, m in ipairs(new) do
      r.AddProjectMarker2(0, true, m[1], m[2], m[3], -1, m[4])
    end
  end)
end
function L.goto_marker() -- asks for the number
  quiet()
  local ok, s = r.GetUserInputs("Go to marker", 1, "Marker number:", "")
  local n = ok and tonumber(s)
  if not n then
    return
  end
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, rgn, p, _, _, id = r.EnumProjectMarkers2(0, i)
    if not rgn and id == n then
      r.SetEditCurPos2(0, p, true, true)
      return
    end
  end
  tell("There is no marker " .. s)
end
function L.goto_last_end() -- the end of the last region; markers behind it do not count
  quiet()
  local e = 0
  for i = 0, r.CountMediaItems(0) - 1 do
    local it = r.GetMediaItem(0, i)
    e = math.max(
      e,
      r.GetMediaItemInfo_Value(it, "D_POSITION") + r.GetMediaItemInfo_Value(it, "D_LENGTH")
    )
  end
  r.SetEditCurPos2(0, e, true, true)
end
-- clicks in the ruler and on the marquee. The place comes from the mouse itself: these run at the click
local function mouse_time(snap)
  local x, y = r.GetMousePosition()
  local a, b = r.GetSet_ArrangeView2(0, false, x, x + 1, 0, 0)
  a = math.max(0, a)
  return snap and on(1157) and r.SnapToGrid(0, a) or a, b - a, x, y
end
function L.marker_click() -- Option-click a marker: the playhead goes there
  quiet()
  local t, px = mouse_time()
  local best
  for i = 0, r.CountProjectMarkers(0) - 1 do
    local _, _, p = r.EnumProjectMarkers2(0, i)
    if p <= t + 6 * px then
      best = math.max(best or p, p)
    end
  end
  if best then
    r.SetEditCurPos2(0, best, false, true)
  end
end
-- a click on the cycle strip, the lowest part of the ruler: cycle on or off. Everywhere else the
-- playhead goes there
function L.ruler_click()
  quiet()
  local t, px, x, y = mouse_time()
  local a, b = locators()
  if b > a and t >= a and t <= b and r.BR_Win32_WindowFromPoint then
    local ok, _, top, _, low = r.BR_Win32_GetWindowRect(r.BR_Win32_WindowFromPoint(x, y))
    if ok and math.abs(low - y) <= (low - top) * 0.13 then
      r.GetSetRepeatEx(0, 1 - r.GetSetRepeatEx(0, -1))
      -- REAPER moves the playhead before it runs the script of a click; the helper knows its place
      local c = tonumber(r.GetExtState("ReaPertinoLive", "Cursor"))
      if c then
        r.SetEditCurPos2(0, c, false, false)
      end
      return
    end
  end
  r.SetEditCurPos2(0, (mouse_time(true)), false, true)
end
function L.goto_selection(which)
  local a, b = razor()
  if not a then
    for _, it in ipairs(items()) do
      a = math.min(a or pos(it), pos(it))
      b = math.max(b or 0, pos(it) + len(it))
    end
  end
  if a then
    r.SetEditCurPos2(0, which == "end" and b or a, true, true)
  end
end

-- tracks
-- ------------------------------------------------------------------------------------------------------------------
-- Option-S: no solo left; the next press brings the same solos back
function L.clear_recall_solo()
  edit("Clear/recall solo", function()
    local t = {}
    for _, tr in ipairs(all_tracks()) do
      local v = r.GetMediaTrackInfo_Value(tr, "I_SOLO")
      if v > 0 then
        t[#t + 1] = guid(tr) .. "=" .. math.floor(v)
      end
    end
    if #t > 0 then
      r.SetProjExtState(0, EXT, "solo", table.concat(t, " "))
      main(40340)
      return
    end
    local _, s = r.GetProjExtState(0, EXT, "solo")
    local any = false
    for _, tr in ipairs(all_tracks()) do
      local v = s:match(guid(tr):gsub("%p", "%%%0") .. "=(%d+)")
      if v then
        r.SetMediaTrackInfo_Value(tr, "I_SOLO", tonumber(v))
        any = true
      end
    end
    return any
  end)
end
-- solo for the tracks of the selected regions, and no other. When it is like that already: solo off
function L.solo_selected()
  edit("Solo tracks of selected regions", function()
    local want, same, any = {}, true, false
    for _, it in ipairs(items()) do
      want[track_of(it)] = true
    end
    for _, t in ipairs(all_tracks()) do
      local v = r.GetMediaTrackInfo_Value(t, "I_SOLO") > 0
      any = any or v
      if v ~= (want[t] or false) then
        same = false
      end
    end
    if not any and not next(want) then
      return false
    end
    for _, t in ipairs(all_tracks()) do
      local v = r.GetMediaTrackInfo_Value(t, "I_SOLO") > 0
      local w = not same and want[t] or false
      if v ~= w then
        r.SetMediaTrackInfo_Value(t, "I_SOLO", w and 2 or 0)
      end
    end
  end)
end
-- Command-D: same channel strip and settings, no regions, no automation
-- a new track gets a name and a colour as in Logic: "Audio 1" is blue, "Inst 1" is green
function L.dress_track(t, inst)
  local word, n = inst and "Inst" or "Audio", 0
  for _, x in ipairs(all_tracks()) do
    local _, s = r.GetTrackName(x)
    n = math.max(n, tonumber(s:match("^" .. word .. " (%d+)$") or 0))
  end
  r.GetSetMediaTrackInfo_String(t, "P_NAME", word .. " " .. math.floor(n + 1), true)
  r.SetTrackColor(t, inst and r.ColorToNative(58, 166, 85) or r.ColorToNative(52, 120, 212))
  r.SetMediaTrackInfo_Value(t, "I_RECMON", inst and 1 or 0)
end
L.NEW = {
  inst = "New software instrument track",
  midi = "New external MIDI track",
  audio = "New audio track",
}
L.edit = edit
-- of a closed stack: its last track, and how many stacks end with it besides this one
function L.stack_end(t)
  local n, level = math.floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")), 1
  while level > 0 and r.GetTrack(0, n) do
    t = r.GetTrack(0, n)
    level = level + r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH")
    n = n + 1
  end
  return t, math.floor(math.max(0, -level))
end
function L.closed_stack(t)
  return r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") == 1
    and r.GetMediaTrackInfo_Value(t, "I_FOLDERCOMPACT") == 2
end
-- the track itself, without an undo step: also for the New Tracks window
-- (reapertino_newtracks.lua). after: goes below this track, as REAPER's action would put it. The
-- action leaves a step of its own even in a block without a name, and the window needs several
-- rounds for one step. false: the project has no track
function L.add_track(kind, after)
  local sel, t = tracks(), nil
  if after then
    local closed = L.closed_stack(after)
    if closed then
      after = L.stack_end(after)
    end
    local n, d =
      math.floor(r.GetMediaTrackInfo_Value(after, "IP_TRACKNUMBER")),
      r.GetMediaTrackInfo_Value(after, "I_FOLDERDEPTH")
    r.InsertTrackAtIndex(n, true)
    t = r.GetTrack(0, n)
    r.SetOnlyTrackSelected(t)
    -- below the last track of a stack: it is the last one now
    if d < 0 and not closed then
      r.SetMediaTrackInfo_Value(after, "I_FOLDERDEPTH", 0)
      r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", d)
    end
  elseif after == false then
    r.InsertTrackAtIndex(0, true)
    t = r.GetTrack(0, 0)
    r.SetOnlyTrackSelected(t)
  else
    -- REAPER puts it below the track that was touched last, Logic below the selected one
    if #sel > 0 and not r.IsTrackSelected(focused_track()) then
      main(40914)
    end
    main(40001)
    t = r.GetSelectedTrack(0, 0)
    if not t then
      return
    end
  end
  L.dress_track(t, kind ~= "audio")
  if kind ~= "audio" then -- plays from every MIDI keyboard while it is selected
    r.SetMediaTrackInfo_Value(t, "I_RECINPUT", 4096 | 63 << 5)
    r.SetMediaTrackInfo_Value(t, "I_RECMODE", 0)
    -- in this order, arming switches the automatic off
    r.SetMediaTrackInfo_Value(t, "I_RECARM", 1)
    r.SetMediaTrackInfo_Value(t, "B_AUTO_RECARM", 1)
  end
  return t
end
-- with the instruments in front, whatever it shows now. "fx": with the effects
function L.open_library(view)
  local id = r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")
  if id == 0 then
    return
  end
  r.SetExtState("ReaPertinoLive", "LibrarySounds", view or "sounds", false)
  if r.GetToggleCommandState(id) ~= 1 then
    main(id)
  end
end
function L.new_track(kind)
  edit(L.NEW[kind], function()
    L.add_track(kind)
  end)
  -- its sound comes from the Library
  if kind == "inst" then
    L.open_library()
  end
end
-- volume, pan, width and mute of a track as heard at the playhead: with its automation (in
-- trim/read the line counts on top of the fader)
local function heard_faders(t)
  local o, over = {}, r.GetGlobalAutomationOverride()
  local trim = (over >= 0 and over or r.GetTrackAutomationMode(t)) == 0
  local at = r.GetPlayState() & 1 == 1 and r.GetPlayPosition() or r.GetCursorPosition()
  for k, name in pairs({ D_VOL = "Volume", D_PAN = "Pan", D_WIDTH = "Width", B_MUTE = "Mute" }) do
    local e, x = r.GetTrackEnvelopeByName(t, name), r.GetMediaTrackInfo_Value(t, k)
    if
      e
      and over ~= 6
      and select(2, r.GetSetEnvelopeInfo_String(e, "ACTIVE", "", false)) == "1"
    then
      local _, v = r.Envelope_Evaluate(e, at, 0, 0)
      v = r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(e), v)
      -- a pan line is positive to the left
      if k == "D_PAN" then
        o[k] = math.max(-1, math.min(1, (trim and x or 0) - v))
      -- a mute line is 1 when the track is heard
      elseif k == "B_MUTE" then
        o[k] = (v < 0.5 or trim and x > 0) and 1 or 0
      else
        o[k] = trim and x * v or v
      end
    end
  end
  return o
end
-- where the faders were before "all tracks to automation off"
local FADERS = "P_EXT:reapertino_faders"
-- at the master track while it lasts: REAPER's Undo leaves the bypass as it is, the helper sees by
-- this that it has to change
local ALL_OFF = "P_EXT:reapertino_all_off"
function L.duplicate_track_empty()
  if r.CountSelectedTracks(0) == 0 then
    return
  end
  edit("New track with duplicate settings", function()
    local old = {}
    for _, t in ipairs(all_tracks()) do
      old[t] = true
    end
    main(40062)
    -- a stack brings its subtracks along
    for _, t in ipairs(all_tracks()) do
      if not old[t] then
        local level = heard_faders(t)
        for i = r.CountTrackMediaItems(t) - 1, 0, -1 do
          r.DeleteTrackMediaItem(t, r.GetTrackMediaItem(t, i))
        end
        for i = 0, r.CountTrackEnvelopes(t) - 1 do
          local e = r.GetTrackEnvelope(t, i)
          empty_envelope(e)
          r.GetSetEnvelopeInfo_String(e, "ACTIVE", "0", true)
          r.GetSetEnvelopeInfo_String(e, "VISIBLE", "0", true)
        end
        -- as loud as the first one, not at the fader below its automation
        r.GetSetMediaTrackInfo_String(t, FADERS, "", true)
        for k, v in pairs(level) do
          r.SetMediaTrackInfo_Value(t, k, v)
        end
      end
    end
    r.TrackList_AdjustWindows(false)
  end)
end
function L.toggle_monitor()
  edit("Toggle input monitoring", function()
    local t = tracks()
    if #t == 0 then
      return false
    end
    local v = r.GetMediaTrackInfo_Value(t[1], "I_RECMON") > 0 and 0 or 1
    for _, x in ipairs(t) do
      r.SetMediaTrackInfo_Value(x, "I_RECMON", v)
    end
  end)
end
local AUTO = { off = 0, read = 1, touch = 2, latch = 4 }
function L.automation_all(mode)
  edit("Set all tracks to automation " .. mode, function()
    local T = all_tracks()
    T[#T + 1] = r.GetMasterTrack(0)
    -- bypass all automation: Logic's "Off" ignores the curves
    if mode == "off" then
      if r.GetGlobalAutomationOverride() == 6 then
        return false
      end
      -- the fader below a curve stands at 0 dB: it gets the level at the playhead, and its own one
      -- again with the curves
      for _, t in ipairs(T) do
        local o = {}
        for k, v in pairs(heard_faders(t)) do
          o[#o + 1] = k .. "=" .. r.GetMediaTrackInfo_Value(t, k)
          r.SetMediaTrackInfo_Value(t, k, v)
        end
        -- still there when the bypass was ended in another way: those are the real ones
        if #o > 0 and select(2, r.GetSetMediaTrackInfo_String(t, FADERS, "", false)) == "" then
          r.GetSetMediaTrackInfo_String(t, FADERS, table.concat(o, " "), true)
        end
      end
      r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), ALL_OFF, "1", true)
      main(40885)
      return
    end
    r.GetSetMediaTrackInfo_String(r.GetMasterTrack(0), ALL_OFF, "", true)
    main(40876)
    for _, t in ipairs(T) do
      for k, v in
        select(2, r.GetSetMediaTrackInfo_String(t, FADERS, "", false)):gmatch("(%S+)=(%S+)")
      do
        r.SetMediaTrackInfo_Value(t, k, tonumber(v))
      end
      r.GetSetMediaTrackInfo_String(t, FADERS, "", true)
      r.SetTrackAutomationMode(t, AUTO[mode])
    end
  end)
end
function L.automation_toggle(mode)
  edit("Toggle automation " .. mode .. "/read", function()
    local t = tracks()
    if #t == 0 then
      return false
    end
    local v = AUTO[mode]
    if r.GetTrackAutomationMode(t[1]) == v then
      v = AUTO.read
    end
    for _, x in ipairs(t) do
      r.SetTrackAutomationMode(x, v)
    end
  end)
end
-- Showing and hiding lines is an undo step: REAPER notes the change in any case, and without a step
-- of our own its next one would be "(Unknown action)", also for a command that changes nothing
local function env_is(e, what)
  return select(2, r.GetSetEnvelopeInfo_String(e, what, "", false)) == "1"
end
local function show_env(e, v) -- true when that is a change
  if env_is(e, "VISIBLE") == v then
    return false
  end
  r.GetSetEnvelopeInfo_String(e, "VISIBLE", v and "1" or "0", true)
  return true
end
-- A: hide all lanes when any is visible, else show the used ones; a selected track without any shows its volume.
-- With REAPER's commands: they put the level of a line with a single point on the fader, too, when they hide it
function L.toggle_automation_view()
  edit("Show/hide automation", function()
    local T = all_tracks()
    T[#T + 1] = r.GetMasterTrack(0)
    local tempo = r.GetTrackEnvelopeByName(T[#T], "Tempo map")
    local open = tempo and env_is(tempo, "VISIBLE")
    -- the tempo track is no track automation: it stays as it is
    local function all(id)
      main(id)
      if open then
        r.GetSetEnvelopeInfo_String(tempo, "VISIBLE", "1", true)
        r.TrackList_AdjustWindows(false)
      end
    end
    local used = false
    for _, t in ipairs(T) do
      for i = 0, r.CountTrackEnvelopes(t) - 1 do
        local e = r.GetTrackEnvelope(t, i)
        if e ~= tempo then
          if env_is(e, "VISIBLE") then
            all(41150)
            return
          end
          used = used or env_is(e, "ACTIVE")
        end
      end
    end
    if used then
      all(40926)
    end
    local sel, new = tracks(), false
    for _, t in ipairs(sel) do
      local any = false
      for i = 0, r.CountTrackEnvelopes(t) - 1 do
        any = any or env_is(r.GetTrackEnvelope(t, i), "VISIBLE")
      end
      if not any then
        new = true
        r.SetOnlyTrackSelected(t)
        main(40406)
      end
    end
    if new then
      r.SetOnlyTrackSelected(sel[1])
      for _, x in ipairs(sel) do
        r.SetTrackSelected(x, true)
      end
    end
    r.TrackList_AdjustWindows(false)
    return used or new
  end)
end
-- one lane per selected track: the used curve after the one that is visible now
function L.cycle_automation()
  edit("Cycle through used automation", function()
    local did = false
    for _, t in ipairs(tracks()) do
      -- the lines that are switched on: "duplicate settings" leaves empty ones that are off
      local E, last = {}, 0
      for i = 0, r.CountTrackEnvelopes(t) - 1 do
        local e = r.GetTrackEnvelope(t, i)
        if env_is(e, "ACTIVE") then
          E[#E + 1] = e
        end
      end
      for i, e in ipairs(E) do
        if env_is(e, "VISIBLE") then
          last = i
        end
      end
      for i, e in ipairs(E) do
        did = show_env(e, i == last % #E + 1) or did
      end
    end
    r.TrackList_AdjustWindows(false)
    return did
  end)
end
function L.delete_automation(only_visible)
  edit("Delete automation on selected tracks", function()
    local done = false
    for _, t in ipairs(tracks()) do
      for i = 0, r.CountTrackEnvelopes(t) - 1 do
        local e = r.GetTrackEnvelope(t, i)
        local _, v = r.GetSetEnvelopeInfo_String(e, "VISIBLE", "", false)
        if v == "1" or not only_visible then
          -- a single point is what is left of a line anyway
          if r.CountEnvelopePoints(e) > 1 or r.CountAutomationItems(e) > 0 then
            done = true
            empty_envelope(e, true)
          end
        end
      end
    end
    return done
  end)
end
-- points on the visible automation lines at both borders of the regions, one or two each. every:
-- all regions of the selected tracks, else the selected regions
function L.border_points(n, every)
  edit("Automation points at region borders", function()
    local list, any, seen = {}, false, false
    if every then
      for _, t in ipairs(tracks()) do
        for _, it in ipairs(track_items(t)) do
          list[#list + 1] = it
        end
      end
    else
      list = items()
    end
    for _, it in ipairs(list) do
      local t = track_of(it)
      local p, e = pos(it), pos(it) + len(it)
      for i = 0, r.CountTrackEnvelopes(t) - 1 do
        local env = r.GetTrackEnvelope(t, i)
        local _, v = r.GetSetEnvelopeInfo_String(env, "VISIBLE", "", false)
        if v == "1" then
          seen = true
          local at, new = n == 1 and { p, e } or { p - 0.005, p, e, e + 0.005 }, {}
          for _, x in ipairs(at) do
            if x >= 0 then
              local box = box_at(env, x)
              local k = r.GetEnvelopePointByTimeEx(env, box, x + 1e-4)
              local ok, y, _, shape, tension = r.GetEnvelopePointEx(env, box, k)
              if not ok or math.abs(x - y) > 1e-4 then
                local _, w = r.Envelope_Evaluate(env, x, 0, 0)
                new[#new + 1] = { box, x, w, ok and shape or 0, ok and tension or 0 }
              end
            end
          end
          for _, x in ipairs(new) do
            r.InsertEnvelopePointEx(env, x[1], x[2], x[3], x[4], x[5], false, true)
            any = true
          end
          for _, x in ipairs(new) do
            r.Envelope_SortPointsEx(env, x[1])
          end
        end
      end
    end
    if not seen then
      tell(#list == 0 and "Select regions first" or "Show an automation line of the track first")
    end
    return any
  end)
end
-- the selected stacks; for a track inside a stack: the stack around it
local function stacks()
  local o, seen = {}, {}
  for _, t in ipairs(tracks()) do
    local f = r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") == 1 and t or r.GetParentTrack(t)
    if f and not seen[f] then
      seen[f] = true
      o[#o + 1] = f
    end
  end
  return o
end
function L.stack(open)
  view(function()
    for _, t in ipairs(stacks()) do
      r.SetMediaTrackInfo_Value(t, "I_FOLDERCOMPACT", open and 0 or 2)
    end
    r.TrackList_AdjustWindows(false)
  end)
end
-- the stack track goes away, its children stay (one level)
function L.flatten_stack()
  edit("Flatten stack", function()
    local any = false
    for _, t in ipairs(stacks()) do
      local base = r.GetTrackDepth(t)
      local i = math.floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER"))
      local last
      while r.GetTrack(0, i) and r.GetTrackDepth(r.GetTrack(0, i)) > base do
        last = r.GetTrack(0, i)
        i = i + 1
      end
      -- read first: REAPER corrects it after the next line
      local d = last and r.GetMediaTrackInfo_Value(last, "I_FOLDERDEPTH")
      r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", 0)
      if last then
        r.SetMediaTrackInfo_Value(last, "I_FOLDERDEPTH", d + 1)
      end
      if r.CountTrackMediaItems(t) == 0 and last then
        r.DeleteTrack(t)
      end
      any = true
    end
    return any
  end)
end
-- Hide: Control-H marks tracks and hides them, H shows/hides all marked tracks, Control-Shift-H forgets the marks
local function hidden_marks()
  local _, s = r.GetProjExtState(0, EXT, "hidden")
  return s
end
local function show(t, v)
  r.SetMediaTrackInfo_Value(t, "B_SHOWINTCP", v)
  r.SetMediaTrackInfo_Value(t, "B_SHOWINMIXER", v)
end
local function shown(t) -- in the track list, and not inside a closed stack
  if not r.IsTrackVisible(t, false) then
    return false
  end
  local p = r.GetParentTrack(t)
  while p do
    if r.GetMediaTrackInfo_Value(p, "I_FOLDERCOMPACT") == 2 then
      return false
    end
    p = r.GetParentTrack(p)
  end
  return true
end
function L.hide(what)
  -- H too: REAPER notes the change in any case, and would give it to the next command, see show_env
  edit("Hide tracks", function()
    local s = hidden_marks()
    local any = false
    if what == "selected" then
      for _, t in ipairs(tracks()) do
        if not s:find(guid(t), 1, true) then
          s = s .. guid(t)
        end
        show(t, 0)
        any = true
      end
      r.SetProjExtState(0, EXT, "hidden", s)
    elseif what == "all_off" then
      for _, t in ipairs(all_tracks()) do
        any = any
          or r.GetMediaTrackInfo_Value(t, "B_SHOWINTCP") == 0
          or r.GetMediaTrackInfo_Value(t, "B_SHOWINMIXER") == 0
        show(t, 1)
      end
      r.SetProjExtState(0, EXT, "hidden", "")
    else
      local v = 0
      for _, t in ipairs(all_tracks()) do
        if s:find(guid(t), 1, true) and r.GetMediaTrackInfo_Value(t, "B_SHOWINTCP") == 0 then
          v = 1
        end
      end
      for _, t in ipairs(all_tracks()) do
        if s:find(guid(t), 1, true) then
          show(t, v)
          any = true
        end
      end
    end
    r.TrackList_AdjustWindows(false)
    -- a hidden track must not stay selected: the next command would change it unseen
    -- and no region on it
    for _, it in ipairs(items()) do
      if not in_view(track_of(it)) then
        r.SetMediaItemSelected(it, false)
      end
    end
    local lost
    for _, t in ipairs(tracks()) do
      if not shown(t) then
        lost = lost or t
        r.SetTrackSelected(t, false)
      end
    end
    if lost and r.CountSelectedTracks(0) == 0 then
      local n = math.floor(r.GetMediaTrackInfo_Value(lost, "IP_TRACKNUMBER"))
      local best
      for i, t in ipairs(all_tracks()) do
        if
          shown(t)
          and (
            i < n
            or not best
            or math.floor(r.GetMediaTrackInfo_Value(best, "IP_TRACKNUMBER")) < n
          )
        then
          best = t
        end
      end
      if best then
        r.SetOnlyTrackSelected(best)
        main(40914)
      end
    end
    return any
  end)
end
-- track heights: "focus" enlarges the focused track and gives the others back, "selected" does it
-- for the selected tracks
function L.track_zoom(what)
  view(function()
    local function h(t, v)
      r.SetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE", v)
    end
    local function big(t)
      return math.max(150, 2 * r.GetMediaTrackInfo_Value(t, "I_TCPH"))
    end
    if what == "reset_all" then
      for _, t in ipairs(all_tracks()) do
        h(t, 0)
      end
    elseif what == "reset" then
      for _, t in ipairs(tracks()) do
        h(t, 0)
      end
    elseif what == "selected" then
      for _, t in ipairs(tracks()) do
        h(t, r.GetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE") > 0 and 0 or big(t))
      end
    else
      local t = focused_track()
      if not t then
        return
      end
      local _, s = r.GetProjExtState(0, EXT, "zoomfocus")
      local was = s:match("^(.-)=")
      local prev = tonumber(s:match("=(%d+)") or "") or 0
      if was then
        for _, x in ipairs(all_tracks()) do
          if guid(x) == was then
            h(x, prev)
          end
        end
      end
      if was == guid(t) then
        r.SetProjExtState(0, EXT, "zoomfocus", "")
      else
        r.TrackList_AdjustWindows(false)
        r.SetProjExtState(
          0,
          EXT,
          "zoomfocus",
          guid(t) .. "=" .. math.floor(r.GetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE"))
        )
        h(t, big(t))
      end
    end
    r.TrackList_AdjustWindows(false)
  end)
  if what == "focus" then
    main(40913)
  end
end

-- nudge value: {unit of ApplyNudge, amount}
local NUDGE = {
  bar = { 16, 1 },
  beat = { 13, 1 },
  division = { 2, 1 },
  tick = { 15, 1 / 3840 },
  frame = { 18, 1 },
  sample = { 17, 1 },
  ms = { 0, 1 },
  ms10 = { 0, 10 },
}
-- time t moved by the nudge value. grid: length of a division in quarter notes, else the one of the arrange window
local function nudged(t, dir, grid)
  local k = r.GetExtState(EXT, "nudge")
  if not NUDGE[k] then
    k = "division"
  end
  if k == "bar" then
    local m, a = bar_at(t)
    return at_qn(qn(bar_start(m + dir)) + qn(t) - qn(a))
  end
  if k == "beat" then
    return at_qn(qn(t) + dir)
  elseif k == "tick" then
    return at_qn(qn(t) + dir / 960)
  end
  if k == "division" then
    local _, d = r.GetSetProjectGrid(0, false)
    return at_qn(qn(t) + dir * (grid or d * 4))
  end
  if k == "frame" then
    return t + dir / r.TimeMap_curFrameRate(0)
  end
  if k == "sample" then
    local rate = r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) > 0
        and r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false)
      or tonumber((select(2, r.GetAudioDeviceInfo("SRATE", ""))))
      or 48000
    return t + dir / rate
  end
  return t + dir * NUDGE[k][2] / 1000
end

-- marquee: REAPER's razor areas. The keys that move or resize it act on its outer edges
-- -----------------------------------------
-- all tracks with areas: {t = track, {start, end, envelope and the rest of REAPER's own notation},
-- ...}; also the first start and the last end
local function marquee()
  local o, a, b = {}, nil, nil
  for _, t in ipairs(all_tracks()) do
    local _, s = r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS_EXT", "", false)
    if s ~= "" then
      local m = { t = t }
      for x, y, rest in s:gmatch('([%d%.]+) ([%d%.]+) ("[^"]*"[^,]*)') do
        x, y = tonumber(x), tonumber(y)
        m[#m + 1] = { x, y, rest }
        a = math.min(a or x, x)
        b = math.max(b or y, y)
      end
      if #m > 0 then
        o[#o + 1] = m
      end
    end
  end
  if a then
    return o, a, b
  end
end
local function write_marquee(m)
  local s = {}
  for _, x in ipairs(m) do
    if x[2] - x[1] > 1e-6 then
      s[#s + 1] = string.format("%.14f %.14f %s", x[1], x[2], x[3])
    end
  end
  r.GetSetMediaTrackInfo_String(m.t, "P_RAZOREDITS_EXT", table.concat(s, ","), true)
end
-- REAPER drops the areas when a script changes the selection of regions
local function keep_marquee(o)
  for _, m in ipairs(o or {}) do
    write_marquee(m)
  end
end
local function reshape(o, a, b, na, nb) -- the outer edges a and b go to na and nb
  if na < 0 or nb - na < 1e-6 then
    return
  end
  for _, m in ipairs(o) do
    for _, x in ipairs(m) do
      if x[1] - a < 1e-6 or x[1] < na then
        x[1] = na
      end
      if b - x[2] < 1e-6 or x[2] > nb then
        x[2] = nb
      end
    end
    write_marquee(m)
  end
end
-- the next or previous region border, note or transient from t on the tracks of the marquee
local function next_mark(o, t, dir)
  local best, audio = nil, {}
  local function try(x)
    if (x - t) * dir > 1e-4 and (not best or (x - best) * dir < 0) then
      best = x
    end
  end
  for _, m in ipairs(o) do
    for _, it in ipairs(track_items(m.t)) do
      local p, e, tk = pos(it), pos(it) + len(it), r.GetActiveTake(it)
      try(p)
      try(e)
      if tk and p - t < 1e-4 and t - e < 1e-4 then
        if r.TakeIsMIDI(tk) then
          for _, n in ipairs(notes(tk)) do
            local x = r.MIDI_GetProjTimeFromPPQPos(tk, n.a)
            if x >= p and x < e then
              try(x)
            end
          end
        else
          audio[#audio + 1] = it
        end
      end
    end
  end
  -- REAPER finds them with the edit cursor, in selected regions. Not while playing, the sound could
  -- jump
  if #audio > 0 and r.GetPlayState() == 0 then
    local sel, c = items(), r.GetCursorPosition()
    for _, it in ipairs(audio) do
      select_only({ it })
      r.SetEditCurPos2(0, t, false, false)
      main(dir > 0 and 40375 or 40376)
      local x = r.GetCursorPosition()
      if x > pos(it) and x < pos(it) + len(it) then
        try(x)
      end
    end
    select_only(sel)
    r.SetEditCurPos2(0, c, false, false)
    keep_marquee(o)
  end
  return best
end
local function marquee_edge(which, dir) -- true when there is a marquee
  local o, a, b = marquee()
  if not o then
    return false
  end
  view(function()
    local x = next_mark(o, which == "start" and a or b, dir)
    if x then
      if which == "start" then
        reshape(o, a, b, x, b)
      else
        reshape(o, a, b, a, x)
      end
    end
    arrange_focus()
  end)
  return true
end
-- the edge of the marquee next to the mouse goes there, or the other one
function L.marquee_click(far)
  local o, a, b = marquee()
  if not o then
    return
  end
  local t = mouse_time(true)
  local first = t - a < b - t
  if far then
    first = not first
  end
  view(function()
    if first then
      reshape(o, a, b, t, b)
    else
      reshape(o, a, b, a, t)
    end
  end)
end
local function marquee_shift(o, a, d)
  if a + d < -1e-9 then
    return
  end
  view(function()
    for _, m in ipairs(o) do
      for _, x in ipairs(m) do
        x[1], x[2] = math.max(0, x[1] + d), x[2] + d
      end
      write_marquee(m)
    end
  end)
end
-- the first or the last track of the marquee goes one up (-1) or down (1)
local function marquee_track(bottom, dir)
  local o = marquee()
  if not o then
    return false
  end
  view(function()
    local at = bottom and #o or 1
    local m = o[at]
    if (dir < 0) == bottom then
      if #o > 1 then
        r.GetSetMediaTrackInfo_String(m.t, "P_RAZOREDITS_EXT", "", true)
      end
      return
    end
    local i = math.floor(r.GetMediaTrackInfo_Value(m.t, "IP_TRACKNUMBER")) - 1 + dir
    local t = r.GetTrack(0, i)
    while t and i >= 0 and not shown(t) do
      i = i + dir
      t = i >= 0 and r.GetTrack(0, i) or nil
    end
    if not t or i < 0 then
      return
    end
    -- its automation lanes belong to the old track
    local new = { t = t }
    for _, x in ipairs(m) do
      if x[3]:match('^""') then
        new[#new + 1] = { x[1], x[2], '""' }
      end
    end
    if #new > 0 then
      write_marquee(new)
    end
  end)
  return true
end
-- a menu entry means the regions, also while there is a marquee
local function by_key()
  return (pressed or select(8, r.get_action_context()) or ""):find("^key") ~= nil
end
-- Option-Up/Down: transpose the regions by n semitones. A marquee gets more or fewer tracks,
-- selected automation points go up and down
function L.transpose(n)
  if by_key() and marquee_track(math.abs(n) == 12, n > 0 and -1 or 1) then
    return
  end
  local env = by_key() and r.GetCursorContext2(true) == 2 and r.GetSelectedEnvelope(0)
  if env then
    for i = 0, r.CountEnvelopePoints(env) - 1 do
      local _, _, _, _, _, sel = r.GetEnvelopePoint(env, i)
      if sel then
        edit("Nudge automation", function()
          for _ = 1, math.abs(n) == 12 and 10 or 1 do
            main(n > 0 and 41180 or 41181)
          end
        end)
        return
      end
    end
  end
  -- not with REAPER's command: that one transposes locked regions too
  edit("Transpose regions", function()
    local any = false
    for _, it in ipairs(with_group(free_items())) do
      local tk = r.GetActiveTake(it)
      if tk then
        r.SetMediaItemTakeInfo_Value(tk, "D_PITCH", r.GetMediaItemTakeInfo_Value(tk, "D_PITCH") + n)
        r.UpdateItemInProject(it)
        any = true
      end
    end
    return any
  end)
end
-- runs a command of REAPER on these regions only. REAPER would do nothing at all as soon as one of
-- the selected or grouped regions is locked or cannot do it
local function only_with(list, fn)
  if #list == 0 then
    return false
  end
  local all, o, group = items(), marquee(), on(1156)
  select_only(list)
  if group then
    main(1156)
  end
  local ok, res = xpcall(function()
    at_playhead(fn)
  end, debug.traceback)
  if group then
    main(1156)
  end
  select_only(all)
  keep_marquee(o)
  if not ok then
    error(res, 0)
  end
end
-- Command-[ and ]: start or end of the marquee, else of the selected regions, to the playhead
function L.edge_to_playhead(which)
  local o, a, b = marquee()
  local c = cursor()
  if o and by_key() then
    view(function()
      if which == "start" then
        reshape(o, a, b, c, b)
      else
        reshape(o, a, b, a, c)
      end
    end)
    return
  end
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  edit("Region " .. which .. " to playhead", function()
    local list = {}
    for _, it in ipairs(with_group(free_items())) do
      local a = pos(it)
      local b = a + len(it)
      -- an edge that is there already: no step
      if
        which == "start" and c < b - 1e-6 and math.abs(c - a) > 1e-6
        or which == "end" and c > a + 1e-6 and math.abs(c - b) > 1e-6
      then
        list[#list + 1] = it
      end
    end
    return only_with(list, function()
      main(which == "start" and 41305 or 41311)
    end)
  end)
end
function L.to_playhead()
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  edit("Move region to playhead", function()
    return only_with(with_group(free_items()), function()
      main(41205)
    end)
  end)
end

-- regions
-- -----------------------------------------------------------------------------------------------------------------
-- one step for a command that works with selected regions one by one: REAPER drops the marquee when
-- a script changes the selection, afterwards it is there again
local function edit_regions(name, fn)
  edit(name, function()
    local o = marquee()
    local res = fn()
    keep_marquee(o)
    return res
  end)
end
-- where the regions are and what they show. The same text afterwards: the command did nothing, and
-- it must make no step, Redo would be gone
local function places(list)
  local o = {}
  for _, it in ipairs(list) do
    o[#o + 1] = string.format("%.12f %.12f", pos(it), len(it))
    for i = 0, r.CountTakes(it) - 1 do
      local tk = r.GetTake(it, i)
      o[#o + 1] = tk
          and string.format("%.12f ", r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")) .. (r.TakeIsMIDI(
            tk
          ) and select(2, r.MIDI_GetHash(tk, false)) or "")
        or ""
    end
  end
  return table.concat(o, " ")
end
-- arrow left/right: next or previous region on the same track. The playhead stays. add: keep the old selection
function L.select_item(dir, add)
  -- a marquee: its end, with Shift its start
  if marquee_edge(add and "start" or "end", dir) then
    return
  end
  view(function()
    local sel, t, from = items(), nil, nil
    if #sel > 0 then
      local it = sel[1]
      for _, x in ipairs(sel) do
        if (dir > 0 and pos(x) > pos(it)) or (dir < 0 and pos(x) < pos(it)) then
          it = x
        end
      end
      t, from = track_of(it), it
    else
      t = focused_track()
    end
    if not t then
      return false
    end
    local L_, c, best = track_items(t), cursor(), nil
    if from then
      for i, x in ipairs(L_) do
        if x == from then
          best = L_[i + dir]
        end
      end
    elseif dir > 0 then
      for _, x in ipairs(L_) do
        if pos(x) + len(x) > c then
          best = x
          break
        end
      end
    else
      for _, x in ipairs(L_) do
        if pos(x) < c then
          best = x
        end
      end
    end
    if not best then
      return false
    end
    if not add then
      r.SelectAllMediaItems(0, false)
    end
    r.SetMediaItemSelected(best, true)
    arrange_focus()
    -- bring it into view
    local a, b = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
    local p = pos(best)
    if p < a or p > b then
      r.GetSet_ArrangeView2(
        0,
        true,
        0,
        0,
        math.max(0, p - (b - a) * 0.1),
        math.max(0, p - (b - a) * 0.1) + b - a
      )
    end
  end)
end
function L.select_end(dir)
  -- the marquee goes on by its own length
  local o, a, b = marquee()
  if o then
    marquee_shift(o, a, at_qn(qn(a) + (qn(b) - qn(a)) * dir) - a)
    return
  end
  view(function()
    local it = items()[1]
    local t = it and track_of(it) or focused_track()
    local I = t and track_items(t) or {}
    if #I == 0 then
      return false
    end
    select_only({ dir < 0 and I[1] or I[#I] })
    arrange_focus()
  end)
end
function L.select_following(same_track)
  view(function()
    local first = {}
    local min
    for _, it in ipairs(items()) do
      local t = track_of(it)
      first[t] = math.min(first[t] or pos(it), pos(it))
      min = math.min(min or pos(it), pos(it))
    end
    if not min then
      return false
    end
    for _, t in ipairs(all_tracks()) do
      local from = in_view(t) and (same_track and first[t] or not same_track and min)
      if from then
        for _, it in ipairs(track_items(t)) do
          if pos(it) >= from - 1e-9 then
            r.SetMediaItemSelected(it, true)
          end
        end
      end
    end
    arrange_focus()
  end)
end
function L.select_all()
  view(function()
    no_marquee()
    main(40182)
    arrange_focus()
  end)
end
function L.select_muted()
  view(function()
    local o = {}
    for _, t in ipairs(all_tracks()) do
      if in_view(t) then
        for _, it in ipairs(track_items(t)) do
          if r.GetMediaItemInfo_Value(it, "B_MUTE") > 0 then
            o[#o + 1] = it
          end
        end
      end
    end
    select_only(o)
    arrange_focus()
  end)
end
function L.select_invert()
  view(function()
    no_marquee()
    main(41115)
    arrange_focus()
  end)
end
function L.select_inside(section)
  local tk, ed = midi_take(section)
  if tk then
    view(function()
      return in_cycle(function()
        r.MIDIEditor_OnCommand(ed, 40746)
      end)
    end)
    return
  end
  view(function()
    return in_cycle(function()
      no_marquee()
      main(40717)
      arrange_focus()
    end)
  end)
end
function L.select_same_color()
  view(function()
    local col = {}
    for _, it in ipairs(items()) do
      col[r.GetDisplayedMediaItemColor(it)] = true
    end
    for i = 0, r.CountMediaItems(0) - 1 do
      local it = r.GetMediaItem(0, i)
      if col[r.GetDisplayedMediaItemColor(it)] and in_view(track_of(it)) then
        r.SetMediaItemSelected(it, true)
      end
    end
    arrange_focus()
  end)
end
-- regions like the selected ones. equal: the same content and length; similar: the same content, or
-- a cut of it; subposition: the same place inside the bar
function L.select_same(what)
  view(function()
    local function mark(it)
      if what == "subposition" then
        local _, a = bar_at(pos(it))
        return string.format("%.3f", qn(pos(it)) - qn(a))
      end
      local tk = r.GetActiveTake(it)
      if not tk then
        return ""
      end
      local o = {}
      if r.TakeIsMIDI(tk) then
        for _, n in ipairs(notes(tk)) do
          o[#o + 1] = math.floor(n.a)
            .. " "
            .. math.floor(n.b)
            .. " "
            .. n.p
            .. (what == "equal" and " " .. n.v .. " " .. n.ch or "")
        end
      else
        local src = r.GetMediaItemTake_Source(tk)
        while src and r.GetMediaSourceParent(src) do
          src = r.GetMediaSourceParent(src)
        end
        o[1] = src and r.GetMediaSourceFileName(src, "") or ""
        if o[1] == "" then
          o[1] = r.GetTakeName(tk)
        end
      end
      if what == "equal" then
        o[#o + 1] = string.format(
          "%.4f %.4f %.4f",
          len(it),
          r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"),
          r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
        )
      end
      return table.concat(o, ";")
    end
    local want = {}
    for _, it in ipairs(items()) do
      want[mark(it)] = true
    end
    if not next(want) then
      return
    end
    for i = 0, r.CountMediaItems(0) - 1 do
      local it = r.GetMediaItem(0, i)
      if in_view(track_of(it)) and want[mark(it)] then
        r.SetMediaItemSelected(it, true)
      end
    end
    arrange_focus()
  end)
end
function L.select_overlapped()
  view(function()
    local hit = {}
    for _, t in ipairs(all_tracks()) do
      local I = in_view(t) and track_items(t) or {}
      for i = 1, #I do
        for j = i + 1, #I do
          if pos(I[j]) >= pos(I[i]) + len(I[i]) - 1e-9 then
            break
          end
          hit[#hit + 1] = I[i]
          hit[#hit + 1] = I[j]
        end
      end
    end
    select_only(hit)
    arrange_focus()
  end)
end
-- L: the region repeats until the next region on its track or the project end; second press restores its length.
-- P_EXT:reapertino_loop = old length, source cut to a section?, looped length, old "loop source",
-- start offset. The right edge may be dragged as in Logic. When
-- the region was split or its start trimmed in the meantime, the length or the offset does not fit
-- any more: then it counts as a new, not looped region.
-- old length, cut to a section?, old "loop source"; nil when it is not looped
local function loop_state(it)
  local _, s = r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", false)
  if s == "" then
    return
  end
  local l, cut, long, src, off = s:match("^([%d%.]+) (%d) ([%d%.]+) (%d) ?(%S*)$")
  local tk = r.GetActiveTake(it)
  local same = tonumber(off)
    and tk
    and math.abs(r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS") - tonumber(off)) < 1e-6
    and r.GetMediaItemInfo_Value(it, "B_LOOPSRC") > 0
    and len(it) > tonumber(l) + 1e-6
  if long and (same or math.abs(len(it) - long) < 1e-3) then
    return tonumber(l), cut, tonumber(src)
  end
  r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", true)
end
local function hidden_notes()
  return dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_loop_notes.lua")
end
function L.toggle_loop()
  edit_regions("Loop regions on/off", function()
    local all = items()
    local sel = with_group(free_items())
    if #sel == 0 then
      return false
    end
    local get = loop_state
    -- toggles "loop section of audio item source"
    local function section(it)
      select_only({ it })
      main(40547)
    end
    local off, ends = get(sel[1]) ~= nil, r.GetProjectLength(0)
    for _, it in ipairs(sel) do
      local old, cut, src = get(it)
      if off and old then
        r.SetMediaItemInfo_Value(it, "D_LENGTH", old)
        if cut == "1" then
          section(it)
        end
        hidden_notes().restore(it)
        r.SetMediaItemInfo_Value(it, "B_LOOPSRC", src)
        r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", true)
      elseif not off and not old then
        local p, l, x = pos(it), len(it), beside(it, 1)
        while x and pos(x) < p + l - 1e-6 do
          x = beside(x, 1)
        end
        local stop = x and pos(x) or ends
        if stop <= p + l + 1e-6 then
          stop = p + 2 * l
        end
        local tk, sec = r.GetActiveTake(it), 0
        -- repeat what the region shows, not the longer file behind it
        if tk and not r.TakeIsMIDI(tk) then
          local s = r.GetMediaItemTake_Source(tk)
          if
            s
            and r.GetMediaSourceType(s, "") ~= "SECTION"
            and l * r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
              < r.GetMediaSourceLength(s) - 1e-3
          then
            section(it)
            sec = 1
          end
        elseif tk then
          select_only({ it })
          tk = hidden_notes().cut(it, tk)
        end
        local was = r.GetMediaItemInfo_Value(it, "B_LOOPSRC")
        r.SetMediaItemInfo_Value(it, "B_LOOPSRC", 1)
        r.SetMediaItemInfo_Value(it, "D_LENGTH", stop - p)
        r.GetSetMediaItemInfo_String(
          it,
          "P_EXT:reapertino_loop",
          string.format(
            "%.14f %d %.14f %d %.14f",
            l,
            sec,
            stop - p,
            was,
            tk and r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS") or 0
          ),
          true
        )
      end
    end
    select_only(all)
  end)
end
-- every pass of a looped region becomes a region of its own
function L.loops_to_regions()
  edit_regions("Convert loops to regions", function()
    local any, out = false, items()
    for _, it in ipairs(free_items()) do
      local l, cut, src = loop_state(it)
      local tk = r.GetActiveTake(it)
      if l and tk then
        local off = r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")
        any = true
        -- notes repeat by beats: behind a change of tempo a pass takes another time
        local beats = r.TakeIsMIDI(tk) and qn(pos(it) + l) - qn(pos(it))
        r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", true)
        hidden_notes().forget(it)
        while it do
          local stop = beats and at_qn(qn(pos(it)) + beats) or pos(it) + l
          local rest = pos(it) + len(it) > stop + 1e-4 and r.SplitMediaItem(it, stop) or nil
          r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it), "D_STARTOFFS", off)
          -- the section was made for the loop: without it the region shows its whole file again
          -- when it gets longer
          if cut == "1" then
            select_only({ it })
            main(40547)
          end
          r.SetMediaItemInfo_Value(it, "B_LOOPSRC", src)
          out[#out + 1] = it
          it = rest
        end
      end
    end
    if any then
      select_only(out)
    else
      tell("Select a region that is looped with the key L")
    end
    return any
  end)
end
-- true when a selected track, or a track inside a selected stack, holds regions
local function holds_regions()
  for _, t in ipairs(tracks()) do
    if r.CountTrackMediaItems(t) > 0 then
      return true
    end
    if r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") == 1 then
      local base, i = r.GetTrackDepth(t), math.floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER"))
      local c = r.GetTrack(0, i)
      while c and r.GetTrackDepth(c) > base do
        if r.CountTrackMediaItems(c) > 0 then
          return true
        end
        i = i + 1
        c = r.GetTrack(0, i)
      end
    end
  end
  return false
end
-- go() once for a key that is held down, and once for every single press. A held key starts the
-- command again: first after half a second or a
-- little more, then many times a second. The clock alone does not tell, a busy machine gets these
-- calls seconds late and all together. So the
-- script stays for a while and counts the calm time: turns of REAPER's loop without a pause between
-- them, in which a call would have arrived.
-- 0.8 s of it without a call: the key is up, the next call is a press. A call before that ends this
-- script and finds what it left behind:
-- id = when its call came, beat = its last turn, kind = "press" (done), "repeat" (did nothing) or
-- "wait" (not decided yet), calm = the time so far
local function once(name, go)
  local id = r.time_precise()
  local last, beat, kind, calm = r.GetExtState("ReaPertinoLive", name)
    :match("^(%S+) (%S+) (%a+) (%S+)$")
  beat, calm = tonumber(beat) or -99, tonumber(calm) or 9
  if calm >= 0.8 or id - beat > 10 or id < beat then -- the key was up
    -- a menu or another script
    if not by_key() then
      go()
      return
    end
    kind = "press"
  elseif kind == "wait" or kind == "repeat" and calm < 0.12 then
    kind = "repeat"
  -- the first one comes alone
  elseif kind == "press" and calm > 0.47 and calm < 0.7 then
    kind = "repeat"
  -- a second press, or a repeat that came late: then the next one follows at once
  else
    kind = "wait"
  end
  last, calm = string.format("%.6f", id), 0
  local turn = id
  local function note()
    r.SetExtState(
      "ReaPertinoLive",
      name,
      string.format("%s %.6f %s %.4f", last, r.time_precise(), kind, calm),
      false
    )
  end
  local function watch()
    -- another command has taken over
    if r.GetExtState("ReaPertinoLive", name):match("^%S+") ~= last then
      return
    end
    local t = r.time_precise()
    if t - turn < 0.1 then
      calm = calm + t - turn
    end
    turn = t
    if kind == "wait" and (calm >= 0.12 or t - id > 2) then
      kind = "press"
      note()
      go()
      turn = r.time_precise()
    end
    if t - id > 10 then
      calm = 9
    end
    note()
    if calm < 0.8 then
      r.defer(watch)
    end
  end
  if kind == "press" then
    go()
    turn = r.time_precise()
  end
  note()
  r.defer(watch)
end
-- selected points of the line that has the focus, also inside of automation items, or selected automation items
local function points_selected()
  local e = r.GetSelectedEnvelope(0)
  if e then
    for a = -1, r.CountAutomationItems(e) - 1 do
      for i = 0, r.CountEnvelopePointsEx(e, a) - 1 do
        if select(6, r.GetEnvelopePointEx(e, a, i)) then
          return true
        end
      end
    end
  end
  for _, t in ipairs(all_tracks()) do
    for k = 0, r.CountTrackEnvelopes(t) - 1 do
      local x = r.GetTrackEnvelope(t, k)
      for n = 0, r.CountAutomationItems(x) - 1 do
        if r.GetSetAutomationItemInfo(x, n, "D_UISEL", 0, false) > 0 then
          return true
        end
      end
    end
  end
  return false
end
local function delete_regions()
  -- REAPER would count this as a step
  if #free_items() == 0 then
    tell("The region is locked")
    return
  end
  edit("Delete regions", function()
    for _, it in ipairs(with_group(items())) do
      r.SetMediaItemSelected(it, true)
    end
    main(40006)
    arrange_focus()
  end)
end
-- Delete: marquee first, then points while an envelope has the focus, then regions. Without any of these: the selected
-- tracks, but only when neither they nor their subtracks hold regions (Command-Delete always deletes the tracks)
function L.delete()
  -- a step of ours: a region that is left alone in its group loses the group, REAPER makes a second
  -- step of that
  if razor() then
    edit("Delete marquee", function()
      arrange_focus()
      main(40697)
    end)
    return
  end
  -- selected points go at every call. A held key finds none any more, and must not take the regions
  -- then
  if r.GetCursorContext2(true) == 2 then
    local pts = points_selected()
    if pts then
      main(40697)
    end
    once("Delete", function()
      if not pts and r.CountSelectedMediaItems(0) > 0 then
        delete_regions()
      end
    end)
    return
  end
  -- pressing Delete once more must not reach the track
  if r.CountSelectedMediaItems(0) > 0 then
    delete_regions()
    return
  end
  if r.CountSelectedTracks(0) > 0 and r.GetCursorContext2(true) == 0 and not holds_regions() then
    L.delete_tracks()
  end
end
local delete_tracks
function L.delete_tracks() -- the neighbour gets selected
  local was = tracks()
  if #was == 0 then
    return
  end
  once("DeleteTracks", function()
    -- another track was clicked in the meantime
    local now = tracks()
    if #now ~= #was then
      return
    end
    for i, t in ipairs(now) do
      if t ~= was[i] then
        return
      end
    end
    delete_tracks(now[1])
  end)
end
function delete_tracks(first)
  edit("Delete tracks", function()
    local n = math.floor(r.GetMediaTrackInfo_Value(first, "IP_TRACKNUMBER"))
    main(40005)
    if r.CountSelectedTracks(0) > 0 then
      return
    end
    -- never one that you cannot see: the next Delete would take it
    local all, next_ = all_tracks(), nil
    for i = n, #all do
      if shown(all[i]) then
        next_ = all[i]
        break
      end
    end
    if not next_ then
      for i = math.min(n - 1, #all), 1, -1 do
        if shown(all[i]) then
          next_ = all[i]
          break
        end
      end
    end
    if next_ then
      r.SetOnlyTrackSelected(next_)
      main(40914)
    end
  end)
end
-- REAPER renames the track that was touched last, and that is not always the selected one: a duplicate, for example
function L.rename_track()
  if r.CountSelectedTracks(0) == 0 then
    return
  end
  -- only when needed: 40914 can leave an undo step of its own, and Redo is lost
  if not r.IsTrackSelected(r.GetLastTouchedTrack() or r.GetMasterTrack(0)) then
    view(function()
      main(40914)
    end)
  end
  main(40696)
end
-- the stack gets a name and the colour of its first track, and is selected
function L.create_stack()
  local first = r.GetSelectedTrack(0, 0)
  if not first then
    return
  end
  edit("Create track stack", function()
    local had = r.GetParentTrack(first)
    main(42785)
    local s = r.GetParentTrack(first)
    if not s or s == had then
      return
    end
    local n = 0
    for _, x in ipairs(all_tracks()) do
      local _, q = r.GetTrackName(x)
      n = math.max(n, tonumber(q:match("^Stack (%d+)$") or 0))
    end
    local _, q = r.GetSetMediaTrackInfo_String(s, "P_NAME", "", false)
    if q == "" then
      r.GetSetMediaTrackInfo_String(s, "P_NAME", "Stack " .. math.floor(n + 1), true)
    end
    local c = r.GetTrackColor(first)
    if c ~= 0 and r.GetTrackColor(s) == 0 then
      r.SetTrackColor(s, c)
    end
    -- nothing to monitor: a stack has no input
    r.SetMediaTrackInfo_Value(s, "I_RECMON", 0)
    r.SetOnlyTrackSelected(s)
    main(40914)
  end)
end
-- cut and copy: REAPER takes the tracks when a track header was clicked last, even with regions selected
function L.clipboard(id)
  if razor() then
    if id == 40059 then
      edit("Cut marquee", function()
        arrange_focus()
        main(id)
      end)
      return
    end
    arrange_focus()
  elseif r.GetCursorContext2(true) ~= 2 then
    if r.CountSelectedMediaItems(0) > 0 then
      arrange_focus()
      -- as Delete: the group goes with it, and comes back with Paste
      if id == 40059 then
        for _, it in ipairs(with_group(free_items())) do
          r.SetMediaItemSelected(it, true)
        end
      end
    -- no track with regions goes by a cut
    elseif id == 40059 and holds_regions() then
      return
    end
  end
  main(id)
end
function L.split() -- selected regions only
  if r.CountSelectedMediaItems(0) > 0 then
    edit("Split regions", function()
      local n = r.CountMediaItems(0)
      main(40012)
      return r.CountMediaItems(0) ~= n
    end)
  end
end
-- one copy behind the selection; the playhead and the view stay
function L.repeat_items()
  if r.CountSelectedMediaItems(0) == 0 then
    return
  end
  local a, b = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  edit_regions("Repeat regions", function()
    local c = r.GetCursorPosition()
    no_marquee()
    main(41295)
    r.SetEditCurPos2(0, c, false, false)
  end)
  r.GetSet_ArrangeView2(0, true, 0, 0, a, b)
end
function L.delete_take() -- a region with one take stays
  edit_regions("Delete take", function()
    local all, I = items(), {}
    for _, it in ipairs(all) do
      if r.CountTakes(it) > 1 and not locked(it) then
        I[#I + 1] = it
      end
    end
    if #I == 0 then
      return false
    end
    select_only(I)
    main(40129)
    select_only(all)
  end)
end
function L.set_nudge(v)
  r.SetExtState(EXT, "nudge", v, true)
end
function L.nudge(what, dir)
  local o, a, b = marquee()
  if o and what == "position" then
    marquee_shift(o, a, nudged(a, dir) - a)
    return
  elseif o and what == "length" then
    view(function()
      reshape(o, a, b, a, nudged(b, dir))
    end)
    return
  end
  edit(({ position = "Nudge", length = "Nudge length", slip = "Slip" })[what], function()
    if r.CountSelectedMediaItems(0) == 0 then
      return false
    end
    local n = NUDGE[r.GetExtState(EXT, "nudge")] or NUDGE.division
    -- REAPER would move none of them
    local stay = {}
    for _, it in ipairs(items()) do
      if locked(it) then
        stay[#stay + 1] = it
        r.SetMediaItemSelected(it, false)
      end
    end
    local I = items()
    local was = places(I)
    if #I > 0 then
      r.ApplyNudge(0, 0, ({ position = 0, length = 3, slip = 4 })[what], n[1], n[2], dir < 0, 0)
    end
    for _, it in ipairs(stay) do
      r.SetMediaItemSelected(it, true)
    end
    return places(I) ~= was
  end)
end
-- left: the region moves up against the one before it; right: against the one after it
function L.shuffle(dir)
  edit_regions("Shuffle " .. (dir < 0 and "left" or "right"), function()
    local any, all, sel = false, items(), free_items()
    local follow = followers(all)
    if dir > 0 then
      local o = {}
      for i = #sel, 1, -1 do
        o[#o + 1] = sel[i]
      end
      sel = o
    end
    for _, it in ipairs(sel) do
      local x = beside(it, dir)
      if x then
        local was = pos(it)
        if dir < 0 then
          move_to(it, pos(x) + len(x))
        -- it keeps its beats, or its seconds when the time base is TIME
        else
          local beats = qn(was + len(it)) - qn(was)
          move_to(it, math.max(0, at_qn(qn(pos(x)) - beats)))
          move_to(it, math.max(0, pos(x) - len(it)))
        end
        any = any or math.abs(pos(it) - was) > 1e-9
        for _, f in ipairs(follow[it] or {}) do
          move_to(f, math.max(0, pos(f) + pos(it) - was))
        end
      end
    end
    select_only(all)
    return any
  end)
end
-- MIDI regions: the start of every note; audio regions: the region itself. Grid of the arrange
-- window, counted from the bar
function L.quantize()
  edit_regions("Quantize regions", function()
    local all, I, any = items(), free_items(), false
    local was = places(I)
    local _, d, kind, swing = r.GetSetProjectGrid(0, false)
    -- the nearest line, counted from the bar; the next bar line counts too when the grid does not
    -- divide the bar. kind 3: the grid is Bar; 1: swing delays every second line
    local function grid(q)
      local _, bar, stop = r.TimeMap_QNToMeasures(0, q + 1e-6)
      local step = kind == 3 and stop - bar or d * 4
      local k, best = math.floor((q - bar) / step), nil
      for i = math.max(0, k - 1), k + 2 do
        local x = math.min(stop, bar + (i + (kind == 1 and i % 2 * swing * 0.5 or 0)) * step)
        if not best or math.abs(x - q) <= math.abs(best - q) + 1e-6 then
          best = x
        end
      end
      return best
    end
    for _, it in ipairs(I) do
      local tk = r.GetActiveTake(it)
      if tk and r.TakeIsMIDI(tk) then
        local N, voice = notes(tk), {}
        for _, n in ipairs(N) do
          local a = math.floor(
            r.MIDI_GetPPQPosFromProjQN(tk, grid(r.MIDI_GetProjQNFromPPQPos(tk, n.a))) + 0.5
          )
          n.was = { n.a, n.b }
          n.b = a + n.b - n.a
          n.a = a
          local k = n.ch << 7 | n.p
          voice[k] = voice[k] or {}
          table.insert(voice[k], n)
        end
        -- one pitch: the end of the first would cut the second
        for _, l in pairs(voice) do
          table.sort(l, function(x, y)
            return x.a < y.a
          end)
          for i = #l - 1, 1, -1 do
            local x, y = l[i], l[i + 1]
            x.stop = y.a > x.a and y.a or y.stop
            if x.stop then
              x.b = math.min(x.b, x.stop)
            end
          end
        end
        for _, n in ipairs(N) do
          if n.a ~= n.was[1] or n.b ~= n.was[2] then
            r.MIDI_SetNote(tk, n.i, nil, nil, n.a, n.b, nil, nil, nil, true)
            any = true
          end
        end
        r.MIDI_Sort(tk)
      else
        move_to(it, math.max(0, at_qn(grid(qn(pos(it))))))
      end
    end
    select_only(all)
    return any or places(I) ~= was
  end)
end
function L.to_playhead_next()
  edit_regions("Move region to playhead, select next", function()
    local it = r.GetSelectedMediaItem(0, 0)
    if not it then
      return false
    end
    local nxt = beside(it, 1)
    local I = items()
    local was = places(I)
    at_playhead(function()
      main(41205)
    end)
    local same = places(I) == was
    if nxt then
      select_only({ nxt })
    end
    return not same
  end)
end
function L.lock(v)
  edit(v == 1 and "Lock regions" or "Unlock regions", function()
    local any = false
    for _, it in ipairs(items()) do
      if locked(it) ~= (v == 1) then
        r.SetMediaItemInfo_Value(it, "C_LOCK", v)
        any = true
      end
    end
    return any
  end)
end
-- everything between the locators once more right behind them; what follows moves later
function L.repeat_section()
  edit("Repeat section between locators", function()
    local a, b = locators()
    if b <= a then
      return false
    end
    local c = r.GetCursorPosition()
    r.SetEditCurPos2(0, b, false, false)
    in_cycle(function()
      main(40397)
    end)
    r.SetEditCurPos2(0, c, false, false)
    set_locators(a, b)
  end)
end
function L.trim_to_next()
  edit("Trim region end to next region", function()
    local any = false
    local I = free_items()
    local follow = followers(I)
    for _, it in ipairs(I) do
      local x = beside(it, 1)
      if x and pos(x) > pos(it) then
        local d = pos(x) - pos(it) - len(it)
        if math.abs(d) > 1e-9 then
          r.SetMediaItemInfo_Value(it, "D_LENGTH", len(it) + d)
          any = true
        end
        for _, f in ipairs(follow[it] or {}) do
          if len(f) + d > 0 then
            r.SetMediaItemInfo_Value(f, "D_LENGTH", len(f) + d)
          end
        end
      end
    end
    return any
  end)
end
-- where regions overlap, the earlier one ends at the start of the next. Only the earlier one
-- selected: then the later one starts at its end
function L.remove_overlaps()
  edit_regions("Remove overlaps", function()
    local any, seen, sel = false, {}, {}
    for _, it in ipairs(items()) do
      sel[it] = true
    end
    local function later(x, y, d) -- y starts d later, its content stays where it is
      if len(y) <= d + 1e-6 or locked(y) then
        return
      end
      start_at(y, pos(y) + d)
      any = true
      return true
    end
    local function pair(x, y, d) -- returns true when a region starts later now
      local moved
      if pos(y) - pos(x) < 1e-6 then -- both start together: the longer one keeps its end
        if len(y) < len(x) then
          x, y = y, x
        end
        if not later(x, y, len(x)) then
          return
        end
        moved = true
      elseif sel[x] and not sel[y] and later(x, y, d) then
        moved = true
      else
        if locked(x) then
          return
        end
        r.SetMediaItemInfo_Value(x, "D_LENGTH", pos(y) - pos(x))
        any = true
      end
      -- no crossfade is left there
      r.SetMediaItemInfo_Value(x, "D_FADEOUTLEN_AUTO", -1)
      r.SetMediaItemInfo_Value(y, "D_FADEINLEN_AUTO", -1)
      return moved
    end
    local function round(t) -- true: the order may have changed, look again from the start
      local I = track_items(t)
      table.sort(I, function(a, b)
        return pos(a) < pos(b)
          or pos(a) == pos(b)
            and r.GetMediaItemInfo_Value(a, "IP_ITEMNUMBER") < r.GetMediaItemInfo_Value(
              b,
              "IP_ITEMNUMBER"
            )
      end)
      for i, x in ipairs(I) do
        for k = i + 1, #I do
          local y = I[k]
          local d = pos(x) + len(x) - pos(y)
          if d <= 1e-6 then
            break
          end
          if (sel[x] or sel[y]) and pair(x, y, d) then
            return true
          end
        end
      end
    end
    local all = items()
    for _, it in ipairs(all) do
      local t = track_of(it)
      -- in lanes, regions lie above each other on purpose
      if not seen[t] and r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 0 then
        seen[t] = true
        while round(t) do
        end
      end
    end
    if any then
      select_only(all)
    end
    return any
  end)
end
-- regions inside the locators reach to the next one there; the last one keeps its end
function L.fill_locators()
  edit("Fill within locators", function()
    local a, b = locators()
    if b <= a then
      return false
    end
    local any = false
    for _, it in ipairs(free_items()) do
      local x = beside(it, 1)
      if pos(it) >= a - 1e-6 and x and pos(x) < b - 1e-6 and pos(x) > pos(it) + len(it) + 1e-6 then
        r.SetMediaItemInfo_Value(it, "D_LENGTH", pos(x) - pos(it))
        any = true
      end
    end
    return any
  end)
end
-- MIDI regions end at the bar line behind their last note, audio regions at the bar line behind
-- their end, as far as the file goes
function L.optimal_length()
  edit("Optimal region length by bar", function()
    local any = false
    for _, it in ipairs(free_items()) do
      local tk, p, e = r.GetActiveTake(it), pos(it), pos(it) + len(it)
      if tk and not loop_state(it) then
        local limit = math.huge
        if r.TakeIsMIDI(tk) then
          local last
          for _, n in ipairs(notes(tk)) do
            if not last or n.b > last then
              last = n.b
            end
          end
          if last then
            e = math.max(p + 1e-3, r.MIDI_GetProjTimeFromPPQPos(tk, last))
          end
        else
          local src = r.GetMediaItemTake_Source(tk)
          -- longer already: REAPER repeats the file
          if src then
            limit = p
              + (r.GetMediaSourceLength(src) - r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"))
                / r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
            if e > limit + 1e-3 then
              limit = math.huge
            end
          end
        end
        local m, x = bar_at(e)
        if e - x > 1e-3 then
          x = bar_start(m + 1)
        end
        x = math.min(x, limit)
        if x > p + 1e-3 and math.abs(x - p - len(it)) > 1e-6 then
          r.SetMediaItemInfo_Value(it, "D_LENGTH", x - p)
          any = true
        end
      end
    end
    return any
  end)
end
-- the start or end of audio regions to the next or previous transient. A region grows for the
-- search as far as its file goes, four seconds at most
function L.trim_to_transient(which, dir)
  if r.GetPlayState() ~= 0 then
    tell("Stop first: transients are searched with the playhead")
    return
  end
  edit_regions("Trim region " .. which .. " to transient", function()
    local all, any, c = items(), false, r.GetCursorPosition()
    for _, it in ipairs(free_items()) do
      local tk = r.GetActiveTake(it)
      local src = tk and not r.TakeIsMIDI(tk) and r.GetMediaItemTake_Source(tk)
      if src and not loop_state(it) then
        local p, l, off, rate =
          pos(it),
          len(it),
          r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"),
          r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE")
        local function edges(a, e)
          r.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", off + (a - p) * rate)
          r.SetMediaItemInfo_Value(it, "D_POSITION", a)
          r.SetMediaItemInfo_Value(it, "D_LENGTH", e - a)
        end
        local a, e = p, p + l
        local t = which == "start" and a or e
        if which == "start" and dir < 0 then
          a = math.max(0, a - math.max(0, math.min(4, off / rate)))
        elseif which == "end" and dir > 0 then
          e = math.max(e, math.min(e + 4, p + (r.GetMediaSourceLength(src) - off) / rate))
        end
        edges(a, e)
        select_only({ it })
        r.SetEditCurPos2(0, t, false, false)
        main(dir > 0 and 40375 or 40376)
        local x = r.GetCursorPosition()
        if
          (x - t) * dir > 1e-4
          and x > a - 1e-6
          and x < e + 1e-6
          and (which == "start" and x < p + l - 1e-3 or which == "end" and x > p + 1e-3)
        then
          -- the search moved one take only: first everything back
          edges(p, which == "end" and x or p + l)
          if which == "start" then
            start_at(it, x)
          end
          any = true
        else
          edges(p, p + l)
        end
      end
    end
    select_only(all)
    r.SetEditCurPos2(0, c, false, false)
    return any
  end)
end
function L.to_focused_track() -- the selected regions, at their place in time
  edit("Move regions to focused track", function()
    local t, any = focused_track(), false
    if not t or not r.IsTrackSelected(t) then
      t = r.GetSelectedTrack(0, 0)
    end
    if not t then
      return false
    end
    for _, it in ipairs(free_items()) do
      if track_of(it) ~= t then
        any = r.MoveMediaItemToTrack(it, t) or any
      end
    end
    return any
  end)
end
-- pastes and removes what lay there before, only on the tracks and in the time of the pasted regions
function L.paste_replace(section)
  local tk, ed = midi_take(section)
  if tk then
    local c = r.GetCursorPosition()
    local it = r.GetMediaItemTake_Item(tk)
    if c < pos(it) - 1e-6 or c >= pos(it) + len(it) then
      tell("The playhead is outside the region")
      return
    end
    edit("Paste replace", function()
      local a, b
      local n0 = #notes(tk)
      r.MIDIEditor_OnCommand(ed, 40011)
      r.SetEditCurPos2(0, c, false, false)
      local N = notes(tk)
      if #N <= n0 then
        return false
      end
      -- REAPER selects what it pastes, and nothing else
      for _, n in ipairs(N) do
        if n.sel then
          a = math.min(a or n.a, n.a)
          b = math.max(b or n.b, n.b)
        end
      end
      if not a then
        return
      end
      for i = #N, 1, -1 do
        local n = N[i]
        if not n.sel and n.a >= a and n.a < b then
          r.MIDI_DeleteNote(tk, n.i)
        end
      end
      r.MIDI_Sort(tk)
    end)
    return
  end
  edit("Paste replace", function()
    local old, n, c = {}, r.CountTracks(0), r.GetCursorPosition()
    for i = 0, r.CountMediaItems(0) - 1 do
      old[r.GetMediaItem(0, i)] = true
    end
    without_ripple(function()
      main(42398)
    end)
    r.SetEditCurPos2(0, c, false, false)
    local new = {}
    for i = 0, r.CountMediaItems(0) - 1 do
      local it = r.GetMediaItem(0, i)
      if not old[it] then
        new[#new + 1] = it
      end
    end
    if #new == 0 then
      return r.CountTracks(0) ~= n
    end
    local is = {}
    for _, it in ipairs(new) do
      is[it] = true
    end
    for _, it in ipairs(new) do
      local a, b, t = pos(it), pos(it) + len(it), track_of(it)
      if r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 0 then
        for _, x in ipairs(track_items(t)) do
          if not is[x] and not locked(x) and pos(x) < b - 1e-6 and pos(x) + len(x) > a + 1e-6 then
            if pos(x) < a - 1e-6 then
              x = r.SplitMediaItem(x, a)
            end
            if x and pos(x) + len(x) > b + 1e-6 then
              r.SplitMediaItem(x, b)
            end
            if x then
              r.DeleteTrackMediaItem(t, x)
            end
          end
        end
      end
    end
    select_only(new)
    arrange_focus()
  end)
end
-- asks for a name. Several regions: a number at its end counts up
function L.rename_regions()
  local I = {}
  for _, it in ipairs(free_items()) do
    if r.GetActiveTake(it) then
      I[#I + 1] = it
    end
  end
  if #I == 0 then
    if #items() > 0 then
      tell("The region is locked")
    end
    return
  end
  local ok, s = r.GetUserInputs(
    #I == 1 and "Rename region" or "Rename " .. #I .. " regions",
    1,
    "Name:,extrawidth=180,separator=\n",
    r.GetTakeName(r.GetActiveTake(I[1]))
  )
  if not ok then
    quiet()
    return
  end
  local word, n = s:match("^(.-)(%d+)$")
  if #I == 1 or n and #n > 9 then
    word = nil
  end
  edit("Rename regions", function()
    for i, it in ipairs(I) do
      local tk = r.ValidatePtr2(0, it, "MediaItem*") and r.GetActiveTake(it)
      if tk then
        r.GetSetMediaItemTakeInfo_String(
          tk,
          "P_NAME",
          word and word .. string.format("%0" .. #n .. "d", tonumber(n) + i - 1) or s,
          true
        )
      end
    end
  end)
end
function L.stretch_to_bar()
  edit("Time stretch region length to nearest bar", function()
    local any = false
    for _, it in ipairs(with_group(free_items())) do
      local p, l = pos(it), len(it)
      local e = round_bar(p + l)
      if e <= p then
        e = bar_start(bar_at(p) + 1)
      end
      local f = (e - p) / l
      for i = 0, r.CountTakes(it) - 1 do
        local tk = r.GetTake(it, i)
        r.SetMediaItemTakeInfo_Value(
          tk,
          "D_PLAYRATE",
          r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE") / f
        )
      end
      r.SetMediaItemInfo_Value(it, "D_LENGTH", e - p)
      any = any or math.abs(f - 1) > 1e-9
    end
    return any
  end)
end
function L.name(what)
  edit(what == "items" and "Name regions by track name" or "Name tracks by region name", function()
    local done, any = {}, false
    for _, it in ipairs(what == "items" and free_items() or items()) do
      local t, tk = track_of(it), r.GetActiveTake(it)
      if tk and what == "items" then
        local _, n = r.GetTrackName(t)
        if n ~= r.GetTakeName(tk) then
          r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", n, true)
          any = true
        end
      elseif tk and not done[t] then
        r.GetSetMediaTrackInfo_String(t, "P_NAME", r.GetTakeName(tk), true)
        done[t] = true
        any = true
      end
    end
    return any
  end)
end
-- key Colors in REAPER before 7.81, which has no command for both: install.py puts it there. The window is REAPER's own
function L.color()
  main((r.GetCursorContext2(true) == 0 or r.CountSelectedMediaItems(0) == 0) and 40357 or 40704)
end
function L.color_tracks()
  edit("Color tracks by region color", function()
    if r.CountSelectedMediaItems(0) == 0 then
      return false
    end
    local any = false
    for _, it in ipairs(items()) do
      local c = r.GetDisplayedMediaItemColor(it)
      if c ~= 0 then
        r.SetTrackColor(track_of(it), c & 0xFFFFFF)
        any = true
      end
    end
    return any
  end)
end
-- track icons, see reapertino_track_icons.lua. what: "switch", "by_name" or "choose"
function L.icons(what)
  local I =
    dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_track_icons.lua")
  I.ensure()
  if what == "switch" then
    view(I.switch)
    return
  end
  local list = tracks()
  if #list == 0 then
    return
  end
  -- a name that says nothing leaves a symbol chosen by hand alone
  local function by_name()
    edit("Track icons by name", function()
      local changed = false
      for _, t in ipairs(list) do
        -- switched off: the symbol has to stay as if chosen by hand
        local k, old, picture = I.by_name(t), I.hand(t)
        local new = not I.on() and k or ""
        if (k or old == "none") and (old ~= new or picture) then
          I.set_hand(t, new)
          changed = true
        end
        local _, pic = r.GetSetMediaTrackInfo_String(t, "P_ICON", "", false)
        if k and pic ~= "" then
          r.GetSetMediaTrackInfo_String(t, "P_ICON", "", true)
          changed = true
        end
      end
      return changed
    end)
  end
  if what == "by_name" then
    by_name()
    I.update()
    return
  end
  local now = I.hand(list[1])
  for _, t in ipairs(list) do
    if I.hand(t) ~= now then
      now = nil
    end
  end
  local titles, menu, choice =
    {},
    { (now == "" and "!" or "") .. "By Name", (now == "none" and "!" or "") .. "None|" },
    { "", "none" }
  for _, s in ipairs(I.names.SYMBOLS) do
    titles[s[1]] = s[2]
  end
  for _, g in ipairs(I.names.GROUPS) do
    menu[#menu + 1] = ">" .. g[1]
    for k in g[2]:gmatch("%S+") do
      choice[#choice + 1] = k
      menu[#menu + 1] = (now == k and "!" or "") .. titles[k]
    end
    menu[#menu] = "<" .. menu[#menu]
  end
  gfx.x, gfx.y = r.GetMousePosition()
  local new = choice[math.floor(gfx.showmenu(table.concat(menu, "|")))]
  if new == "" then
    by_name()
  elseif new then
    edit("Choose track icon", function()
      local changed = false
      for _, t in ipairs(list) do
        if r.ValidatePtr(t, "MediaTrack*") then
          local old, picture = I.hand(t)
          if old ~= new or picture then
            I.set_hand(t, new)
            changed = true
          end
        end
      end
      return changed
    end)
  end
  I.update()
end
-- the drop-down menus of the toolbars. REAPER would number their entries; this one shows the keys
-- and ticks like Logic. reapertino_menus.lua holds the entries
function L.toolbar_menu(name, S)
  -- so that REAPER adds no undo step "ReaScript: Run" for the menu itself
  r.defer(function() end)
  local body =
    dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_menus.lua")[name]
  local midi = name:match("^midi_") and r.MIDIEditor_GetActive()
  local sec = midi and 32060 or 0
  local keys = r.SectionFromUniqueID(sec)
  local function safe(s)
    return (s:gsub("[|\t\r\n]", " "):gsub("^([!#<>])", " %1"):gsub("&", "&&"))
  end
  local o, cmds = {}, {}
  for _, e in ipairs(body) do
    -- e[3]: REAPER's own command, for an installation without our keys
    local id = e and (tonumber(e[1]) or r.NamedCommandLookup(e[1]))
    if id == 0 then
      id = e[3] or 0
    end
    if not e then
      if #o > 0 and o[#o]:sub(-1) ~= "|" then
        o[#o] = o[#o] .. "|"
      end
    elseif id ~= 0 or not tostring(e[1]):find("^_RSREAPERTINO") then
      local text, off = e[2], id == 0
      local key, best = "", 999
      for i = 0, id ~= 0 and r.CountActionShortcuts(keys, id) - 1 or -1 do
        local ok, s = r.GetActionShortcutDesc(keys, id, i)
        -- a window manager like i3 may own the Super keys; those with Alt work
        local long = #s + (s:find("Logo") and not s:find("Alt") and 50 or 0)
        if ok and s ~= "" and not s:find("wheel") and long < best then
          key, best = s, long
        end
      end
      if text == "Undo" or text == "Redo" then -- "Undo Move regions"
        local what = (text == "Undo" and r.Undo_CanUndo2 or r.Undo_CanRedo2)(0)
        off = not what
        text = text .. " " .. (what or ""):gsub("^ReaPertino: ", "")
      end
      cmds[#cmds + 1] = id
      o[#o + 1] = (off and "#" or r.GetToggleCommandStateEx(sec, id) == 1 and "!" or "")
        .. safe(text)
        .. (key ~= "" and "\t" .. key:gsub("Logo", "Super") or "")
    end
  end
  local bar
  if r.BR_Win32_WindowFromPoint then
    -- only a toolbar or the control bar is that low
    bar = r.BR_Win32_WindowFromPoint(r.GetMousePosition())
    local ok, _, a, _, b = r.BR_Win32_GetWindowRect(bar)
    if not ok or math.abs(b - a) > 100 then
      bar = nil
    end
  end
  local id = cmds[gfx.showmenu(table.concat(o, "|"))]
  -- WM_MOUSEMOVE to a place outside: else the button stays lit until the mouse comes back
  if bar then
    r.BR_Win32_SendMessage(bar, 0x200, 0, 0xFFFFFFFF)
  end
  if id then
    if midi then
      r.MIDIEditor_OnCommand(midi, id)
    else
      main(id)
    end
  end
end
-- the display of the control bar. Which key the project is in is a note for you: REAPER has no such setting
function L.lcd_key()
  r.defer(function() end)
  local _, old = r.GetProjExtState(0, EXT, "key")
  old = tonumber(old) or 0
  local o = {}
  local names = {
    "C",
    "Db",
    "D",
    "Eb",
    "E",
    "F",
    "F#",
    "G",
    "Ab",
    "A",
    "Bb",
    "B",
    "C",
    "C#",
    "D",
    "Eb",
    "E",
    "F",
    "F#",
    "G",
    "G#",
    "A",
    "Bb",
    "B",
  }
  for i, n in ipairs(names) do
    o[i] = (i == 13 and "|" or "")
      .. (i - 1 == old and "!" or "")
      .. n
      .. (i < 13 and " major" or " minor")
  end
  local i = math.floor(gfx.showmenu(table.concat(o, "|")))
  if i < 1 or i - 1 == old then
    return
  end
  r.SetProjExtState(0, EXT, "key", tostring(i - 1))
  r.MarkProjectDirty(0)
end
function L.lcd_divisions()
  r.defer(function() end)
  r.SetExtState(
    EXT,
    "lcd_divisions",
    r.GetExtState(EXT, "lcd_divisions") == "1" and "0" or "1",
    true
  )
end
-- no step: Undo would not bring it back, REAPER keeps no settings of the project there
function L.timebase(v)
  edit("Time base of the project", function()
    if not r.SNM_SetIntConfigVar then
      return false
    end
    r.SNM_SetIntConfigVar("itemtimelock", v)
    r.MarkProjectDirty(0)
    return false
  end)
end
-- the tools of the row above the tracks are REAPER's two overrides of the mouse; the pointer is
-- what is left without them
function L.tool_pointer()
  r.defer(function() end)
  for _, id in ipairs({ 42616, 42618 }) do
    if on(id) then
      main(id)
    end
  end
end
-- Waveform zoom: on and off. On it takes the last height that was not normal
function L.waveform_zoom()
  r.defer(function() end)
  local v = tonumber((select(2, r.get_config_var_string("projpeaksgain")))) or 1
  local want = 1
  if v > 1.01 then
    r.SetExtState(EXT, "waveform_zoom", tostring(v), true)
  else
    want = tonumber(r.GetExtState(EXT, "waveform_zoom")) or 3
    if want <= 1.01 then
      want = 3
    end
  end
  if r.SNM_SetDoubleConfigVar then
    r.SNM_SetDoubleConfigVar("projpeaksgain", want)
    r.UpdateArrange()
  end
end
-- Tuner: ReaTune as an input effect of the selected audio track, record enabled so that it hears
-- the input (not monitored, that
-- could howl). Once more: gone, and the track is as before
function L.tuner()
  local function find(t)
    for i = 0, r.TrackFX_GetRecCount(t) - 1 do
      local _, n = r.TrackFX_GetNamedConfigParm(t, 0x1000000 + i, "renamed_name")
      if n == "Tuner" then
        return 0x1000000 + i
      end
    end
  end
  local found = false
  for _, t in ipairs(all_tracks()) do
    local i = find(t)
    if i then
      found = true
      edit("Tuner off", function()
        r.TrackFX_Delete(t, i)
        local _, s = r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_tuner", "", false)
        if s == "0" then
          r.SetMediaTrackInfo_Value(t, "I_RECARM", 0)
        end
        r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_tuner", "", true)
      end)
    end
  end
  if found then
    return
  end
  local t = r.GetSelectedTrack(0, 0)
  local input = t and r.GetMediaTrackInfo_Value(t, "I_RECINPUT") or -1
  if not t or input < 0 or input >= 4096 then
    tell("Select an audio track with an input first")
    return
  end
  if r.GetPlayState() & 4 == 4 then
    tell("Not while recording")
    return
  end
  edit("Tuner on", function()
    local i = r.TrackFX_AddByName(t, "ReaTune", true, -1)
    if i < 0 then
      return false
    end
    i = i % 0x1000000 + 0x1000000
    r.TrackFX_SetNamedConfigParm(t, i, "renamed_name", "Tuner")
    r.GetSetMediaTrackInfo_String(
      t,
      "P_EXT:reapertino_tuner",
      ("%d"):format(r.GetMediaTrackInfo_Value(t, "I_RECARM")),
      true
    )
    r.SetMediaTrackInfo_Value(t, "I_RECARM", 1)
    r.TrackFX_Show(t, i, 3)
  end)
end
-- Freeze, the snowflake in the track header. off: false freezes the selected tracks, true unfreezes
-- them. nil is the button: the track
-- under the mouse, or all selected ones when it is one of them (as with Mute), and the state of
-- that track decides. REAPER keeps the regions and plug-ins inside the track and gives them back.
-- The tracks in a frozen stack only lose their way to the stack and would still use processing
-- power, so they are muted, with a mark to undo exactly that.
function L.freeze(off)
  local MARK, count =
    "P_EXT:reapertino_freeze_mute", function(t)
      return r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT")
    end
  local hit, what
  -- REAPER does not say which button of the theme it is
  if off == nil then
    hit, what = r.GetThingFromPoint(r.GetMousePosition())
    if not hit or not what:find("^tcp") then
      quiet()
      return
    end
  end
  if r.GetPlayState() & 4 == 4 then
    tell("Not while recording")
    return
  end
  local selected = tracks()
  local list = selected
  if hit and not r.IsTrackSelected(hit) then
    list = { hit }
  end
  if #list == 0 then
    tell("Select a track first")
    return
  end
  if hit then
    off = count(hit) > 0
  end
  local chosen = {}
  for _, t in ipairs(list) do
    chosen[t] = true
  end
  local function inside(t, stack)
    local p = r.GetParentTrack(t)
    while p do
      if p == stack then
        return true
      end
      p = r.GetParentTrack(p)
    end
    return false
  end
  local function within(stack)
    local o = {}
    for _, t in ipairs(all_tracks()) do
      if inside(t, stack) then
        o[#o + 1] = t
      end
    end
    return o
  end
  -- it, or a track in it, also feeds a track outside of the stack, a reverb for example: muting
  -- would take that away
  local function sends_out(t, stack)
    for _, c in ipairs(all_tracks()) do
      if c == t or inside(c, t) then
        if r.GetTrackNumSends(c, 1) > 0 then
          return true
        end
        for i = 0, r.GetTrackNumSends(c, 0) - 1 do
          local d = r.GetTrackSendInfo_Value(c, 0, i, "P_DESTTRACK")
          if d ~= stack and not inside(d, stack) then
            return true
          end
        end
      end
    end
  end
  local function has_regions(t)
    if r.CountTrackMediaItems(t) > 0 then
      return true
    end
    for _, c in ipairs(within(t)) do
      if r.CountTrackMediaItems(c) > 0 then
        return true
      end
    end
    return false
  end
  local todo, empty = {}, false
  for _, t in ipairs(list) do
    local p, covered = r.GetParentTrack(t), false
    while p do
      covered = covered or chosen[p]
      p = r.GetParentTrack(p)
    end
    -- the stack around it freezes it as well
    if (count(t) > 0) == off and (off or not covered) then
      if off or has_regions(t) then
        todo[#todo + 1] = t
      else
        empty = true
      end
    end
  end
  if #todo == 0 then
    tell(
      empty and "There are no regions to freeze"
        or off and "This track is not frozen"
        or "This track is frozen already"
    )
    return
  end
  edit(off and "Unfreeze track" or "Freeze track", function()
    local done = false
    for _, t in ipairs(todo) do
      local before = count(t)
      r.SetOnlyTrackSelected(t)
      main(off and 41644 or 41223)
      if count(t) ~= before then
        done = true
        local kids, all_muted, marked = {}, true, false
        for _, c in ipairs(within(t)) do
          if r.GetParentTrack(c) == t then
            kids[#kids + 1] = c
            if r.GetMediaTrackInfo_Value(c, "B_MUTE") == 0 then
              all_muted = false
            end
            if select(2, r.GetSetMediaTrackInfo_String(c, MARK, "", false)) ~= "" then
              marked = true
            end
          end
        end
        if not off then
          for _, c in ipairs(kids) do
            if r.GetMediaTrackInfo_Value(c, "B_MUTE") == 0 and not sends_out(c, t) then
              r.SetMediaTrackInfo_Value(c, "B_MUTE", 1)
              r.GetSetMediaTrackInfo_String(c, MARK, "1", true)
            end
          end
        elseif count(t) == 0 then
          -- no marks and every one muted: muted by hand after freezing, or the frozen file would be
          -- silent
          for _, c in ipairs(kids) do
            if
              not marked and all_muted
              or select(2, r.GetSetMediaTrackInfo_String(c, MARK, "", false)) ~= ""
            then
              r.SetMediaTrackInfo_Value(c, "B_MUTE", 0)
            end
            r.GetSetMediaTrackInfo_String(c, MARK, "", true)
          end
        end
      end
    end
    for _, t in ipairs(all_tracks()) do
      r.SetTrackSelected(t, false)
    end
    for _, t in ipairs(selected) do
      r.SetTrackSelected(t, true)
    end
    return done
  end)
  -- the button changes at once
  dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_track_icons.lua").update()
end
-- REAPER's glue calls the result "Kick-glued". Logic keeps the name of the first region. Audio and
-- MIDI of one track do not become one region
local function glue()
  local first = {}
  local function key(it, tk)
    return r.GetTrackGUID(track_of(it)) .. tostring(tk and r.TakeIsMIDI(tk))
  end
  for _, it in ipairs(items()) do
    local tk = r.GetActiveTake(it)
    local k = key(it, tk)
    if tk and (not first[k] or pos(it) < first[k][1]) then
      first[k] = { pos(it), r.GetTakeName(tk) }
    end
  end
  main(40362)
  for _, it in ipairs(items()) do
    local tk = r.GetActiveTake(it)
    local f = first[key(it, tk)]
    if f and tk and r.GetTakeName(tk):find("glued", 1, true) then
      r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", f[2], true)
    end
  end
end
function L.join() -- locked regions stay as they are
  edit("Join regions", function()
    local out = {}
    for _, it in ipairs(items()) do
      if locked(it) then
        out[#out + 1] = it
      end
    end
    for _, it in ipairs(out) do
      r.SetMediaItemSelected(it, false)
    end
    local any = #items() > 0
    if any then
      glue()
    end
    for _, it in ipairs(out) do
      r.SetMediaItemSelected(it, true)
    end
    return any
  end)
end
-- the panels: they run until they are closed, see reapertino_ui.lua
function L.panel(name)
  dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_panel_" .. name .. ".lua")
end
-- list editors, page: "event", "marker", "tempo" or "signature" opens that list, also when the
-- panel is open already. Without a page: show or hide
function L.lists(page)
  if not page then
    return L.panel("lists")
  end
  quiet()
  r.SetExtState("ReaPertinoLive", "ListsPage", page, false)
  local id = r.NamedCommandLookup("_RSREAPERTINO_LISTS")
  if id ~= 0 and r.GetToggleCommandState(id) ~= 1 then
    main(id)
  end
end
-- the loops are a view of the library: opens it there. Pressed again while the loops are shown: the panel closes
function L.loops()
  quiet()
  local id = r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")
  if id == 0 then
    return
  end
  if
    r.GetToggleCommandState(id) == 1
    and r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LOOPS")) == 1
  then
    main(id)
    return
  end
  r.SetExtState("ReaPertinoLive", "LibraryLoops", "1", false)
  if r.GetToggleCommandState(id) ~= 1 then
    main(id)
  end
end
-- opens the library if it is closed; the text goes into its search field
function L.library_search()
  quiet()
  r.SetExtState("ReaPertinoLive", "LibrarySearch", "1", false)
  local id = r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")
  if id ~= 0 and r.GetToggleCommandState(id) ~= 1 then
    main(id)
  end
end
-- Flex of the selected regions on or off. The panel does it, it knows their hits; closed, it opens
-- first and only shows them
function L.flex_power()
  quiet()
  local id = r.NamedCommandLookup("_RSREAPERTINO_FLEX")
  if id == 0 then
    return
  end
  if r.GetToggleCommandState(id) == 1 then
    r.SetExtState("ReaPertinoLive", "FlexPower", tostring(r.time_precise()), false)
  else
    main(id)
  end
end
-- takes: fixed lanes when the track has them, classic takes otherwise
function L.take(dir)
  local it = r.GetSelectedMediaItem(0, 0)
  local t = it and track_of(it) or r.GetSelectedTrack(0, 0)
  if not t then
    return
  end
  if r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 2 then
    local sel = tracks()
    r.SetOnlyTrackSelected(t)
    main(dir > 0 and 42482 or 42481)
    r.SetTrackSelected(t, false)
    for _, x in ipairs(sel) do
      r.SetTrackSelected(x, true)
    end
  elseif it then
    main(dir > 0 and 40125 or 40126)
  else
  end
end
function L.toggle_take_folder()
  local it = r.GetSelectedMediaItem(0, 0)
  local t = it and track_of(it) or r.GetSelectedTrack(0, 0)
  if t and r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 2 then
    edit("Un/disclose take folder", function()
      r.SetMediaTrackInfo_Value(
        t,
        "C_LANESCOLLAPSED",
        r.GetMediaTrackInfo_Value(t, "C_LANESCOLLAPSED") > 0 and 0 or 1
      )
      r.TrackList_AdjustWindows(false)
    end)
  else
    main(40435)
  end
end
function L.flatten_merge() -- every region by itself: they are not joined
  edit_regions("Flatten and merge takes", function()
    local list, out = free_items(), {}
    if #list == 0 then
      return false
    end
    for _, it in ipairs(items()) do
      if locked(it) then
        out[#out + 1] = it
      end
    end
    for _, it in ipairs(list) do
      select_only({ it })
      main(40131)
      glue()
      out[#out + 1] = r.GetSelectedMediaItem(0, 0)
    end
    select_only(out)
  end)
end

-- views and windows
-- -------------------------------------------------------------------------------------------------------
-- Z: zoom to the marquee or the selected regions (else to everything), next press returns to the view before
local function arrange_height() -- in pixels, needs SWS
  local w = r.BR_Win32_FindWindowEx
    and r.BR_Win32_FindWindowEx(
      r.BR_Win32_HwndToString(r.GetMainHwnd()),
      "0",
      "REAPERTrackListWindow",
      "",
      true,
      false
    )
  local ok, _, t, _, e
  if w then
    ok, _, t, _, e = r.BR_Win32_GetWindowRect(w)
  end
  return ok and math.abs(e - t) - 18 or nil -- the scroll bar is inside
end
-- scrolls until the track is at the height y; REAPER scrolls in steps
local function track_at(t, y)
  quiet()
  for _ = 1, 6 do
    local d = r.GetMediaTrackInfo_Value(t, "I_TCPY") - y
    local n = math.floor(math.abs(d) / 8 + 0.5) * (d < 0 and -1 or 1)
    if n == 0 then
      return
    end
    r.CSurf_OnScroll(0, n)
  end
end
function L.toggle_zoom(section)
  local tk, ed = midi_take(section)
  if tk then
    local key = "midizoom"
    local sel = false
    for _, n in ipairs(notes(tk)) do
      sel = sel or n.sel
    end
    local st = sel and r.GetExtState(EXT, key) ~= "sel" and "sel" or "all"
    r.SetExtState(EXT, key, st, false)
    r.MIDIEditor_OnCommand(ed, st == "sel" and 40725 or 40466)
    return
  end
  -- REAPER's own "toggle zoom to selected items" makes an undo step and loses the old heights when
  -- the selection changes in between
  local before = {}
  local function heights(old)
    local o = {}
    for _, t in ipairs(all_tracks()) do
      o[#o + 1] = guid(t)
        .. "="
        .. math.floor(old and before[t] or r.GetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE"))
    end
    return table.concat(o, ",")
  end
  local proj = tostring(r.EnumProjects(-1)):gsub("%s", "")
  local a, b = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  local first = r.GetTrack(0, 0)
  local p, za, zb, oa, ob, y0, hs = r.GetExtState(EXT, "zoom")
    :match("^(%S+) (%S+) (%S+) (%S+) (%S+) (%S+) (%S*)$")
  local function height_in(s, t)
    local g = guid(t)
    local i = s:find(g .. "=", 1, true)
    return i and tonumber(s:match("^%-?%d+", i + #g + 1))
  end
  -- tracks that still have the height of the last Z: their height before that
  local given = r.GetExtState(EXT, "zoomed")
  before = {}
  if p == proj then
    for _, t in ipairs(all_tracks()) do
      local h, o = math.floor(r.GetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE")), height_in(hs, t)
      if o and o ~= h and height_in(given, t) == h then
        before[t] = o
      end
    end
  end
  -- still zoomed, scrolled perhaps: go back
  if
    p == proj
    and math.abs((b - a) - (zb - za)) < (b - a) * 0.02
    and (math.abs(a - za) < (b - a) * 0.02 or next(before))
  then
    view(function()
      for _, t in ipairs(all_tracks()) do
        local h = height_in(hs, t)
        if h then
          r.SetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE", h)
        end
      end
      r.TrackList_AdjustWindows(false)
    end)
    if first then
      track_at(first, tonumber(y0))
    end
    r.GetSet_ArrangeView2(0, true, 0, 0, tonumber(oa), tonumber(ob))
    r.SetExtState(EXT, "zoom", "", false)
    r.SetExtState(EXT, "zoomed", "", false)
    return
  end
  local x, y = razor()
  local I = items()
  if not x then
    for _, it in ipairs(I) do
      x = math.min(x or pos(it), pos(it))
      y = math.max(y or 0, pos(it) + len(it))
    end
  end
  if not x then
    x, y = 0, r.GetProjectLength(0)
  end
  if y <= x then
    return
  end
  local old, y1, top =
    heights(true), first and math.floor(r.GetMediaTrackInfo_Value(first, "I_TCPY")) or 0, nil
  view(function()
    local want, H, T, lanes = {}, arrange_height(), {}, 0
    if not H then
      return
    end
    -- a closed stack stands for its tracks
    local function add(t)
      want[t] = true
      t = r.GetParentTrack(t)
      while t do
        if r.GetMediaTrackInfo_Value(t, "I_FOLDERCOMPACT") == 2 then
          want[t] = true
        end
        t = r.GetParentTrack(t)
      end
    end
    for _, m in ipairs(marquee() or {}) do
      add(m.t)
    end
    if not next(want) then
      for _, it in ipairs(I) do
        add(track_of(it))
      end
    end
    local from, to
    local all = {}
    for _, t in ipairs(all_tracks()) do
      if shown(t) then
        all[#all + 1] = t
        if want[t] or not next(want) then
          from = from or #all
          to = #all
        end
      end
    end
    if not from then
      return
    end
    for n = from, to do
      T[#T + 1] = all[n]
      lanes = lanes
        + r.GetMediaTrackInfo_Value(all[n], "I_WNDH")
        - r.GetMediaTrackInfo_Value(all[n], "I_TCPH")
    end
    for _, t in ipairs(T) do
      r.SetMediaTrackInfo_Value(t, "I_HEIGHTOVERRIDE", math.max(24, math.floor((H - lanes) / #T)))
    end
    r.TrackList_AdjustWindows(false)
    top = T[1]
  end)
  if top then
    track_at(top, 0)
  end
  local m = (y - x) * 0.03
  r.GetSet_ArrangeView2(0, true, 0, 0, math.max(0, x - m), y + m)
  local na, nb = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  r.SetExtState(
    EXT,
    "zoom",
    string.format("%s %.6f %.6f %.6f %.6f %d %s", proj, na, nb, a, b, y1, old),
    false
  )
  r.SetExtState(EXT, "zoomed", heights(), false)
end
-- a whole window further: sideways without changing the zoom, up and down over the tracks
function L.page(dx, dy)
  local a, b = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
  if dx ~= 0 then
    local d = math.max(-a, (b - a) * dx)
    r.GetSet_ArrangeView2(0, true, 0, 0, a + d, b + d)
    return
  end
  local h = arrange_height()
  if h then
    r.CSurf_OnScroll(0, math.max(1, math.floor(h / 8) - 2) * dy)
  else
    main(dy > 0 and 40139 or 40138)
  end
end
-- shows the marquee, the selected regions, or without any the selected tracks. The zoom stays
function L.scroll_to_selection()
  local I = items()
  local a, b = razor()
  local t
  if not a then
    for _, it in ipairs(I) do
      a = math.min(a or pos(it), pos(it))
      b = math.max(b or 0, pos(it) + len(it))
    end
  end
  if a then
    local x, y = r.GetSet_ArrangeView2(0, false, 0, 0, 0, 0)
    if a < x or b > y then
      local s = math.max(0, b - a < y - x and (a + b - y + x) / 2 or a - (y - x) * 0.05)
      r.GetSet_ArrangeView2(0, true, 0, 0, s, s + y - x)
    end
    local o = marquee()
    t = o and o[1].t or track_of(I[1])
  end
  view(function()
    if not t then
      main(40913)
      return
    end
    local sel = tracks()
    r.SetOnlyTrackSelected(t)
    main(40913)
    r.SetTrackSelected(t, false)
    for _, x in ipairs(sel) do
      r.SetTrackSelected(x, true)
    end
  end)
end
-- Tab: the keys go to the tracks or to the piano roll
function L.key_focus(where, section)
  quiet()
  local ed = r.MIDIEditor_GetActive()
  if where == "main" or midi_take(section) or not ed then
    if r.BR_Win32_SetForegroundWindow and ed and r.DockIsChildOfDock(ed) < 0 then
      r.BR_Win32_SetForegroundWindow(r.GetMainHwnd())
    end
    arrange_focus()
    return
  end
  if r.DockIsChildOfDock(ed) >= 0 then
    r.DockWindowActivate(ed)
  end
  if r.BR_Win32_SetFocus then
    if r.DockIsChildOfDock(ed) < 0 then
      r.BR_Win32_SetForegroundWindow(ed)
    end
    r.BR_Win32_SetFocus(ed)
  end
end
-- T: the tools of the row above the tracks as a menu; T once more takes the pointer. Alt+Page
-- Up/Down: the tool before or after
local TOOLS = { { 0, "Poin&ter Tool" }, { 42616, "&Marquee Tool" }, { 42618, "&Razor Tool" } }
function L.tool(dir)
  quiet()
  local now = on(42616) and 2 or on(42618) and 3 or 1
  local new
  if dir == 0 then
    local o = {}
    for i, x in ipairs(TOOLS) do
      o[i] = (i == now and "!" or "") .. x[2]
    end
    gfx.x, gfx.y = r.GetMousePosition()
    new = math.floor(gfx.showmenu(table.concat(o, "|")))
    if new < 1 then
      return
    end
  else
    new = (now - 1 + dir) % #TOOLS + 1
  end
  if new == now then
    return
  end
  if now ~= 1 then
    main(TOOLS[now][1])
  end
  if new ~= 1 then
    main(TOOLS[new][1])
  end
end
-- Command-E: the render window, set to one file per selected track or for all tracks, with the
-- names of the tracks. When it closes, your own source and file name come back (needs SWS)
function L.export_tracks(all)
  quiet()
  local sel = tracks()
  -- not REAPER's "select all": it leaves out hidden tracks, and their files would be missing
  if all then
    if r.CountTracks(0) == 0 then
      return
    end
    view(function()
      for _, t in ipairs(all_tracks()) do
        r.SetTrackSelected(t, true)
      end
    end)
  elseif r.CountSelectedTracks(0) == 0 then
    tell("Select tracks first")
    return
  end
  -- without SWS nothing would bring your settings back
  if not r.BR_Win32_FindWindowEx then
    main(40015)
    return
  end
  -- the bits of RENDER_SETTINGS that say what is rendered
  local SOURCE = 1 | 2 | 8 | 32 | 64 | 128 | 4096
  local p = r.EnumProjects(-1)
  local old = math.floor(r.GetSetProjectInfo(p, "RENDER_SETTINGS", 0, false))
  local start, seen = r.time_precise(), false
  -- 3: selected tracks (stems)
  r.GetSetProjectInfo(p, "RENDER_SETTINGS", old & ~SOURCE | 3, true)
  local _, name = r.GetSetProjectInfo_String(p, "RENDER_PATTERN", "", false)
  local ours = not name:find("$track", 1, true)
  if ours then
    r.GetSetProjectInfo_String(p, "RENDER_PATTERN", "$track", true)
  end
  main(40015)
  local function wait()
    local open = false
    for _, n in ipairs({ "Render to File", "Rendering to File..." }) do
      open = open or r.BR_Win32_FindWindowEx("0", "0", "", n, false, true) ~= nil
    end
    seen = seen or open
    if open or not seen and r.time_precise() - start < 3 then
      r.defer(wait)
      return
    end
    -- else the next command would change hidden tracks too
    if all and r.EnumProjects(-1) == p and r.CountSelectedTracks(0) == r.CountTracks(0) then
      for _, t in ipairs(all_tracks()) do
        r.SetTrackSelected(t, false)
      end
      for _, t in ipairs(sel) do
        if r.ValidatePtr(t, "MediaTrack*") then
          r.SetTrackSelected(t, true)
        end
      end
    end
    if r.ValidatePtr(p, "ReaProject*") then
      local now = math.floor(r.GetSetProjectInfo(p, "RENDER_SETTINGS", 0, false))
      if now & SOURCE == 3 then
        r.GetSetProjectInfo(p, "RENDER_SETTINGS", now & ~SOURCE | old & SOURCE, true)
      end
      if
        ours and select(2, r.GetSetProjectInfo_String(p, "RENDER_PATTERN", "", false)) == "$track"
      then
        r.GetSetProjectInfo_String(p, "RENDER_PATTERN", name, true)
      end
    end
  end
  wait()
end
-- zoom level only (time and track height), kept in the project. The track height needs the SWS extension
function L.zoom_save(n)
  local v = r.APIExists("SNM_GetIntConfigVar") and r.SNM_GetIntConfigVar("vzoom2", -1) or -1
  r.SetProjExtState(0, EXT, "zoom" .. n, r.GetHZoomLevel() .. " " .. v)
  r.MarkProjectDirty(0)
end
function L.zoom_recall(n)
  local _, s = r.GetProjExtState(0, EXT, "zoom" .. n)
  local h, v = s:match("^(%S+) (%S+)$")
  if not h then
    return
  end
  r.adjustZoom(tonumber(h), 1, true, -1)
  if tonumber(v) >= 0 and r.APIExists("SNM_SetIntConfigVar") then
    r.SNM_SetIntConfigVar("vzoom2", math.floor(tonumber(v)))
    r.TrackList_AdjustWindows(false)
  end
end
-- 1-9: REAPER's window sets. A number without a set yet stores the current layout (REAPER asks for
-- a name). The preference
-- "auto-save when switching screensets" (set by the installer) keeps the layout you leave, as Logic does
function L.screenset(n)
  local f = io.open(r.GetResourcePath() .. "/reaper-screensets.ini")
  local s = f and f:read("a") or ""
  if f then
    f:close()
  end
  -- the first set that you store writes all ten, the others empty
  local i = s:find("[sset" .. n - 1 .. "]", 1, true)
  local mask = i and s:match("\nmask=(%-?%d+)", i) or "0"
  main((mask ~= "0" and 40454 or 40474) + n - 1)
end
-- piano roll, score, event list: opens the selected region in that view, the same key closes it again
function L.editor(mode, toggle)
  local cmd = ({ piano = 40042, score = 40954, list = 40056 })[mode]
  local ed = r.MIDIEditor_GetActive()
  if
    ed
    and r.DockIsChildOfDock(ed) >= 0
    and r.APIExists("BR_Win32_IsWindowVisible")
    and not r.BR_Win32_IsWindowVisible(ed)
  then
    -- it stood behind the mixer: bring it to the front
    r.DockWindowActivate(ed)
    r.MIDIEditor_OnCommand(ed, cmd)
    return
  end
  if ed then
    local is = r.GetToggleCommandStateEx(32060, cmd) == 1
      or r.GetToggleCommandStateEx(32061, cmd) == 1
    if is and toggle then
      r.MIDIEditor_OnCommand(ed, 2)
    else
      r.MIDIEditor_OnCommand(ed, cmd)
    end
    return
  end
  local it
  for _, x in ipairs(items()) do
    local tk = r.GetActiveTake(x)
    if tk and r.TakeIsMIDI(tk) then
      it = x
      break
    end
  end
  if not it then
    tell("Select a MIDI region first")
    return
  end
  main(40153)
  ed = r.MIDIEditor_GetActive()
  if ed then
    r.MIDIEditor_OnCommand(ed, cmd)
  end
end
-- [ and ]: previous/next preset of the focused plug-in, else of the instrument or first plug-in on the selected track
function L.preset(dir)
  local ok, tn, itn, fx = r.GetFocusedFX2()
  local t
  if ok & 2 == 2 then -- on a region: fx = take << 16 | place in its chain
    local tr = r.GetTrack(0, tn - 1)
    local it = tr and r.GetTrackMediaItem(tr, itn)
    local tk = it and r.GetTake(it, fx >> 16)
    if not tk then
      return
    end
    edit("Plug-in preset", function()
      return r.TakeFX_NavigatePresets(tk, fx & 0xFFFF, dir)
    end)
    return
  end
  if ok & 1 == 1 and itn < 0 then
    t = tn == 0 and r.GetMasterTrack(0) or r.GetTrack(0, tn - 1)
  else
    t = focused_track()
    if t and not r.IsTrackSelected(t) then
      t = r.GetSelectedTrack(0, 0)
    end
    fx = t and math.max(0, r.TrackFX_GetInstrument(t))
  end
  if not t or r.TrackFX_GetCount(t) == 0 then
    return
  end
  edit("Plug-in preset", function()
    return r.TrackFX_NavigatePresets(t, fx, dir)
  end)
end

-- piano roll
-- --------------------------------------------------------------------------------------------------------------
-- Shift-Up/Down: keep only the highest or lowest note of each chord (of the selection, or of all notes without one)
-- pick(all notes) returns a function(note) -> selected?
local function midi_select(section, pick)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit("Select notes", function() -- REAPER counts a selection of notes as a step
    local N = notes(tk)
    local keep = pick(N)
    if not keep then
      return false
    end
    local any = false
    for _, n in ipairs(N) do
      local k = keep(n) and true or false
      if k ~= n.sel then
        r.MIDI_SetNote(tk, n.i, k, nil, nil, nil, nil, nil, nil, true)
        any = true
      end
    end
    if any then
      r.MIDI_Sort(tk)
    end
    return any
  end)
end
-- Left and Right: the next note. REAPER's own command shows it too, but takes the playhead along;
-- while playing it would even jump
function L.midi_step(dir, section)
  local tk, ed = midi_take(section)
  if not tk then
    return
  end
  if r.GetPlayState() & 1 == 0 then
    local c = r.GetCursorPosition()
    view(function()
      r.MIDIEditor_OnCommand(ed, dir > 0 and 40413 or 40414)
      r.SetEditCurPos2(0, c, false, false)
    end)
    return
  end
  midi_select(section, function(N)
    local at
    for i, n in ipairs(N) do
      if n.sel and (dir > 0 or not at) then
        at = i
      end
    end
    local to = at and at + dir or 1
    return N[to] and function(n)
      return n == N[to]
    end
  end)
end
function L.midi_paste(section) -- the playhead stays
  local tk, ed = midi_take(section)
  if not tk then
    return
  end
  local c = r.GetCursorPosition()
  local it = r.GetMediaItemTake_Item(tk)
  if c < pos(it) - 1e-6 or c >= pos(it) + len(it) then
    tell("The playhead is outside the region")
    return
  end
  edit("Paste notes", function()
    r.MIDIEditor_OnCommand(ed, 40011)
    r.SetEditCurPos2(0, c, false, false)
  end)
end
function L.midi_extreme(high, section)
  midi_select(section, function(N)
    local any, best = false, {}
    for _, n in ipairs(N) do
      any = any or n.sel
    end
    for _, n in ipairs(N) do
      if n.sel or not any then
        local b = best[n.a]
        if not b or (high and n.p > b.p) or (not high and n.p < b.p) then
          best[n.a] = n
        end
      end
    end
    return function(n)
      return best[n.a] == n
    end
  end)
end
function L.midi_following(section)
  midi_select(section, function(N)
    local min
    for _, n in ipairs(N) do
      if n.sel then
        min = math.min(min or n.a, n.a)
      end
    end
    return min and function(n)
      return n.a >= min
    end
  end)
end

-- pitch: Control-Shift-F, the notes behind the selected ones with their pitches
function L.midi_same(what, section)
  midi_select(section, function(N)
    local tk = midi_take(section)
    local want, any = {}, false
    local function mark(n)
      if what == "following" then
        return n.p
      elseif what == "channel" then
        return n.ch
      elseif what == "similar" then
        return n.p % 12
      end
      local q = r.MIDI_GetProjQNFromPPQPos(tk, n.a)
      local _, bar = r.TimeMap_QNToMeasures(0, q + 1e-6)
      return string.format("%.3f", q - bar)
    end
    for _, n in ipairs(N) do
      if n.sel then
        local k = mark(n)
        want[k] = math.min(want[k] or n.a, n.a)
        any = true
      end
    end
    return any
      and function(n)
        local a = want[mark(n)]
        return a ~= nil and (what ~= "following" or n.a >= a)
      end
  end)
end
-- notes of one pitch and channel that sound at the same time
function L.midi_overlapped(section)
  midi_select(section, function(N)
    local hit, last = {}, {}
    for _, n in ipairs(N) do
      local k = n.p * 16 + n.ch
      local x = last[k]
      if x and n.a < x.b then
        hit[x] = true
        hit[n] = true
      end
      if not x or n.b > x.b then
        last[k] = n
      end
    end
    return function(n)
      return hit[n] or false
    end
  end)
end
function L.midi_end(dir, section)
  midi_select(section, function(N)
    local x = N[dir < 0 and 1 or #N]
    return x and function(n)
      return n == x
    end
  end)
end
-- by the nudge value; a division is a grid step of the piano roll. All selected notes go the same way
function L.midi_nudge(what, dir, section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit(what == "position" and "Nudge notes" or "Nudge length", function()
    local N, key = {}, what == "position" and "a" or "b"
    for _, n in ipairs(notes(tk)) do
      if n.sel then
        N[#N + 1] = n
      end
    end
    if #N == 0 then
      return false
    end
    local t = r.MIDI_GetProjTimeFromPPQPos(tk, N[1][key])
    local d = math.floor(
      r.MIDI_GetPPQPosFromProjTime(tk, nudged(t, dir, r.MIDI_GetGrid(tk))) - N[1][key] + 0.5
    )
    if d == 0 then
      d = dir
    end
    -- in front of the region nothing would be audible
    if
      key == "a"
      and N[1].a + d
        < math.floor(r.MIDI_GetPPQPosFromProjTime(tk, pos(r.GetMediaItemTake_Item(tk))) + 0.5)
    then
      return false
    end
    local any = false
    for _, n in ipairs(N) do
      if key == "a" or n.b + d > n.a then
        r.MIDI_SetNote(
          tk,
          n.i,
          nil,
          nil,
          key == "a" and n.a + d or n.a,
          n.b + d,
          nil,
          nil,
          nil,
          true
        )
        any = true
      end
    end
    if any then
      r.MIDI_Sort(tk)
    end
    return any
  end)
end
function L.midi_split_locators(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit("Split notes at locators", function()
    local a, b = locators()
    if b <= a then
      return false
    end
    local any = false
    for _, t in ipairs({ a, b }) do
      local x = math.floor(r.MIDI_GetPPQPosFromProjTime(tk, t) + 0.5)
      for _, n in ipairs(notes(tk)) do
        if n.sel and n.a < x and x < n.b then
          r.MIDI_SetNote(tk, n.i, nil, nil, nil, x, nil, nil, nil, true)
          r.MIDI_InsertNote(tk, true, n.mute, x, n.b, n.ch, n.p, n.v, true)
          any = true
        end
      end
      r.MIDI_Sort(tk)
    end
    return any
  end)
end
function L.midi_to_playhead_next(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  local N, last = notes(tk), nil
  for i, n in ipairs(N) do
    if n.sel then
      last = i
    end
  end
  if not last then
    return
  end
  -- the notes cannot go there: the next one stays unselected too
  if cursor() < pos(r.GetMediaItemTake_Item(tk)) - 1e-6 then
    return
  end
  local x = N[last + 1]
  edit("Move notes to playhead, select next", function()
    L.midi_to_playhead(section)
    local hit
    for _, n in ipairs(notes(tk)) do
      if x and not n.sel and n.a == x.a and n.b == x.b and n.p == x.p and n.ch == x.ch then
        hit = n.i
      end
    end
    if hit then
      for _, n in ipairs(notes(tk)) do
        r.MIDI_SetNote(tk, n.i, n.i == hit, nil, nil, nil, nil, nil, nil, true)
      end
      r.MIDI_Sort(tk)
    end
  end)
end

-- the notes once more, directly behind themselves: the distance is their length in whole beats, or
-- in grid steps when it is less than a beat
function L.midi_repeat(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit("Repeat notes", function()
    local N, a, b = {}, nil, nil
    for _, n in ipairs(notes(tk)) do
      if n.sel then
        N[#N + 1] = n
        a = math.min(a or n.a, n.a)
        b = math.max(b or n.b, n.b)
      end
    end
    if #N == 0 then
      return false
    end
    local q = r.MIDI_GetProjQNFromPPQPos(tk, 0)
    local beat = r.MIDI_GetPPQPosFromProjQN(tk, q + 1)
    local step = beat
    if b - a <= beat * 31 / 32 then
      step = math.max(1, beat * r.MIDI_GetGrid(tk))
    end
    local d = math.floor(math.max(1, math.ceil((b - a - beat / 32) / step)) * step + 0.5)
    for _, n in ipairs(N) do
      r.MIDI_SetNote(tk, n.i, false, nil, nil, nil, nil, nil, nil, true)
    end
    for _, n in ipairs(N) do
      r.MIDI_InsertNote(tk, true, n.mute, n.a + d, n.b + d, n.ch, n.p, n.v, true)
    end
    r.MIDI_Sort(tk)
  end)
end
-- the first selected note goes to the playhead, the others keep their distance. In front of the
-- region nothing would be audible
function L.midi_to_playhead(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit("Move notes to playhead", function()
    local t, a = cursor(), nil
    if t < pos(r.GetMediaItemTake_Item(tk)) - 1e-6 then
      return false
    end
    local N = notes(tk)
    for _, n in ipairs(N) do
      if n.sel then
        a = math.min(a or n.a, n.a)
      end
    end
    if not a then
      return false
    end
    local d = math.floor(r.MIDI_GetPPQPosFromProjTime(tk, t) + 0.5) - a
    for _, n in ipairs(N) do
      if n.sel then
        r.MIDI_SetNote(tk, n.i, nil, nil, n.a + d, n.b + d, nil, nil, nil, true)
      end
    end
    r.MIDI_Sort(tk)
  end)
end

-- the start of the selected notes half way to the grid of the piano roll, their length stays. Each
-- press halves what is left
function L.midi_quantize_half(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  edit("Quantize notes half way", function()
    local step, swing = r.MIDI_GetGrid(tk)
    local any = false
    if not step or step <= 0 then
      return false
    end
    -- the nearest grid line, counted from the bar; swing delays every second one
    local function line(q)
      local _, bar = r.TimeMap_QNToMeasures(0, q + 1e-6)
      local k, best = math.floor((q - bar) / step), nil
      for i = k - 1, k + 2 do
        local x = bar + (i + (i % 2) * (swing or 0) * 0.5) * step
        if not best or math.abs(x - q) <= math.abs(best - q) + 1e-6 then
          best = x
        end
      end
      return best
    end
    for _, n in ipairs(notes(tk)) do
      if n.sel then
        local g = r.MIDI_GetPPQPosFromProjQN(tk, line(r.MIDI_GetProjQNFromPPQPos(tk, n.a)))
        local d = (g - n.a) / 2
        d = d < 0 and math.floor(d) or math.ceil(d)
        if math.abs(g - n.a) < 0.5 then
          d = 0
        end
        if d ~= 0 then
          r.MIDI_SetNote(tk, n.i, nil, nil, n.a + d, n.b + d, nil, nil, nil, true)
          any = true
        end
      end
    end
    if not any then
      return false
    end
    r.MIDI_Sort(tk)
  end)
end
-- MIDI Draw: closes the velocity and controller lanes under the notes, and opens them again as high
-- as they were. They are part of the region's
-- state, which would load its plug-ins again when it has some: such a region keeps its lanes
function L.midi_draw(section)
  local tk = midi_take(section)
  if not tk then
    return
  end
  local it, at =
    r.GetMediaItemTake_Item(tk), math.floor(r.GetMediaItemTakeInfo_Value(tk, "IP_TAKENUMBER"))
  for i = 0, r.CountTakes(it) - 1 do
    local x = r.GetTake(it, i)
    if x and r.TakeFX_GetCount(x) > 0 then
      return
    end
  end
  local ok, chunk = r.GetItemStateChunk(it, "", false)
  if not ok then
    return
  end
  local take, heights, out = 0, {}, {}
  for l in chunk:gmatch("[^\n]+") do
    if l:match("^TAKE%f[%s\0]") then
      take = take + 1
    end
    local kind, h = l:match("^VELLANE (%S+) (%d+)")
    h = take == at and kind ~= "-2" and h
    if h then
      heights[#heights + 1] = tonumber(h)
    end
    out[#out + 1] = { l, h }
  end
  if #heights == 0 then
    return
  end
  local open = math.max(table.unpack(heights)) > 20
  local old = {}
  if open then
    r.SetExtState(EXT, "midi_draw", table.concat(heights, " "), false)
  else
    for h in r.GetExtState(EXT, "midi_draw"):gmatch("%d+") do
      old[#old + 1] = h
    end
  end
  local n = 0
  for i, x in ipairs(out) do
    local l = x[1]
    if x[2] then
      n = n + 1
      l = l:gsub("^(VELLANE %S+ )%d+", "%1" .. (open and "0" or old[n] or "100"))
    end
    out[i] = l
  end
  view(function()
    r.SetItemStateChunk(it, table.concat(out, "\n") .. "\n", false)
  end)
end

-- Collapse Mode: only the rows that have notes or names, and back to all
function L.midi_collapse()
  local ed = r.MIDIEditor_GetActive()
  if ed then
    r.MIDIEditor_OnCommand(ed, r.GetToggleCommandStateEx(32060, 40452) == 1 and 40454 or 40452)
  end
end

function L.nothing() end

-- settings and mouse
-- -------------------------------------------------------------------------------------------------------
-- REAPER preferences {name, value, factory value, what}. They need the SWS extension; without it
-- only the mouse part runs.
local SETTINGS = {
  {
    "loopnewitems",
    32,
    14,
    "new, recorded, imported and glued regions do not repeat by themselves (key L does that)",
  },
  { "promptendrec", 0, 1, "no question about new files after recording" },
  { "scrubmode", 0, 1, "no scrub sound when a key moves the playhead" },
  { "undomask", 0, 3, "selecting something is no undo step" },
  { "stopprojlen", 0, 1, "playing goes on behind the last region" },
  { "itemclickmovecurs", 11, 3, "the playhead stays when something is pasted" },
}
-- mouse {context, modifier (1 shift, 2 ctrl, 4 alt), behaviour, what}. The names were read off REAPER 7.86's own list.
local MOUSE = {
  { "MM_CTX_ITEM", 4, "17 m", "Option-drag a region: copy it" },
  {
    "MM_CTX_ITEM",
    5,
    "41 m",
    "Option-Shift-drag a region: copy that shares its MIDI notes (alias)",
  },
  { "MM_CTX_ITEM", 6, "3 m", "Command-Option-drag a region: slip its content (was Alt-drag)" },
  { "MM_CTX_ITEM", 2, "62 m", "Command-drag over a region: marquee (razor area)" },
  { "MM_CTX_ITEM", 3, "64 m", "Command-Shift-drag over a region: add to the marquee" },
  {
    "MM_CTX_ITEM_CLK",
    6,
    "19 m",
    "Command-Option-click a region: marquee over the whole region (REAPER adds a stretch marker)",
  },
  { "MM_CTX_ITEM_CLK", 0, "3 m", "click a region: select it, the playhead stays" },
  { "MM_CTX_ITEM_CLK", 1, "4 m", "Shift-click a region: add or remove it" },
  { "MM_CTX_TRACK", 0, "9 m", "drag on empty space: rubber band around regions" },
  { "MM_CTX_TRACK", 1, "13 m", "Shift-drag on empty space: add to the selection" },
  { "MM_CTX_TRACK", 2, "25 m", "Command-drag on empty space: marquee (razor area)" },
  { "MM_CTX_TRACK", 3, "27 m", "Command-Shift-drag on empty space: add to the marquee" },
  { "MM_CTX_TRACK", 4, "22 m", "Option-drag on empty space: zoom to that part" },
  { "MM_CTX_TRACK_CLK", 4, "7 m", "Option-click on empty space: back to the zoom before" },
  { "MM_CTX_TRACK_CLK", 0, "3 m", "click on empty space: deselect all, the playhead stays" },
  { "MM_CTX_AREASEL", 4, "3 m", "Option-drag a marquee: copy its content" },
  {
    "MM_CTX_AREASEL",
    2,
    "0",
    "Command-drag inside a marquee: nothing (REAPER copies its content over what lies there)",
  },
  { "MM_CTX_AREASEL", 3, "0", "Command-Shift-drag inside a marquee: nothing" },
  { "MM_CTX_AREASEL_CLK", 0, "4 m", "click a marquee: split the regions at its borders" },
  {
    "MM_CTX_AREASEL_CLK",
    1,
    "_RSREAPERTINO_MARQUEE_NEAR",
    "Shift-click a marquee: its nearer edge goes there",
  },
  {
    "MM_CTX_AREASEL_CLK",
    5,
    "_RSREAPERTINO_MARQUEE_FAR",
    "Option-Shift-click a marquee: its farther edge goes there",
  },
  {
    "MM_CTX_ITEM_DBLCLK",
    1,
    "40421 c",
    "Shift-double-click a region: select all regions of the track",
  },
  { "MM_CTX_TRACK_DBLCLK", 1, "1007 c", "Shift-double-click on empty space: play from there" },
  {
    "MM_CTX_RULER_CLK",
    0,
    "_RSREAPERTINO_RULER_CLICK",
    "click in the ruler: playhead; on the cycle strip: cycle on or off",
  },
  { "MM_CTX_RULER", 4, "14 m", "Option-drag in the ruler: zoom" },
  {
    "MM_CTX_REGION_MARKER_CLK",
    4,
    "_RSREAPERTINO_MARKER_CLICK",
    "Option-click a marker: playhead to the marker (REAPER deletes it)",
  },
  { "MM_CTX_ENVPT", 4, "8 m", "Option-drag an automation point: copy it (REAPER deletes it)" },
  {
    "MM_CTX_ENVLANE",
    4,
    "0",
    "Option-drag in an automation lane: zoom, as beside it (REAPER draws an automation item over the points)",
  },
  {
    "MM_CTX_ENVLANE_DBLCLK",
    0,
    "1 m",
    "double-click the empty part of an automation lane: new point there",
  },
  {
    "MM_CTX_ENVSEG_DBLCLK",
    0,
    "_RSREAPERTINO_POINT_HERE",
    "double-click an automation line: new point",
  },
  { "MM_CTX_TRACK_CLK", 1, "1 m", "Shift-click on empty space: move the playhead there" },
  {
    "MM_CTX_MIDI_PIANOROLL",
    0,
    "7 m",
    "piano roll, drag on empty space: rubber band around notes",
  },
  {
    "MM_CTX_MIDI_PIANOROLL",
    1,
    "9 m",
    "piano roll, Shift-drag on empty space: add to the selection",
  },
  { "MM_CTX_MIDI_PIANOROLL", 2, "1 m", "piano roll, Command-drag on empty space: draw a note" },
  { "MM_CTX_MIDI_PIANOROLL_CLK", 0, "3 m", "piano roll, click on empty space: deselect all" },
  { "MM_CTX_MIDI_PIANOROLL_CLK", 2, "4 m", "piano roll, Command-click on empty space: new note" },
  { "MM_CTX_MIDI_NOTE", 4, "7 m", "piano roll, Option-drag a note: copy it" },
  {
    "MM_CTX_MIDI_PIANOROLL",
    3,
    "22 m",
    "piano roll, Command-Shift-drag on empty space: draw several notes",
  },
  {
    "MM_CTX_MIDI_PIANOROLL",
    4,
    "7 m",
    "piano roll, Option-drag on empty space: rubber band (REAPER erases notes)",
  },
  { "MM_CTX_MIDI_NOTE", 2, "9 m", "piano roll, Command-drag a note: velocity" },
  { "MM_CTX_MIDI_NOTE", 1, "5 m", "piano roll, Shift-drag a note: up and down or sideways only" },
  { "MM_CTX_MIDI_NOTE", 3, "2 m", "piano roll, Command-Shift-drag a note: ignore the grid" },
  {
    "MM_CTX_MIDI_NOTE_CLK",
    4,
    "1 m",
    "piano roll, Option-click a note: select it, the playhead stays",
  },
  { "MM_CTX_MIDI_NOTE_CLK", 0, "1 m", "piano roll, click a note: select it, the playhead stays" },
  { "MM_CTX_MIDI_NOTE_CLK", 1, "4 m", "piano roll, Shift-click a note: add or remove it" },
  {
    "MM_CTX_MIDI_NOTE_DBLCLK",
    0,
    "0",
    "piano roll, double-click a note: nothing (REAPER erases it)",
  },
  {
    "MM_CTX_MIDI_CCLANE",
    4,
    "9 m",
    "automation lane, Option-drag: rubber band (REAPER erases events)",
  },
  {
    "MM_CTX_MIDI_CCEVT",
    4,
    "6 m",
    "automation lane, Option-drag an event: copy it (REAPER erases it)",
  },
}
-- part: "prefs" or "mouse". Old values go to REAPER's own settings store once, undo puts back what is still ours.
function L.setup(part, apply)
  local key = "old_" .. part
  local old = r.GetExtState(EXT, key)
  local list = {}
  if part == "prefs" then
    if not r.APIExists("SNM_SetIntConfigVar") then
      tell("Logic settings: the SWS extension is needed")
      return
    end
    for _, s in ipairs(SETTINGS) do
      list[#list + 1] = {
        id = s[1],
        want = tostring(s[2]),
        factory = tostring(s[3]),
        get = function()
          return tostring(r.SNM_GetIntConfigVar(s[1], -7777))
        end,
        set = function(v)
          r.SNM_SetIntConfigVar(s[1], math.floor(tonumber(v))) -- now
          r.BR_Win32_WritePrivateProfileString("reaper", s[1], v, r.get_ini_file())
        end,
      }
    end
  else
    for _, m in ipairs(MOUSE) do
      list[#list + 1] = {
        id = m[1] .. ":" .. m[2],
        want = m[3],
        factory = "-1",
        get = function()
          return r.GetMouseModifier(m[1], m[2])
        end,
        set = function(v)
          r.SetMouseModifier(m[1], m[2], "-1")
          if r.GetMouseModifier(m[1], m[2]) ~= v then
            r.SetMouseModifier(m[1], m[2], v)
          end
        end,
      }
    end
  end
  if apply then
    -- read all first: a modifier without a setting of its own answers with the one of the plain
    -- mouse
    for _, x in ipairs(list) do
      if not (";" .. old):find(";" .. x.id .. "=", 1, true) then
        local v = x.get()
        old = old .. x.id .. "=" .. v .. ";"
      end
    end
    for _, x in ipairs(list) do
      x.set(x.want)
    end
    r.SetExtState(EXT, key, old, true)
    tell("Logic " .. part .. ": on")
  else
    for _, x in ipairs(list) do
      local a = (";" .. old):find(";" .. x.id .. "=", 1, true)
      -- not ours any more: leave it
      if x.get() == x.want then
        x.set(a and old:sub(a + #x.id + 1):match("^([^;]*);") or x.factory)
      end
    end
    r.DeleteExtState(EXT, key, true)
    tell("Logic " .. part .. ": off, your old settings are back")
  end
end
return L
