-- The inspector: region settings, track settings, and two channel strips: the selected track, and
-- beside it where its sound goes (its stack or the stereo output, or the target of the send that was
-- clicked last). Key I shows and hides it. Drawn with reapertino_ui.lua.
--
-- It shows REAPER's own values and changes only those, so the mixer, the track list and the
-- inspector always agree. Two things are kept as a text of the project, because REAPER has no place
-- for them: the quantize setting of a region (reapertino_region_quantize.lua) and the name of a
-- channel strip setting.
--
-- This file decides what is shown and what is above what. The parts are in files of their own:
--   reapertino_inspector_region.lua     the lines for regions: Mute, Loop, Quantize ...
--   reapertino_inspector_track.lua      the lines for the track: Icon, Input, Delay ...
--   reapertino_inspector_settings.lua   how such lines look and answer: check box, number, colour ...
--   reapertino_inspector_strip.lua      the channel strips: fader, meter, buttons, places of all parts
--   reapertino_inspector_slots.lua      plug-ins of a strip, channel strip settings
--   reapertino_inspector_eq.lua         the small picture of the equalizer
--   reapertino_inspector_routing.lua    output, sends, groups
--   reapertino_inspector_common.lua     what all of them use
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, max, min = math.floor, math.max, math.min

-- ---------------- Files ----------------
local U = dofile(HERE .. "reapertino_ui.lua")
U.em = true -- sizes of letters as in the theme

-- What the files of the inspector share. Each of them returns a function that gets this table and
-- returns its part.
local inspector = {
  U = U,
  plugins = dofile(HERE .. "reapertino_plugins.lua"),
  quantize = dofile(HERE .. "reapertino_region_quantize.lua"),
  core = dofile(HERE .. "reapertino_core.lua"),
  icons = dofile(HERE .. "reapertino_track_icons.lua"),
}
-- the order counts: a file may use the parts above it
inspector.common = dofile(HERE .. "reapertino_inspector_common.lua")(inspector)
inspector.settings = dofile(HERE .. "reapertino_inspector_settings.lua")(inspector)
inspector.region = dofile(HERE .. "reapertino_inspector_region.lua")(inspector)
inspector.track = dofile(HERE .. "reapertino_inspector_track.lua")(inspector)
inspector.eq = dofile(HERE .. "reapertino_inspector_eq.lua")(inspector)
inspector.slots = dofile(HERE .. "reapertino_inspector_slots.lua")(inspector)
inspector.routing = dofile(HERE .. "reapertino_inspector_routing.lua")(inspector)
inspector.strips = dofile(HERE .. "reapertino_inspector_strip.lua")(inspector)

local common, settings, strips = inspector.common, inspector.settings, inspector.strips
local slots, routing, quantize = inspector.slots, inspector.routing, inspector.quantize
local COLOR, mouse, px = U.c, U.mouse, U.px

-- ---------------- Sizes ----------------
-- pixels at 100%
local PANEL_WIDTH, PANEL_HEIGHT = 230, 900 -- when it is opened for the first time
local TWO_STRIPS_WIDTH = 150 -- a narrower panel shows one strip
local STRIPS_MIN_HEIGHT = 60 -- with less room under the settings no strip is drawn
local WHEEL_NOTCH = 120 -- what gfx reports for one step of the wheel

-- ---------------- What is shown ----------------
local track -- the track of the left strip, nil: none is selected

local function find_track()
  local found = r.GetLastTouchedTrack()
  if not (common.track_exists(found) and r.IsTrackSelected(found)) then
    found = r.GetSelectedTrack2(0, 0, true)
  end
  if found ~= track then
    track, routing.shown_bus = found, nil
  end
end

-- the track of the right strip: the bus of a send, or the output. nil: the sound leaves REAPER
local function find_target()
  local bus = routing.shown_bus
  if bus and common.track_exists(bus) then
    return bus
  end
  if not track then
    return r.GetMasterTrack(0)
  end
  return (common.output_of(track))
end

local function selected_regions()
  local items = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    items[#items + 1] = r.GetSelectedMediaItem(0, i)
  end
  return items
end

-- ---------------- Scrolling ----------------
-- The settings scroll when they are higher than the window. The strips have a scroll position of
-- their own, for what lies under the settings.
local settings_scroll, settings_height = 0, 0
local strips_scroll = 0

local function limited(value, highest)
  return max(0, min(highest, value))
end

local function scroll_settings(strips_top)
  local hidden = max(0, settings_height - U.h)
  local new = settings_scroll
  if mouse.wheel ~= 0 and hidden > 0 and mouse.y < strips_top then
    new = new - mouse.wheel // WHEEL_NOTCH * px(settings.ROW)
    U.dirty = true
  end
  new = limited(new, hidden)
  if new ~= settings_scroll then
    settings_scroll = new
    U.dirty = true
  end
end

-- the slim bar that shows that there is more, only while the mouse is on the strips
local function scroll_strips(top, strips_height, hidden)
  if hidden == 0 or not mouse.on or mouse.y < top then
    return
  end
  local visible = U.h - top
  local way = visible - px(8)
  local bar = max(px(24), way * visible // strips_height)
  local y = top + px(4) + floor((way - bar) * (1 - strips_scroll / hidden))
  U.box(U.w - px(5), y, px(3), bar, px(1), COLOR.hover, 0.22)
  if mouse.wheel ~= 0 and U.inside(0, top, U.w, visible) then
    local steps = mouse.wheel // WHEEL_NOTCH
    strips_scroll = limited(strips_scroll + steps * px(strips.SLOT_STEP), hidden)
    mouse.wheel = 0
    U.dirty = true
  end
end

-- ---------------- Drawing ----------------
local function draw_strips(top)
  if top >= U.h - px(STRIPS_MIN_HEIGHT) then
    return
  end
  U.rect(0, top, U.w, U.h - top, COLOR.panel)
  local target = find_target()
  local two_strips = target ~= nil and U.w >= px(TWO_STRIPS_WIDTH)
  local width = two_strips and U.w // 2 or U.w

  local shown = { track or target }
  if track and two_strips then
    shown[2] = target
  end
  local places = strips.measure(shown)
  local strips_height = px(places.height)
  local hidden = max(0, strips_height - (U.h - top))
  strips_scroll = limited(strips_scroll, hidden)
  local base = U.h + strips_scroll

  if track then
    strips.draw("L", track, 0, width, top, places, base)
  elseif not two_strips then
    strips.draw("R", target, 0, width, top, places, base)
  end
  -- without a selected track the output keeps its place at the right
  if two_strips then
    U.rect(width, top, 1, U.h - top, COLOR.split)
    strips.draw("R", target, width + 1, U.w - width - 1, top, places, base)
  end
  scroll_strips(top, strips_height, hidden)
end

local function draw_settings(items, height)
  U.clip(0, 0, U.w, min(U.h, height))
  U.rect(0, 0, U.w, height, COLOR.panel)
  settings.begin(-settings_scroll)
  inspector.region.draw(items)
  inspector.track.draw(track)
  local bottom = settings.bottom()
  U.rect(0, bottom - 1, U.w, 1, COLOR.edge)
  U.clip()
  if bottom + settings_scroll ~= settings_height then
    settings_height = bottom + settings_scroll
    U.dirty = true
  end
end

-- The colours to choose from are for what was selected when they opened: close them for another
-- selection.
local last_selection
local function close_old_popup(items)
  local selection = tostring(track) .. tostring(items[1]) .. #items
  if selection ~= last_selection then
    last_selection, U.pop = selection, nil
  end
end

-- One drawing, which also answers the mouse. What is asked first gets the click, what is drawn last
-- is on top: the strips come first, the settings lie over them.
local function draw()
  quantize.hold(true)
  find_track()
  local items = selected_regions()
  close_old_popup(items)
  slots.begin()
  -- The strips have to know the height of the settings before those are drawn: the height of the
  -- last drawing counts, and a change draws once more.
  local strips_top = max(0, settings_height - settings_scroll)
  U.note_hit(U.h - px(4)) -- a message lies over the strips and takes the click
  draw_strips(strips_top)
  draw_settings(items, strips_top)
  quantize.hold(false)
  scroll_settings(strips_top)
  slots.update_carried()
  U.note_draw()
  common.finish_lost_drag()
end

-- ---------------- When to draw again ----------------
-- Everything that is shown, as one text: when it changes, the panel is drawn again.

local MOST_REGIONS = 8 -- looked at; for the others REAPER's count of changes has to do
local ITEM_KEYS = {
  "D_POSITION",
  "D_LENGTH",
  "B_MUTE",
  "B_LOOPSRC",
  "C_LOCK",
  "D_FADEINLEN",
  "D_FADEOUTLEN",
  "D_FADEINDIR",
  "D_FADEOUTDIR",
  "I_CUSTOMCOLOR",
}
local TRACK_KEYS = {
  "B_MUTE",
  "I_SOLO",
  "I_RECARM",
  "I_RECMON",
  "I_RECINPUT",
  "I_AUTOMODE",
  "I_CUSTOMCOLOR",
  "B_MAINSEND",
  "D_PLAY_OFFSET",
}

local function add_region(add, item)
  add(item)
  for _, key in ipairs(ITEM_KEYS) do
    add(r.GetMediaItemInfo_Value(item, key))
  end
  local take = r.GetActiveTake(item)
  if take then
    add(r.GetTakeName(take))
    add(r.GetMediaItemTakeInfo_Value(take, "D_VOL"))
    add(r.GetMediaItemTakeInfo_Value(take, "D_PITCH"))
  end
end

local function add_plugins(add, strip_track)
  for i = 0, r.TrackFX_GetCount(strip_track) - 1 do
    add(inspector.plugins.slot_name(strip_track, i))
    add(r.TrackFX_GetEnabled(strip_track, i))
    add(r.TrackFX_GetOffline(strip_track, i))
  end
  local eq = inspector.eq.find(strip_track)
  if eq then
    for i = 0, r.TrackFX_GetNumParams(strip_track, eq) - 1 do
      add(string.format("%.4f", (r.TrackFX_GetParam(strip_track, eq, i))))
    end
  end
end

local function add_strip(add, strip_track)
  add(strip_track)
  add(common.track_name(strip_track))
  local _, volume, pan = r.GetTrackUIVolPan(strip_track)
  add(volume)
  add(pan)
  for _, key in ipairs(TRACK_KEYS) do
    add(common.track_value(strip_track, key))
  end
  add(string.format("%.1f", strips.peak_of(strip_track)))
  add_plugins(add, strip_track)
  if strip_track == r.GetMasterTrack(0) then
    add(common.track_value(strip_track, "D_VOL"))
    add(common.track_value(strip_track, "D_PAN"))
    return
  end
  add(routing.group_bits(strip_track))
  for _, send in ipairs(common.sends(strip_track)) do
    add(send.volume)
    add(send.muted)
    add(send.target)
  end
end

local function signature()
  find_track()
  local parts = {}
  local function add(value)
    parts[#parts + 1] = tostring(value)
  end
  local region_count = r.CountSelectedMediaItems(0)
  add(r.GetProjectStateChangeCount(0))
  add(region_count)
  add(r.CountTracks(0))
  add(r.AnyTrackSolo(0))
  add(routing.shown_bus)
  add(track)
  for i = 0, min(MOST_REGIONS, region_count) - 1 do
    add_region(add, r.GetSelectedMediaItem(0, i))
  end
  local target = find_target()
  if track then
    add_strip(add, track)
  end
  if target then
    add_strip(add, target)
  end
  return table.concat(parts, " ")
end

-- ---------------- Start ----------------
U.run({
  name = "inspector",
  title = "Inspector",
  command = "INSPECTOR",
  w = PANEL_WIDTH,
  h = PANEL_HEIGHT,
  dock = 1, -- the docker at the left
  draw = draw,
  signature = signature,
})
