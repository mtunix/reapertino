-- The window of the step sequencer: colours of the rows and steps, and the small picture of a row.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. The colours themselves
-- come with the look of the theme (names that begin with sq_, made by panels/build.py); here the
-- shades of a row are mixed from its one colour.
local panel = ...
local ui, edit = panel.ui, panel.edit
local state, colours = panel.state, panel.colours
local C = ui.c

local IS_DARK = ui.look.variant == "dark13"
local BLACK, WHITE = { 0, 0, 0 }, { 255, 255, 255 }
local GROUND = { 16, 16, 16 } -- below the steps that are off
colours.BLACK, colours.WHITE = BLACK, WHITE

-- how strong the dark line around a step is
colours.STEP_EDGE = IS_DARK and 0.75 or 0.6

-- from a to b, share: 0 to 1
function colours.mix(a, b, share)
  return {
    a[1] + (b[1] - a[1]) * share,
    a[2] + (b[2] - a[2]) * share,
    a[3] + (b[3] - a[3]) * share,
  }
end
local mix = colours.mix

-- a button that is chosen but not coloured
colours.CHOSEN_BUTTON = mix(C.sq_btn, WHITE, 0.16)

-- the colour of a button that is switched on, nil when it is off
function colours.when(is_on, colour)
  return is_on and colour or nil
end

-- ---------------- Rows ----------------

-- the names in the menu, in the order of the colours sq_r1 to sq_r8 of the look
colours.ROW_COLOURS = { "Magenta", "Orange", "Cyan", "Green", "Violet", "Blue", "Yellow", "Red" }
local AUTOMATION_COLOUR, NOTE_COLOUR = 6, 5

-- the colour of a row by the sound that reapertino_track_names.lua finds in its name
local COLOUR_OF_SOUND = {
  kick = 1,
  snare = 2,
  clap = 2,
  click = 2,
  hihat = 3,
  cymbal = 3,
  tom = 4,
  percussion = 7,
  shaker = 7,
  tambourine = 7,
  drums = 6,
}

-- the shades of each row colour
local SHADES = {}
for i = 1, #colours.ROW_COLOURS do
  local colour = C["sq_r" .. i]
  local off = mix(GROUND, colour, IS_DARK and 0.17 or 0.15)
  SHADES[i] = {
    -- steps that are on: the full colour, above the line of the value, the line, the frame when it
    -- sounds
    on = colour,
    on_above = mix(BLACK, colour, 0.76),
    on_line = mix(colour, WHITE, 0.72),
    frame = mix(colour, WHITE, 0.62),
    -- steps that are off: the ground, below the line of the value, the line, numbers
    off = off,
    off_below = mix(off, colour, 0.11),
    off_line = mix(off, colour, 0.24),
    off_number = mix(off, colour, 0.62),
  }
end

local symbol_of_name = {} -- so that names are looked up once: [name] = symbol or false

-- the picture of a row: a sound, "drums", "note" or "auto"
function colours.symbol(row)
  if row.icon then
    return row.icon
  end
  if row.kind ~= "note" then
    return "auto"
  end
  if row.melodic and not row.name then
    return "note"
  end
  local name = edit.row_name(state.pattern, row, state.note_name)
  if symbol_of_name[name] == nil then
    symbol_of_name[name] = panel.track_names.match(name) or false
  end
  local symbol = symbol_of_name[name]
  if symbol and COLOUR_OF_SOUND[symbol] then
    return symbol
  end
  return state.pattern.drums and "drums" or "note"
end

function colours.shades(row)
  if row.color then
    return SHADES[row.color] or SHADES[NOTE_COLOUR]
  end
  if row.kind ~= "note" then
    return SHADES[AUTOMATION_COLOUR]
  end
  return SHADES[COLOUR_OF_SOUND[colours.symbol(row)] or NOTE_COLOUR]
end
