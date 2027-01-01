-- The window "Convert to New Sampler Track", after the one of Logic. Control-E (Super+E) opens and
-- closes it. This is only the window; what it does is in reapertino_sampler.lua. Until OK is
-- pressed it changes nothing.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Sampler = dofile(HERE .. "reapertino_sampler.lua")

local COMMAND = "SAMPLER_TRACK"
-- the window that this command closes, see ui.run
local function has_message(name)
  return r.GetExtState("ReaPertinoLive", "panel_sampler_" .. name) ~= ""
end

local selection, why_nothing = Sampler.look()
if not selection and not has_message("end") and not has_message("key") then
  Sampler.core.tell(why_nothing)
  return
end

local ui = dofile(HERE .. "reapertino_ui.lua")
ui.em = true
local colors = ui.c

local WIDTH, HEIGHT = 430, 236
local ROW_Y = { zones = 44, name = 76, range = 108, count = 138, hint = 160 }

local options = Sampler.normal()
local name = selection and selection.name or ""
-- somebody has typed the name, so it no longer follows the selection
local is_name_typed = false
-- listens to the regions, only when the zones come from hits
local listener

local dialog

-- the zones for these options, nil while it listens
local function zones_now()
  if not selection then
    return nil
  elseif options.zones == "regions" then
    return Sampler.zones(selection, options)
  end
  listener = listener or Sampler.Hits.listen(selection.items)
  return listener.done and Sampler.zones(selection, options, listener.hits) or nil
end

dialog = dofile(HERE .. "reapertino_dialog.lua")(ui, {
  width = WIDTH,
  height = HEIGHT,
  field_x = 146,
  title = "Convert to New Sampler Track",
  command = COMMAND,
  ok = function()
    local chosen, zones = selection, zones_now()
    local instrument = name:match("%S") and name or chosen.name
    ui.away(function()
      return Sampler.go(chosen, zones, options, instrument)
    end)
  end,
  restore = function()
    options = Sampler.normal()
    is_name_typed = false
    name = selection and selection.name or ""
  end,
})

local function choose(option)
  return function(value)
    options[option] = value
    -- the range always has at least one note
    if option == "low" then
      options.high = math.max(options.high, value)
    elseif option == "high" then
      options.low = math.min(options.low, value)
    end
  end
end

-- the line about the zones, and true when it stands in the way
local function describe(zones)
  if not selection then
    return why_nothing, true
  elseif not zones then
    return ("Listening… %d %%"):format(math.floor(listener:progress() * 100))
  end
  local room = Sampler.room(options)
  if #zones > room then
    return ("%d zones, but only %d notes in the range"):format(#zones, room), true
  end
  local last = dialog.note_name(options.low + #zones - 1)
  local text = ("%d zones: %s to %s"):format(#zones, dialog.note_name(options.low), last)
  if #zones == 1 then
    text = "1 zone: " .. last
  end
  if options.zones == "transients" then
    local _, why = listener:not_heard()
    text = why and text .. ". " .. why or text
  end
  return text
end

local function draw()
  local zones = zones_now()
  dialog.begin()
  dialog.radios({ id = "zones", label = "Create Zones From:", y = ROW_Y.zones }, {
    { "regions", "Regions", "Each region becomes a zone" },
    { "transients", "Transient Markers", "Each hit in the regions becomes a zone" },
  }, options.zones, choose("zones"))
  dialog.text({ id = "name", label = "Instrument Name:", y = ROW_Y.name }, name, function(text)
    is_name_typed = is_name_typed or text ~= name
    name = text
  end)
  local notes = dialog.octaves()
  dialog.popup(
    { id = "low", label = "Trigger Note Range:", y = ROW_Y.range, width = 92, tip = "First note" },
    notes,
    options.low,
    choose("low")
  )
  dialog.popup(
    { id = "high", y = ROW_Y.range, x = 256, width = 92, tip = "Last note" },
    notes,
    options.high,
    choose("high")
  )
  local text, is_problem = describe(zones)
  dialog.note(text, ROW_Y.count, is_problem and colors.nt_warn or nil)
  dialog.note("The old regions will be muted", ROW_Y.hint, colors.nt_off)
  dialog.finish(zones ~= nil and not is_problem)
end

-- the ear works while nothing else happens
local function step()
  if listener and not listener.done and options.zones == "transients" then
    listener:step(0.02)
    ui.dirty = true
  end
end

local last_signature

-- the window follows the selection and changes of the regions
local function signature()
  local count = r.CountSelectedMediaItems(0)
  local now = table.concat({
    tostring(r.EnumProjects(-1)),
    r.GetProjectStateChangeCount(0),
    count,
    tostring(r.GetSelectedMediaItem(0, 0)),
    tostring(r.GetSelectedMediaItem(0, math.max(0, count - 1))),
  }, "|")
  if last_signature and now ~= last_signature then
    selection, why_nothing = Sampler.look()
    listener = nil
    if selection and not is_name_typed and name ~= selection.name then
      name = selection.name
      ui.edit = nil
    end
  end
  last_signature = now
  return now
end

ui.run({
  name = "sampler",
  title = "Convert to New Sampler Track",
  command = COMMAND,
  dialog = true,
  size = function()
    return WIDTH, HEIGHT
  end,
  draw = draw,
  signature = signature,
  key = dialog.key,
  step = step,
})
