-- The patterns that come with the step sequencer. All drawn up by hand for this project, drums with
-- the notes of General MIDI.
--
-- One letter is one step:  - nothing   o soft (55)   x normal (100)   X loud (122)   2 to 9 so many
-- repeats   ~ the step before goes on (tied)
-- row: {note, steps, and what differs: notes = the pitch of each step, counted from the note of the
-- row; rep, chance, gate, off ... = {[step] = value}; a, b, mode, rate, name}
local F = {}
local list = {
  {
    "Drums",
    {
      {
        "Four on the Floor",
        drums = true,
        { 36, "X---X---X---X---" },
        { 39, "----x-------x---" },
        { 42, "o-oxo-oxo-oxo-ox" },
        { 46, "--x---x---x---x-" },
        { 70, "xoxoxoxoxoxoxoxo", vel = 70 },
      },
      {
        "Boom Bap",
        drums = true,
        swing = 60,
        { 36, "X------x--X-----" },
        { 38, "----X--o-o--X---" },
        { 42, "x-x-x-x-x-x-x-xo" },
        { 46, "--------------x-", mute = true },
      },
      {
        "Classic Break",
        drums = true,
        len = 64,
        { 36, "X-x-------xx----X-x-------xx----X-x-------x-------xx------x-----" },
        { 38, "----X--o-o--X--o----X--o-o--X--o----X--o-o----X--o--X--o-o----X-" },
        { 51, "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x---x-x-" },
        { 49, "----------------------------------------------------------X-----" },
      },
      {
        "Trap Hats",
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
        "Drum and Bass",
        drums = true,
        len = 32,
        { 36, "X---------x-----X-----x---x-----" },
        { 38, "----X--o-o--X--o----X--o-o--X-oo" },
        { 42, "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-" },
        { 51, "--x---x---x---x---x---x---x---x-", mute = true },
      },
      {
        "Techno Polymeter",
        drums = true,
        { 36, "X---X---X---X---" },
        { 46, "--x---x---x---x-" },
        { 39, "----x-------x--o" },
        { 42, "xoxxoxxoxxoxxoxx", b = 3, gate = 50 },
        { 75, "x--x---x--------", b = 10, vel = 74 },
        { 64, "x---x--x-----x--", b = 14, vel = 80, chance = 85 },
      },
      {
        "Dembow",
        drums = true,
        { 36, "X---X---X---X---" },
        { 38, "---x--x----x--x-" },
        { 42, "x-o-x-o-x-o-x-o-" },
        { 39, "---------------o", chance = 50 },
      },
      {
        "Bossa Nova",
        drums = true,
        { 36, "x--xx--xx--xx--x" },
        { 37, "x--x--x---x--x--" },
        { 42, "XoxoXoxoXoxoXoxo", vel = 78 },
      },
      {
        "Slow Blues 12/8",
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
    "Bass",
    {
      {
        "Acid Line",
        legato = true,
        {
          36,
          "X-xx~xX-x-xx~-Xx",
          notes = { 0, 0, 0, 12, 12, 0, 3, 0, 0, 0, 10, 12, 12, 0, 7, 3 },
          gate = { [1] = 60, [3] = 50, [6] = 50, [9] = 60, [16] = 50 },
        },
      },
      {
        "Offbeat House Bass",
        {
          33,
          "--x---x---x--xx-",
          notes = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 3, 0, 0, 5, 7, 0 },
          gate = 80,
        },
      },
      { "Rolling Bass", { 33, "-xXx-xXx-xXx-xXx", gate = 65 } },
      {
        "Synthwave Octaves",
        len = 32,
        {
          33,
          "x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-x-",
          gate = 100,
          notes = {
            0,
            0,
            12,
            0,
            0,
            0,
            12,
            0,
            0,
            0,
            12,
            0,
            0,
            0,
            12,
            0,
            -4,
            0,
            8,
            0,
            -4,
            0,
            8,
            0,
            -2,
            0,
            10,
            0,
            -2,
            0,
            10,
            0,
          },
        },
      },
    },
  },
  {
    "Melodic",
    {
      {
        "Minor Arpeggio",
        {
          57,
          "XxxxxxxxXxxxxxxx",
          notes = { 0, 3, 7, 12, 15, 12, 7, 3, 0, 3, 7, 12, 15, 12, 7, 3 },
          gate = 70,
        },
      },
      {
        "Up and Down",
        mode = "pend",
        { 57, "Xxxxxxxx", b = 8, notes = { 0, 3, 7, 10, 12, 15, 19, 22 }, gate = 60 },
      },
      {
        "Dub Chords",
        swing = 54,
        { 64, "---x--x-----x---", gate = 40 },
        { 60, "---x--x-----x---", gate = 40 },
        { 57, "---x--x-----x---", gate = 40 },
      },
      {
        "String Ostinato 3+3+2",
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
    "Experimental",
    {
      {
        "Five Against Seven",
        { 69, "x----", b = 5, gate = 80 },
        { 64, "x------", b = 7, gate = 80 },
        { 60, "x---x----", b = 9, gate = 80 },
        { 57, "X---------------~", gate = 100, rep = 1 },
      },
      {
        "Random Walk",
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
    "Templates",
    {
      {
        "Drum Kit",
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
        "16 Pads",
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
      { "One Melodic Row", { 60, "", melodic = true } },
      {
        "C Minor Scale",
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
        "C Major Scale",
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
local LEVEL = { o = 55, x = 100, X = 122 }
function F.build(E, d) -- d: one of the entries above -> a pattern
  local P = E.new(d.len, d.rate)
  P.swing, P.mode, P.legato, P.drums =
    d.swing or 50, d.mode or "fwd", d.legato or false, d.drums or nil
  for _, q in ipairs(d) do
    if type(q) == "table" then
      local row = E.add(P, "note", q[1])
      row.b, row.a, row.mode, row.name, row.mute = q.b, q.a, q.row_mode, q.name, q.mute
      if q.notes or q.melodic then
        row.melodic = true
      end
      for i = 1, math.min(#q[2], P.len) do
        local c = q[2]:sub(i, i)
        if c == "~" then
          E.put(row, i - 1, "tie", true)
        elseif c ~= "-" then
          E.put(row, i, "on", true)
          E.put(
            row,
            i,
            "vel",
            tonumber(c) and 92 or c == "x" and type(q.vel) == "number" and q.vel or LEVEL[c]
          )
          if tonumber(c) then
            E.put(row, i, "rep", tonumber(c))
          end
          if q.notes and q.notes[i] then
            E.put(row, i, "note", q.notes[i])
          end
          for _, k in ipairs({ "gate", "chance", "off", "ramp" }) do
            local v = q[k]
            if type(v) == "table" then
              v = v[i]
            end
            if v then
              E.put(row, i, k, v)
            end
          end
        end
      end
    end
  end
  return P
end
F.list = list
return F
