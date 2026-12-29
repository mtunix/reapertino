-- The engine of the Smart Controls: which controls a track shows, what they turn, and where that is
-- kept. It has no window: that is reapertino_panel_smart.lua. tests/test_smart.py tests it alone.
--
-- Every plug-in of a track has one layout: groups of controls. The first of these that exists counts:
--   own        made on this track. Kept with the track as P_EXT:reapertino_smart, so undo, saving
--              and Duplicate Track take it along
--   standard   the user's standard for this plug-in in all projects:
--              Data/ReaPertinoSmartControls/<plug-in>.txt
--   prepared   reapertino_smart_sets.lua
--   automatic  the parameters with the most telling names
--
-- A control turns one or more parameters. A parameter is found by the ident that the plug-in gives
-- it, then by its name, never by its number alone: numbers change with new versions. A plug-in is
-- found by its GUID, also when it moves to another track. Only a copy of a track, which has new
-- GUIDs for all, is compared with the original once, by the order of the plug-ins.
--
-- The tables that all parts of the engine use:
--
--   plug-in   from E.chain: {fx = REAPER's number (large ones are inside a container), guid, key =
--             short name for all formats, nth = which one with this key, name, short = name without
--             format and maker, kind = "VST3", instrument = true or false, count = number of
--             parameters, container = true or false,
--             state = "ok", "bypassed", "offline" or "missing"}
--   target    a parameter that a control turns. As it is kept: {ident, name, nth = which one of this
--             name, lo and hi = its values at both ends of the control, def = normal value,
--             guid and key = its plug-in when that is another one on the track}. In a layout that is
--             shown also: f = the plug-in, p = number of the parameter (nil: not found),
--             at = its number in the control
--   control   as it is kept: {label, kind = "knob", "switch" or "menu", curve = 1 to 4, a larger one
--             gives more room to the low values, live = the plug-in names the control: its label is
--             the name of the parameter without these words in front, maps = list of targets}. In a
--             layout that is shown also: id, main = the first target that was found, two = its value
--             goes to both sides of a middle, longest = the longest text of a menu,
--             at = {number of the group, number in the group}, block
--   group     a list of controls with a title. Kept in this form as well
--   block     a plug-in in a layout: all fields of the plug-in, f = the plug-in itself, source =
--             "own", "standard", "prepared" or "automatic", def = the groups as they are kept,
--             groups = the groups as they are shown
--
-- Places of a control and values of a parameter go from 0 to 1.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")

local E = { plugins = dofile(HERE .. "reapertino_plugins.lua") }

-- The parts, each in a file of its own. Each one adds its functions to E; it may use those of the
-- parts above it at once, those below it when it is called
local PARTS = {
  "plugins", -- the plug-ins of a track, finding a parameter again
  "values", -- where a parameter stands, also when the plug-in tells REAPER an old value
  "texts", -- texts, steps and kind of a parameter, a typed text as a value
  "format", -- layouts as a text
  "records", -- the own layouts of a track
  "prepared", -- the layouts for a plug-in in all projects, and which controls are not heard now
  "automatic", -- a layout for all other plug-ins
  "equalizer", -- the bands of ReaEQ and their curve
  "turn", -- turning, undo steps, Compare
  "edit", -- changing the layout of a plug-in on one track
}
for _, part in ipairs(PARTS) do
  dofile(HERE .. "reapertino_smart_engine_" .. part .. ".lua")(E)
end

-- ---------------- The layout of a track ----------------

-- the label of a control that the plug-in names itself: "M1: Brightness" with live = "M1:" ->
-- "Brightness". nil: there is nothing behind it now
local function live_label(control, name)
  local label = name
  if name:sub(1, #control.live) == control.live then
    label = name:sub(#control.live + 1)
  end
  label = label:gsub("^[%s:]+", ""):gsub("%s+$", ""):gsub("^%S+/%S+ (%S)", "%1")
  -- without a letter, but in another script it may have one
  if label:find("%w") or label:find("[\x80-\xFF]") then
    return label
  end
  return nil
end

-- which layout counts for a plug-in: its source and its groups
local function layout_of(track, plugin, records)
  local own = E.record_of(records, plugin.guid)
    or E.record_elsewhere(track, plugin.guid, function()
      return true
    end)
  if own and #own.groups > 0 then
    return "own", own.groups
  end
  local standard = E.standard(plugin.key)
  if standard then
    return "standard", standard
  end
  if plugin.key == "reaeq" and E.is_online(plugin) then
    return "prepared", E.equalizer_groups(track, plugin)
  elseif E.prepared[plugin.key] then
    return "prepared", E.prepared[plugin.key]
  elseif E.is_online(plugin) then
    return "automatic", E.automatic(track, plugin)
  end
  return "automatic", {}
end

-- a kept target with its plug-in and the number of its parameter
local function resolve_target(track, kept, block, plugin_of)
  local plugin = block.f
  if kept.guid then
    plugin = plugin_of[kept.guid]
  end
  local target = {}
  for field, value in pairs(kept) do
    target[field] = value
  end
  target.f = plugin
  target.p = nil
  if plugin and E.is_online(plugin) then
    target.p = E.find(track, plugin, kept)
  end
  return target
end

local function longest_step(track, target)
  local longest = ""
  for _, step in ipairs(E.steps(track, target.f.fx, target.p) or {}) do
    if #step.text > #longest then
      longest = step.text
    end
  end
  return longest
end

-- label and kind of a control whose parameter was found. false: it is not shown
local function complete_control(track, control, kept)
  local main = control.main
  local name = E.scan(track, main.f).name[main.p]
  if kept.live then
    control.label = live_label(kept, name)
    if not control.label then
      return false
    end
  end
  if control.label == "" then
    control.label = name
  end
  local kind, is_two_sided = E.kind(track, main.f, main.p)
  control.kind = kept.kind or kind
  control.two = control.kind == "knob"
    and is_two_sided
    and #kept.maps == 1
    and main.lo == 0
    and main.hi == 1
  if control.kind == "menu" then
    control.longest = longest_step(track, main)
  end
  return true
end

-- the same for one whose parameter was not found
local function complete_empty_control(control, kept, block)
  control.kind = kept.kind or "knob"
  if control.label == "" then
    control.label = kept.live and kept.live:gsub(":$", "") or "Unmapped"
  end
  if E.is_online(block) then
    -- this version of the plug-in has no such parameter
    return block.source ~= "prepared"
  end
  return not kept.live
end

-- a kept control -> the one that is shown, or nil
local function resolve_control(track, kept, block, group_number, number, plugin_of)
  local control = {
    id = block.guid .. "/" .. group_number .. "/" .. number,
    label = kept.label,
    curve = kept.curve or 1,
    maps = {},
    at = { group_number, number },
    block = block,
    live = kept.live,
  }
  for k, kept_target in ipairs(kept.maps) do
    local target = resolve_target(track, kept_target, block, plugin_of)
    target.at = k
    control.maps[k] = target
    if target.p and not control.main then
      control.main = target
    end
  end
  local is_shown
  if control.main then
    is_shown = complete_control(track, control, kept)
  else
    is_shown = complete_empty_control(control, kept, block)
  end
  return is_shown and control or nil
end

local function make_block(track, plugin, records, plugin_of)
  local block = {}
  for field, value in pairs(plugin) do
    block[field] = value
  end
  block.f = plugin
  block.source, block.def = layout_of(track, plugin, records)
  block.groups = {}
  for group_number, kept_group in ipairs(block.def) do
    local group = { title = kept_group.title, at = group_number }
    for number, kept in ipairs(kept_group) do
      group[#group + 1] = resolve_control(track, kept, block, group_number, number, plugin_of)
    end
    if #group > 0 then
      block.groups[#block.groups + 1] = group
    end
  end
  return block
end

-- {track, chain = all plug-ins, blocks = one per plug-in}
function E.layout(track)
  local layout = { track = track, blocks = {} }
  if not E.alive(track) then
    return layout
  end
  local chain = E.chain(track)
  local records = E.records(track, chain)
  layout.chain = chain
  local plugin_of = {}
  for _, plugin in ipairs(chain) do
    plugin_of[plugin.guid] = plugin
  end
  for i, plugin in ipairs(chain) do
    layout.blocks[i] = make_block(track, plugin, records, plugin_of)
  end
  return layout
end

-- ---------------- Has the layout changed? ----------------

local MAX_BANDS = 32
local MAX_NAMES_CHECKED = 64

-- which bands of a ReaEQ there are, and which are on
local function add_bands(marks, track, plugin)
  for band = 0, MAX_BANDS - 1 do
    local band_type = E.config(track, plugin.fx, "BANDTYPE" .. band)
    if band_type == "" then
      break
    end
    marks[#marks + 1] = band_type .. "/" .. E.config(track, plugin.fx, "BANDENABLED" .. band)
  end
end

-- adds the parameter when its name is another one than when it was read
local function add_new_name(marks, track, block, param)
  local _, name = r.TrackFX_GetParamName(track, block.fx, param, "")
  if name ~= E.scan(track, block.f).name[param] then
    marks[#marks + 1] = param .. "=" .. name
    block.stale = true
  end
end

-- samplers name their knobs when a sound is loaded
local function add_new_names(marks, track, block)
  if block.source == "automatic" or block.key == "reaeq" then
    local names = E.scan(track, block.f).name
    local checked = 0
    for param = 0, block.count - 1 do
      if checked >= MAX_NAMES_CHECKED then
        break
      end
      if not (names[param] or ""):lower():find("midi cc", 1, true) then
        checked = checked + 1
        add_new_name(marks, track, block, param)
      end
    end
    return
  end
  for _, group in ipairs(block.def) do
    for _, control in ipairs(group) do
      if control.live and control.maps[1] then
        local param = E.find(track, block.f, control.maps[1])
        if param then
          add_new_name(marks, track, block, param)
        end
      end
    end
  end
end

-- A text that changes when the layout has to be made again. layout: the present one, or nil. Asked a
-- few times per second, so it only looks at what can change
function E.sign(track, layout)
  if not E.alive(track) then
    return ""
  end
  local marks = { E.own_text(track), E.version() }
  for _, plugin in ipairs(E.chain(track)) do
    marks[#marks + 1] =
      table.concat({ plugin.fx, plugin.guid, plugin.count, plugin.state, plugin.name }, " ")
    if plugin.key == "sfizz" and plugin.count > 3 then
      marks[#marks + 1] = E.sfz_path(track, plugin)
    elseif plugin.key == "reaeq" and plugin.count > 3 then
      add_bands(marks, track, plugin)
    end
  end
  if layout and layout.track == track then
    for _, block in ipairs(layout.blocks) do
      if E.there(track, block) then
        add_new_names(marks, track, block)
        if block.stale then
          E.forget(block.f)
        end
      end
    end
  end
  return table.concat(marks, "\n")
end

-- ---------------- Learn: the parameter that is moved next in a plug-in window ----------------

local INPUT_FX = 0x1000000 -- added to the number of a plug-in in the input chain

-- the parameter that was touched last: track, number of the plug-in, number of the parameter; or nil
function E.touched()
  local ok, track_index, item, _, fx, param = r.GetTouchedOrFocusedFX(0)
  if not ok or item >= 0 or not fx or fx < 0 or param < 0 then
    return nil
  end
  if fx & INPUT_FX ~= 0 then
    return nil
  end
  local track
  if track_index < 0 then
    track = r.GetMasterTrack(0)
  else
    track = r.GetTrack(0, track_index)
  end
  return track, fx, param
end

-- what E.heard compares with: {track, fx, param, value} of the parameter that was touched last
function E.listen()
  local track, fx, param = E.touched()
  return { track, fx, param, track and r.TrackFX_GetParamNormalized(track, fx, param) }
end

-- track, fx and param when something was moved since then, else nil
function E.heard(since)
  local track, fx, param = E.touched()
  if not track then
    return nil
  end
  if track == since[1] and fx == since[2] and param == since[3] then
    local value = r.TrackFX_GetParamNormalized(track, fx, param)
    if math.abs(value - (since[4] or 0)) < 1e-6 then
      return nil
    end
  end
  return track, fx, param
end

-- ---------------- Automation lines ----------------

-- the envelope of a control, or nil
function E.line(track, control)
  local main = control.main
  if not main or not E.there(track, main.f) then
    return nil
  end
  return r.GetFXEnvelope(track, main.f.fx, main.p, false) or nil
end

function E.line_shown(envelope)
  local _, visible = r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", "", false)
  return visible == "1"
end

-- shows or hides the line; made when there is none. false: nothing has changed
function E.toggle_line(track, control)
  local main = control.main
  if not main or not E.there(track, main.f) then
    return false
  end
  local envelope = r.GetFXEnvelope(track, main.f.fx, main.p, false)
  local show
  if envelope then
    show = not E.line_shown(envelope)
  else
    envelope = r.GetFXEnvelope(track, main.f.fx, main.p, true)
    if not envelope then
      return false
    end
    show = true
  end
  if show then
    r.GetSetEnvelopeInfo_String(envelope, "ACTIVE", "1", true)
  end
  r.GetSetEnvelopeInfo_String(envelope, "VISIBLE", show and "1" or "0", true)
  r.TrackList_AdjustWindows(false)
  return true
end

return E
