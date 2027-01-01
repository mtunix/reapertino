-- The window "Replace or Double Drum Track", after the one of Logic. Control-D (Super+D) opens and
-- closes it. This is only the window; what it does is in reapertino_drums.lua. It listens to the
-- regions of the selected track while it is open, the picture shows which hits count. Until OK is
-- pressed it changes nothing.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Drums = dofile(HERE .. "reapertino_drums.lua")

local COMMAND = "DRUM_REPLACE"
-- the window that this command closes, see ui.run
local function has_message(name)
  return r.GetExtState("ReaPertinoLive", "panel_drums_" .. name) ~= ""
end

local selection, why_nothing = Drums.look()
if not selection and not has_message("end") and not has_message("key") then
  Drums.core.tell(why_nothing)
  return
end

local ui = dofile(HERE .. "reapertino_ui.lua")
ui.em = true
local colors, px = ui.c, ui.px
local floor, max, min = math.floor, math.max, math.min
local Hits = Drums.Hits

local WIDTH, HEIGHT = 440, 330
local ROW_Y = {
  picture = 40,
  count = 112,
  instrument = 138,
  mode = 168,
  threshold = 198,
  note = 228,
  offset = 258,
}
local PICTURE_HEIGHT = 70
local PICTURE_SECONDS = 8 -- as much of the track is seen at most

local options = Drums.read()
local listener = selection and Hits.listen(selection.items)
-- the hits that count with these options, see Drums.pick; nil while it listens
local picked, count

local function choose(option)
  return function(value)
    options[option] = value
    picked = nil
  end
end

local dialog
dialog = dofile(HERE .. "reapertino_dialog.lua")(ui, {
  width = WIDTH,
  height = HEIGHT,
  field_x = 130,
  title = "Replace or Double Drum Track",
  command = COMMAND,
  ok = function()
    local chosen, hits = selection, listener.hits
    ui.away(function()
      Drums.write(options)
      Drums.go(chosen, hits, options)
      -- its sound comes from the Library
      Drums.core.open_library()
    end)
  end,
  restore = function()
    options = Drums.normal()
    picked = nil
  end,
})

-- ---------------- The picture ----------------

-- the part of the track that is seen: from the region at the playhead, else from the first one
local function part_to_show()
  local playhead = r.GetCursorPosition()
  local shown = 1
  for i, region in ipairs(listener.regions) do
    if region.start and region.start <= playhead and playhead < region.start + region.length then
      shown = i
    end
  end
  local region = listener.regions[shown]
  local from = region.start or 0
  local length = min(PICTURE_SECONDS, region.length or PICTURE_SECONDS)
  if shown > 1 or playhead > from then
    -- the playhead is in it
    from = max(from, min(playhead, from + region.length - length))
  end
  return from, from + length, shown
end

local function draw_picture()
  local x, y = dialog.x(dialog.MARGIN), dialog.y(ROW_Y.picture)
  local w, h = px(WIDTH - 2 * dialog.MARGIN), px(PICTURE_HEIGHT)
  ui.box(x, y, w, h, px(6), colors.nt_field)
  if not listener then
    ui.text(why_nothing or "", x, y, w, h, 12, colors.nt_warn, "c")
    return
  end
  local from, to, shown = part_to_show()
  local highs, lows, is_final = Hits.wave(listener.regions[shown], from, to, w - px(8))
  local middle, half = y + h // 2, h // 2 - px(4)
  for i = 1, #highs do
    local top = floor(min(1, highs[i]) * half + 0.5)
    local bottom = floor(max(-1, lows[i]) * half + 0.5)
    ui.rect(x + px(4) + i - 1, middle - top, 1, max(1, top - bottom), colors.nt_text, 0.55)
  end
  if picked then
    for _, hit in ipairs(picked[shown]) do
      if hit.time >= from and hit.time < to then
        local hit_x = x + px(4) + floor((hit.time - from) / (to - from) * (w - px(8)))
        ui.rect(hit_x, y + px(2), max(1, px(1)), h - px(4), colors.nt_accent)
      end
    end
  end
  if not is_final then
    ui.dirty = true
  end
end

local function count_text()
  if not listener then
    return ""
  elseif not picked then
    return ("Listening… %d %%"):format(floor(listener:progress() * 100))
  end
  local not_heard, why = listener:not_heard()
  if count == 0 then
    return why or "No hits found"
  end
  local text = count == 1 and "1 hit" or count .. " hits"
  if not_heard > 0 then
    text = text .. ", " .. not_heard .. (not_heard == 1 and " region" or " regions")
    text = text .. " cannot be heard"
  end
  return text
end

-- ---------------- The window ----------------

local function note_choices()
  local automatic = Drums.normal().note
  local name = dialog.note_name(Drums.note({ note = automatic, instrument = options.instrument }))
  local choices = { { automatic, "Auto (" .. name .. ")" } }
  for _, octave in ipairs(dialog.octaves()) do
    choices[#choices + 1] = octave
  end
  return choices
end

local function draw()
  if listener and listener.done and not picked then
    picked, count = Drums.pick(listener.hits, options)
  end
  dialog.begin()
  draw_picture()
  dialog.note(count_text(), ROW_Y.count, count == 0 and picked and colors.nt_warn or nil)
  dialog.popup(
    { id = "instrument", label = "Instrument:", y = ROW_Y.instrument },
    Drums.INSTRUMENTS,
    options.instrument,
    choose("instrument")
  )
  dialog.radios({ id = "mode", label = "Mode:", y = ROW_Y.mode }, {
    { "replace", "Replacement", "The audio regions are muted" },
    { "double", "Doubling", "The audio regions sound along with the notes" },
  }, options.mode, choose("mode"))
  dialog.slider(
    {
      id = "threshold",
      label = "Relative Threshold:",
      y = ROW_Y.threshold,
      tip = "Hits that are softer than the loudest one by more than this are left out",
    },
    Drums.THRESHOLD,
    options.threshold,
    function(value)
      return ("%d dB"):format(value)
    end,
    choose("threshold")
  )
  dialog.popup(
    { id = "note", label = "Trigger Note:", y = ROW_Y.note, tip = "The note that the hits play" },
    note_choices(),
    options.note,
    choose("note")
  )
  dialog.slider(
    {
      id = "offset",
      label = "Timing Offset:",
      y = ROW_Y.offset,
      tip = "Moves all notes, for a sound that comes in late or early",
    },
    Drums.OFFSET,
    options.offset,
    function(value)
      return ("%d ms"):format(value)
    end,
    choose("offset")
  )
  dialog.finish(selection ~= nil and picked ~= nil and count > 0)
end

-- the ear works while nothing else happens
local function step()
  if listener and not listener.done then
    listener:step(0.02)
    ui.dirty = true
  end
end

local last_signature

-- the window follows the selected track and changes of its regions
local function signature()
  local now = table.concat({
    tostring(r.EnumProjects(-1)),
    r.GetProjectStateChangeCount(0),
    tostring(r.GetSelectedTrack(0, 0)),
    r.GetCursorPosition(),
  }, "|")
  local without_playhead = now:match("^(.*)|")
  if without_playhead ~= last_signature then
    if last_signature then
      selection, why_nothing = Drums.look()
      listener = selection and Hits.listen(selection.items)
      picked = nil
    end
    last_signature = without_playhead
  end
  return now
end

ui.run({
  name = "drums",
  title = "Replace or Double Drum Track",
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
