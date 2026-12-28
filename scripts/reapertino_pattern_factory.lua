-- The patterns that come with the step sequencer. All drawn up by hand for this project, drums with
-- the notes of General MIDI. New ones are welcome: add an entry to a group below, that is all.
--
-- pattern: {name, drums, swing, mode, legato, len and rate as in reapertino_pattern.lua, then its
-- rows from top to bottom}. len: 16 steps when nothing is said, rate: 240 = a sixteenth.
-- row: {note, steps, and what differs}
--   steps    one letter is one step:
--              -        nothing
--              o x X    soft (55), normal (100), loud (122)
--              2 to 9   so many repeats
--              ~        the step before goes on (tied)
--   notes    the pitch of each step, counted from the note of the row
--   vel      the velocity of the normal steps
--   gate, chance, off, ramp    one value for all steps, or {[step] = value}
--   b        loop end
--   mute, melodic
local factory = {}

factory.groups = {
  {
    title = "Drums",
    patterns = {
      {
        name = "Four on the Floor",
        drums = true,
        { 36, "X---X---X---X---" },
        { 39, "----x-------x---" },
        { 42, "o-oxo-oxo-oxo-ox" },
        { 46, "--x---x---x---x-" },
        { 70, "xoxoxoxoxoxoxoxo", vel = 70 },
      },
      {
        name = "Boom Bap",
        drums = true,
        swing = 60,
        { 36, "X------x--X-----" },
        { 38, "----X--o-o--X---" },
        { 42, "x-x-x-x-x-x-x-xo" },
        { 46, "--------------x-", mute = true },
      },
      {
        name = "Classic Break",
        drums = true,
        len = 64,
        { 36, "X-x-------xx----X-x-------xx----X-x-------x-------xx------x-----" },
        { 38, "----X--o-o--X--o----X--o-o--X--o----X--o-o----X--o--X--o-o----X-" },
        { 51, "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x---x-x-" },
        { 49, "----------------------------------------------------------X-----" },
      },
      {
        name = "Trap Hats",
        drums = true,
        len = 32,
        { 36, "X-----x---x-----X--x------x-----" },
        { 38, "--------X---------------X-------" },
        { 39, "--------x---------------x-------" },
        {
          42,
          "x-x-x-3-x-xxx-x-x-x-4-x-x-x-x-46",
          ramp = { [7] = 40, [21] = -40, [31] = 40, [32] = 40 },
        },
        { 46, "----------x---------------x-----", mute = true },
      },
      {
        name = "Drum and Bass",
        drums = true,
        len = 32,
        { 36, "X---------x-----X-----x---x-----" },
        { 38, "----X--o-o--X--o----X--o-o--X-oo" },
        { 42, "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-" },
        { 51, "--x---x---x---x---x---x---x---x-", mute = true },
      },
      {
        name = "Techno Polymeter",
        drums = true,
        { 36, "X---X---X---X---" },
        { 46, "--x---x---x---x-" },
        { 39, "----x-------x--o" },
        { 42, "xoxxoxxoxxoxxoxx", b = 3, gate = 50 },
        { 75, "x--x---x--------", b = 10, vel = 74 },
        { 64, "x---x--x-----x--", b = 14, vel = 80, chance = 85 },
      },
      {
        name = "Dembow",
        drums = true,
        { 36, "X---X---X---X---" },
        { 38, "---x--x----x--x-" },
        { 42, "x-o-x-o-x-o-x-o-" },
        { 39, "---------------o", chance = 50 },
      },
      {
        name = "Bossa Nova",
        drums = true,
        { 36, "x--xx--xx--xx--x" },
        { 37, "x--x--x---x--x--" },
        { 42, "XoxoXoxoXoxoXoxo", vel = 78 },
      },
      {
        name = "Slow Blues 12/8",
        drums = true,
        len = 12,
        rate = 320,
        { 36, "X-----x-x---" },
        { 38, "---X-----X--" },
        { 51, "x-xx-xx-xx-x" },
        { 44, "---x-----x--" },
      },
    },
  },
  {
    title = "Bass",
    patterns = {
      {
        name = "Acid Line",
        legato = true,
        {
          36,
          "X-xx~xX-x-xx~-Xx",
          notes = { 0, 0, 0, 12, 12, 0, 3, 0, 0, 0, 10, 12, 12, 0, 7, 3 },
          gate = { [1] = 60, [3] = 50, [6] = 50, [9] = 60, [16] = 50 },
        },
      },
      {
        name = "Offbeat House Bass",
        {
          33,
          "--x---x---x--xx-",
          notes = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 5, 7, 0 },
          gate = 80,
        },
      },
      { name = "Rolling Bass", { 33, "-xXx-xXx-xXx-xXx", gate = 65 } },
      {
        name = "Synthwave Octaves",
        len = 32,
        {
          33,
          "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-",
          gate = 100,
          -- stylua: ignore
          notes = {
            0, 0, 12, 0, 0, 0, 12, 0, 0, 0, 12, 0, 0, 0, 12, 0,
            -4, 0, 8, 0, -4, 0, 8, 0, -2, 0, 10, 0, -2, 0, 10, 0,
          },
        },
      },
    },
  },
  {
    title = "Melodic",
    patterns = {
      {
        name = "Minor Arpeggio",
        {
          57,
          "XxxxxxxxXxxxxxxx",
          notes = { 0, 3, 7, 12, 15, 12, 7, 3, 0, 3, 7, 12, 15, 12, 7, 3 },
          gate = 70,
        },
      },
      {
        name = "Up and Down",
        mode = "pend",
        { 57, "Xxxxxxxx", b = 8, notes = { 0, 3, 7, 10, 12, 15, 19, 22 }, gate = 60 },
      },
      {
        name = "Dub Chords",
        swing = 54,
        { 64, "---x--x-----x---", gate = 40 },
        { 60, "---x--x-----x---", gate = 40 },
        { 57, "---x--x-----x---", gate = 40 },
      },
      {
        name = "String Ostinato 3+3+2",
        {
          62,
          "XooXooXoXooXooXo",
          notes = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -2, -2 },
          gate = 75,
        },
        { 50, "X-----x-X-----x-", notes = { 0, 0, 0, 0, 0, 0, 0, 0, -4, 0, 0, 0, 0, 0, -2, 0 } },
      },
    },
  },
  {
    title = "Experimental",
    patterns = {
      {
        name = "Five Against Seven",
        { 69, "x----", b = 5, gate = 80 },
        { 64, "x------", b = 7, gate = 80 },
        { 60, "x---x----", b = 9, gate = 80 },
        { 57, "X---------------~", gate = 100 },
      },
      {
        name = "Random Walk",
        mode = "wander",
        {
          57,
          "xxxxxxxxxxx-xx-x",
          notes = { 0, 3, 5, 7, 10, 12, 15, 17, 19, 22, 24, 0, 27, 29, 0, 31 },
          gate = 70,
          chance = 80,
        },
      },
    },
  },
  {
    title = "Templates",
    patterns = {
      {
        name = "Drum Kit",
        drums = true,
        { 36, "" },
        { 38, "" },
        { 39, "" },
        { 42, "" },
        { 46, "" },
        { 45, "" },
        { 50, "" },
        { 49, "" },
      },
      {
        name = "16 Pads",
        drums = true,
        { 36, "" },
        { 37, "" },
        { 38, "" },
        { 39, "" },
        { 40, "" },
        { 41, "" },
        { 42, "" },
        { 43, "" },
        { 44, "" },
        { 45, "" },
        { 46, "" },
        { 47, "" },
        { 48, "" },
        { 49, "" },
        { 50, "" },
        { 51, "" },
      },
      { name = "One Melodic Row", { 60, "", melodic = true } },
      {
        name = "C Minor Scale",
        { 72, "" },
        { 70, "" },
        { 68, "" },
        { 67, "" },
        { 65, "" },
        { 63, "" },
        { 62, "" },
        { 60, "" },
      },
      {
        name = "C Major Scale",
        { 72, "" },
        { 71, "" },
        { 69, "" },
        { 67, "" },
        { 65, "" },
        { 64, "" },
        { 62, "" },
        { 60, "" },
      },
    },
  },
}
-- a pattern of the groups by its name
local function find(name)
  for _, group in ipairs(factory.groups) do
    for _, entry in ipairs(group.patterns) do
      if entry.name == name then
        return entry
      end
    end
  end
end
-- what a new region begins with, until the user stores a template of his own
factory.default_drums = find("Drum Kit")
factory.default_melodic = find("C Major Scale")

-- the user's own templates are listed in this group too
factory.TEMPLATES = "Templates"

local VELOCITY = { o = 55, x = 100, X = 122 }
local VELOCITY_REPEATED = 92
local STEP_VALUES = { "gate", "chance", "off", "ramp" }

local function set_step(engine, row, i, letter, entry)
  local repeats = tonumber(letter)
  local velocity = VELOCITY[letter]
  if repeats then
    velocity = VELOCITY_REPEATED
  elseif letter == "x" and entry.vel then
    velocity = entry.vel
  end
  engine.put(row, i, "on", true)
  engine.put(row, i, "vel", velocity)
  if repeats then
    engine.put(row, i, "rep", repeats)
  end
  if entry.notes then
    engine.put(row, i, "note", entry.notes[i])
  end
  for _, name in ipairs(STEP_VALUES) do
    local value = entry[name]
    if type(value) == "table" then
      value = value[i]
    end
    if value then
      engine.put(row, i, name, value)
    end
  end
end

-- entry: one of the patterns above. -> a pattern
function factory.build(engine, entry)
  local pattern = engine.new_pattern(entry.len, entry.rate)
  pattern.swing = entry.swing or 50
  pattern.mode = entry.mode or "fwd"
  pattern.legato = entry.legato or false
  pattern.drums = entry.drums
  for _, row_entry in ipairs(entry) do
    local note, steps = row_entry[1], row_entry[2]
    local row = engine.add_row(pattern, "note", note)
    row.b, row.mute = row_entry.b, row_entry.mute
    if row_entry.notes or row_entry.melodic then
      row.melodic = true
    end
    for i = 1, math.min(#steps, pattern.len) do
      local letter = steps:sub(i, i)
      if letter == "~" then
        engine.put(row, i - 1, "tie", true)
      elseif letter ~= "-" then
        set_step(engine, row, i, letter, row_entry)
      end
    end
  end
  return pattern
end

return factory
