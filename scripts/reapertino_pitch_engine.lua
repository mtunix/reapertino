-- The engine of Flex Pitch: which note goes where, and the curve that takes the sound there. It knows
-- nothing about REAPER. What was sung comes from reapertino_pitch_ear.lua, how a region gets it says
-- reapertino_pitch_region.lua, the window is reapertino_panel_pitch.lua.
-- docs/development/pitch.md has the rules and the words.
--
-- A note is taken apart into three layers: its centre (one number), the drift (how the centre wanders)
-- and what swings around it. Each of them is changed alone and the others stay as they were sung. So
-- nothing is ever replaced by a drawn line, and a note nobody changed gets a correction of exactly 0.
--
-- Times are seconds in the source, pitches are MIDI numbers with a fraction (69 = A4 = 440 Hz),
-- corrections are semitones. This file is the list of what the engine can do; the parts are
--   reapertino_pitch_scale.lua    scales and the names of notes
--   reapertino_pitch_notes.lua    the fields of a note and of the settings, and what the hand does
--   reapertino_pitch_layers.lua   takes a note apart into centre, drift and vibrato
--   reapertino_pitch_curve.lua    glides, and the curve of the correction
--   reapertino_pitch_melody.lua   the tuning of the singer and the key
--   reapertino_pitch_text.lua     the text a take remembers
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local E = {}

-- Each part is loaded once, and gets this function to load others
local loaded = {}
local function part(name)
  if not loaded[name] then
    loaded[name] = assert(loadfile(HERE .. "reapertino_pitch_" .. name .. ".lua"))(part)
  end
  return loaded[name]
end
local scales = part("scale")
local notes = part("notes")
local layers = part("layers")
local curves = part("curve")
local melody = part("melody")
local text = part("text")

-- ---------------- Scales ----------------
-- set: the settings, or anything else with scale and root
E.SCALES = scales.SCALES -- {name in the settings, name in the menu, steps}
E.NAMES = scales.NAMES -- [0 to 11] = "C" to "B"
E.name = scales.name -- (pitch, with_cents): "C3", "C3 +12"
E.in_scale = scales.in_scale -- (set, note)
E.nearest = scales.nearest -- (set, pitch): the nearest note of the scale
E.step = scales.step -- (set, pitch, direction): the next one above (1) or below (-1)

-- ---------------- Notes ----------------
-- What a note and the settings are made of: reapertino_pitch_notes.lua
E.RANGE = notes.RANGE -- lowest and highest value of what can be changed
E.defaults = notes.defaults -- (): new settings
E.copy = notes.copy -- (list)
E.touched = notes.touched -- (note): has the hand changed it?
E.steady = notes.steady -- (set, note): how much of its drift is taken out, percent
E.goal = notes.goal -- (set, note): where its centre is going
E.meant = notes.meant -- (set, note): the note that was sung
E.named = notes.named -- (set, note): the one whose name it has everywhere
E.target = notes.target -- (set, note): the perfect pitch for it
E.beside = notes.beside -- (set, note, now): how far off it is, in semitones

-- What the hand does. Each works on a list of notes that belongs to the caller, and says whether
-- something has changed. measure(a, b): the centre of a piece, E.measure of the ear
E.put = notes.put -- (note, pitch)
E.perfect = notes.perfect -- (set, note)
E.as_sung = notes.as_sung -- (note)
E.change = notes.change -- (note, name, value): one of t0, t1, vib, gain, form, steady
E.reset = notes.reset -- (note)
E.at = notes.at -- (list, time): the number of the note there, or nil
E.split = notes.split -- (list, i, time, measure)
E.join = notes.join -- (list, i, measure): with the next one
E.merge = notes.merge -- (known, found): a list with both; what is known stays

-- ---------------- The curve ----------------
E.body = layers.body -- (track, note): how it was sung, frame by frame
E.curve = curves.make -- (track, list, set): the correction, to be drawn and to be written
E.busy = curves.busy -- (set, note): is its sound changed?
E.idle = curves.idle -- (list, set): is none of them changed?
E.points = curves.points -- (values, first, last, beside): a line with few points

-- ---------------- The whole line ----------------
E.listen = melody.listen -- (list): the tuning of the singer in cents, and the key
E.off = melody.off -- (set, list, now): how far off the notes are on average, in cents

-- ---------------- The text in the take ----------------
E.text = text.write -- (set, list)
E.parse = text.read -- (text): {set, notes}, or nil and true when it is from a newer version

return E
