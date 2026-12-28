-- The engine of the step sequencer: patterns, and the notes they make. No window here, that is
-- reapertino_panel_steps.lua. (reapertino_steps.lua is only the command that opens it.)
--
-- A pattern lives in a normal MIDI region: its notes are written into the region, so the piano
-- roll, an export or a computer without these scripts see plain MIDI. The
-- pattern itself is a text of the take (P_EXT:reapertino_pattern), it goes along with undo, copies and splits.
--
-- Time: ticks, 960 for a quarter, counted from the beginning of the pattern. Every step rate is a
-- whole number of ticks. All times are kept as fractions of whole
-- numbers and rounded once, at the end, to the ticks of the region (floor(x + 1/2)), so nothing
-- drifts, however long the region is.
--
-- What a row plays: its steps from loop start to loop end, without the skipped ones, in the order
-- of its playback mode, again and again to the end of the region.
-- Each step lasts as long as its rate says, so rows of different length or rate run against each
-- other. Steps tied together are one long step with the values of the
-- first. Swing moves everything inside of two eighths or two sixteenths: the first half gets
-- longer, the second one shorter. Rows in triplets do not swing.
--
-- Chance and the random orders are not random at all: each roll is a number made of the pattern's
-- seed, the row, the step and the pass. So a pattern always gives
-- the same notes, also after undo or opening the project again, but each repetition gives others.
-- E.roll() takes another seed.
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local E = {}
local KEY = "P_EXT:reapertino_pattern"
local floor, max, min = math.floor, math.max, math.min

-- tables
-- ----------------------------------------------------------------------------------------------------------------
-- step rates: name, ticks. T triplet, D dotted
E.RATES = {
  { "4", 15360 },
  { "2", 7680 },
  { "1", 3840 },
  { "/2", 1920 },
  { "/4", 960 },
  { "/8", 480 },
  { "/16", 240 },
  { "/32", 120 },
  { "/64", 60 },
  { "1T", 2560 },
  { "2T", 1280 },
  { "4T", 640 },
  { "8T", 320 },
  { "16T", 160 },
  { "32T", 80 },
  { "1D", 5760 },
  { "2D", 2880 },
  { "4D", 1440 },
  { "8D", 720 },
  { "16D", 360 },
  { "32D", 180 },
  { "64D", 90 },
}
E.TICKS, E.RATE_NAME = {}, {}
for _, q in ipairs(E.RATES) do
  E.TICKS[q[1]] = q[2]
  E.RATE_NAME[q[2]] = q[1]
end
E.LENGTHS = {
  { "4 Based", { 16, 32, 48, 64 } },
  { "3 Based", { 12, 24, 36, 48 } },
  { "5 Based", { 20, 40, 60 } },
  { "7 Based", { 14, 28, 42, 56 } },
}
E.MODES = {
  { "fwd", "Forward" },
  { "rev", "Reverse" },
  { "ping", "Ping Pong" },
  { "pend", "Pendulum" },
  { "wander", "Wander" },
  { "shuffle", "Shuffle" },
  { "random", "Random" },
}
E.MODE_NAME = {}
for _, q in ipairs(E.MODES) do
  E.MODE_NAME[q[1]] = q[2]
end
E.CONDITIONS =
  { { "always", "Always" }, { "cycle", "Recurrence" }, { "first", "First Loop" }, {
    "last",
    "Last Loop",
  } }
-- values of a step: name, letter in the text, normal, low, high
E.FIELDS = {
  { "vel", "v", 100, 1, 127 },
  { "gate", "g", 100, 1, 100 },
  { "note", "n", 0, -127, 127 },
  { "oct", "o", 0, -4, 4 },
  { "rep", "r", 1, 1, 16 },
  { "chance", "c", 100, 0, 100 },
  { "off", "f", 0, -50, 50 },
  { "val", "w", 64, 0, 127 },
  { "it", "i", 1, 1, 16 },
  { "cyc", "y", 2, 1, 16 },
  { "ramp", "a", 0, -100, 100 },
  { "curve", "u", 0, -100, 100 },
  { "dist", "d", 0, -100, 100 },
}
E.F = {}
for _, f in ipairs(E.FIELDS) do
  E.F[f[1]] = { normal = f[3], low = f[4], high = f[5] }
end
E.DRUMS = {
  [35] = "Kick 2",
  [36] = "Kick 1",
  [37] = "Side Stick",
  [38] = "Snare 1",
  [39] = "Hand Clap",
  [40] = "Snare 2",
  [41] = "Floor Tom Low",
  [42] = "Hi-Hat Closed",
  [43] = "Floor Tom High",
  [44] = "Hi-Hat Pedal",
  [45] = "Tom Low",
  [46] = "Hi-Hat Open",
  [47] = "Tom Low-Mid",
  [48] = "Tom High-Mid",
  [49] = "Crash 1",
  [50] = "Tom High",
  [51] = "Ride 1",
  [52] = "China",
  [53] = "Ride Bell",
  [54] = "Tambourine",
  [55] = "Splash",
  [56] = "Cowbell",
  [57] = "Crash 2",
  [58] = "Vibraslap",
  [59] = "Ride 2",
  [60] = "Bongo High",
  [61] = "Bongo Low",
  [62] = "Conga Mute",
  [63] = "Conga High",
  [64] = "Conga Low",
  [65] = "Timbale High",
  [66] = "Timbale Low",
  [67] = "Agogo High",
  [68] = "Agogo Low",
  [69] = "Cabasa",
  [70] = "Maracas",
  [71] = "Whistle Short",
  [72] = "Whistle Long",
  [73] = "Guiro Short",
  [74] = "Guiro Long",
  [75] = "Claves",
  [76] = "Woodblock High",
  [77] = "Woodblock Low",
  [78] = "Cuica Mute",
  [79] = "Cuica Open",
  [80] = "Triangle Mute",
  [81] = "Triangle Open",
}
E.CCS = {
  [1] = "Modulation",
  [2] = "Breath",
  [4] = "Foot Controller",
  [5] = "Portamento Time",
  [7] = "Volume",
  [10] = "Pan",
  [11] = "Expression",
  [64] = "Sustain",
  [65] = "Portamento",
  [66] = "Sostenuto",
  [67] = "Soft Pedal",
  [71] = "Resonance",
  [72] = "Release",
  [73] = "Attack",
  [74] = "Cutoff",
  [91] = "Reverb Send",
  [93] = "Chorus Send",
}
local LETTER = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }
-- the octaves of the piano roll: REAPER calls 60 C4, unless its preference (midioctoffs) moves them
function E.pitch_name(p)
  local o = r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("midioctoffs", 1) or 1
  return LETTER[p % 12 + 1] .. (p // 12 - 2 + o)
end

-- a pattern
-- -------------------------------------------------------------------------------------------------------------
-- P: {len = steps, rate = ticks, mode, swing = 50 to 75, div = 240 or 480 (what swings), legato, ch
-- = 1 to 16, slide, seed, ids = the last number given to a row, drums = the rows are drums, rows,
--   w = what stands in the region}
-- row: {id, kind = "note" "cc" "bend" "press", num = pitch or controller, name, mute, solo, rate,
-- mode, a, b (loop start and end), ch, slide (nil: as the pattern), steps = {[1] = step or nil}}
-- step: {on, tie (with the next step), skip, rate, cond, and the values of E.FIELDS}. A value that
-- is normal is left out; a step that says nothing is nil
function E.seed()
  return math.random(1, 0x7FFFFFFF)
end
function E.new(len, rate)
  return {
    len = len or 16,
    rate = rate or 240,
    mode = "fwd",
    swing = 50,
    div = 240,
    legato = false,
    ch = 1,
    slide = false,
    seed = E.seed(),
    ids = 0,
    rows = {},
  }
end
function E.add(P, kind, num, at)
  P.ids = P.ids + 1
  local row = { id = P.ids, kind = kind, num = num, steps = {} }
  table.insert(P.rows, at or #P.rows + 1, row)
  return row
end
function E.get(row, i, k)
  local s = row.steps[i]
  local v = s and s[k]
  if v == nil then
    local f = E.F[k]
    return f and f.normal
  end
  return v
end
local function empty(s)
  for _, v in pairs(s) do
    if v then
      return false
    end
  end
  return true
end
function E.put(row, i, k, v) -- true when that is new
  local f = E.F[k]
  if f and v then
    v = max(f.low, min(f.high, floor(v + 0.5)))
    if v == f.normal then
      v = nil
    end
  end
  v = v or nil
  local s = row.steps[i]
  if (s and s[k] or nil) == v then
    return false
  end
  if not s then
    s = {}
    row.steps[i] = s
  end
  s[k] = v
  if empty(s) then
    row.steps[i] = nil
  end
  return true
end
local function copy(v)
  if type(v) ~= "table" then
    return v
  end
  local o = {}
  for k, x in pairs(v) do
    o[k] = copy(x)
  end
  return o
end
E.copy = copy
function E.first(row)
  return row.a or 1
end
function E.last(P, row)
  return max(E.first(row), min(P.len, row.b or P.len))
end
function E.rate(P, row)
  return row and row.rate or P.rate
end
function E.mode(P, row)
  return row and row.mode or P.mode
end
function E.ch(P, row)
  return row.ch or P.ch
end
function E.is_note(row)
  return row.kind == "note"
end
function E.automation_value(row, v) -- as the player reads it
  if row.kind == "bend" then
    return floor(max(-8192, min(8191, (v - 64) * 128 + (v == 127 and 127 or 0))))
  end
  return v
end

-- text
-- ------------------------------------------------------------------------------------------------------------------
-- 1|len=16;rate=240;...|id=1;kind=note;num=36;name=Kick;...:1x,5xv90|...|=what stands in the region. Names are written with %20 and the like
local function esc(s)
  return (
    s:gsub("[^%w%-_.+# ]", function(c)
      return ("%%%02X"):format(c:byte())
    end):gsub(" ", "%%20")
  )
end
local function plain(s)
  return (s:gsub("%%(%x%x)", function(h)
    return string.char(tonumber(h, 16))
  end))
end
local HEADER =
  { "len", "rate", "mode", "swing", "div", "legato", "ch", "slide", "seed", "ids", "drums", "mono" }
local ROW = {
  "id",
  "kind",
  "num",
  "name",
  "mute",
  "solo",
  "rate",
  "mode",
  "a",
  "b",
  "ch",
  "slide",
  "icon",
  "color",
  "melodic",
}
local STATE = { "phase", "len", "eff", "stop", "lead", "sum", "raw", "quant", "loop", "q0" }
local TEXTS =
  { name = true, quant = true, sum = true, raw = true, mode = true, kind = true, icon = true }
local function fields(t, list)
  local o = {}
  for _, k in ipairs(list) do
    local v = t[k]
    if v == true then
      o[#o + 1] = k .. "=yes"
    elseif type(v) == "number" then
      o[#o + 1] = k
        .. "="
        .. (
          math.type(v) == "integer" and tostring(v)
          or v == floor(v) and math.abs(v) < 1e15 and ("%d"):format(v)
          or ("%.17g"):format(v)
        )
    elseif v then
      o[#o + 1] = k .. "=" .. esc(v)
    end
  end
  return table.concat(o, ";")
end
local function unfields(s)
  local o = {}
  for k, v in s:gmatch("(%w+)=([^;]*)") do
    if v == "yes" and not TEXTS[k] then
      o[k] = true
    elseif TEXTS[k] then
      o[k] = plain(v)
    else
      o[k] = math.tointeger(tonumber(v)) or tonumber(v)
    end
  end
  return o
end
local function steps_text(row)
  local at, o = {}, {}
  for i in pairs(row.steps) do
    at[#at + 1] = i
  end
  table.sort(at)
  for _, i in ipairs(at) do
    local s = row.steps[i]
    local t = i
      .. (s.on and "x" or "")
      .. (s.tie and "t" or "")
      .. (s.skip and "k" or "")
      .. (s.rate and "R" .. s.rate or "")
      .. (s.cond and "C" .. s.cond .. "." or "")
    for _, f in ipairs(E.FIELDS) do
      if s[f[1]] then
        t = t .. f[2] .. s[f[1]]
      end
    end
    o[#o + 1] = t
  end
  return table.concat(o, ",")
end
local BY_LETTER = {}
for _, f in ipairs(E.FIELDS) do
  BY_LETTER[f[2]] = f
end
local function steps_of(t)
  local steps = {}
  for one in t:gmatch("[^,]+") do
    local i, rest = one:match("^(%d+)(.*)$")
    i = tonumber(i)
    if i and i >= 1 and i <= 64 then
      local s = {}
      rest = rest:gsub("C(%a+)%.", function(c)
        for _, q in ipairs(E.CONDITIONS) do
          if q[1] == c and c ~= "always" then
            s.cond = c
          end
        end
        return ""
      end)
      for l, n in rest:gmatch("(%a)(%-?%d*)") do
        if l == "x" then
          s.on = true
        elseif l == "t" then
          s.tie = true
        elseif l == "k" then
          s.skip = true
        elseif l == "R" then
          s.rate = E.RATE_NAME[tonumber(n)] and tonumber(n) or nil
        elseif BY_LETTER[l] and tonumber(n) then
          local f = BY_LETTER[l]
          local v = max(f[4], min(f[5], floor(tonumber(n))))
          if v ~= f[3] then
            s[f[1]] = v
          end
        end
      end
      if not empty(s) then
        steps[i] = s
      end
    end
  end
  return steps
end
-- bare: without the state of the region, for files and the clipboard
function E.encode(P, bare)
  local o = { "1", fields(P, HEADER) }
  for _, row in ipairs(P.rows) do
    o[#o + 1] = fields(row, ROW) .. ":" .. steps_text(row)
  end
  if P.w and not bare then
    o[#o + 1] = "@" .. fields(P.w, STATE)
  end
  return table.concat(o, "|")
end
local function whole(v, low, high, normal)
  v = math.tointeger(v)
  return v and v >= low and v <= high and v or normal
end
-- nil when it is no pattern. A damaged or newer text never breaks anything: what makes no sense is
-- left out
function E.decode(s)
  if type(s) ~= "string" or s:sub(1, 2) ~= "1|" then
    return nil
  end
  local parts = {}
  for p in (s:sub(3) .. "|"):gmatch("([^|]*)|") do
    parts[#parts + 1] = p
  end
  local P = unfields(parts[1] or "")
  P.len, P.rate, P.swing =
    whole(P.len, 1, 64, 16), E.RATE_NAME[P.rate] and P.rate or 240, whole(P.swing, 50, 75, 50)
  P.div, P.ch, P.seed, P.ids =
    P.div == 480 and 480 or 240,
    whole(P.ch, 1, 16, 1),
    whole(P.seed, 0, math.maxinteger, 1),
    whole(P.ids, 0, 1 << 40, 0)
  P.mode, P.legato, P.slide, P.rows =
    E.MODE_NAME[P.mode] and P.mode or "fwd", P.legato == true, P.slide == true, {}
  P.mono, P.drums = P.mono == true or nil, P.drums == true or nil
  for n = 2, #parts do
    if parts[n]:sub(1, 1) == "@" then
      local w = unfields(parts[n]:sub(2))
      if w.phase and w.len and w.eff and w.sum then
        P.w = w
      end
    else
      local a, b = parts[n]:match("^([^:]*):(.*)$")
      if a then
        local row = unfields(a)
        if
          (row.kind == "note" or row.kind == "cc" or row.kind == "bend" or row.kind == "press")
          and #P.rows < 128
        then
          row.num, row.a, row.b, row.ch =
            whole(row.num, 0, row.kind == "cc" and 119 or 127, row.kind == "cc" and 1 or 60),
            whole(row.a, 1, 64),
            whole(row.b, 1, 64),
            whole(row.ch, 1, 16)
          row.rate, row.mode =
            E.RATE_NAME[row.rate] and row.rate or nil, E.MODE_NAME[row.mode] and row.mode or nil
          if not whole(row.id, 1, 1 << 40) then
            P.ids = P.ids + 1
            row.id = P.ids
          end
          P.ids = max(P.ids, row.id)
          row.steps = steps_of(b)
          P.rows[#P.rows + 1] = row
        end
      end
    end
  end
  return P
end

-- what a row plays
-- --------------------------------------------------------------------------------------------------------
-- a number of 64 bits from five others (splitmix64)
local function mix(x)
  x = x + 0x9E3779B97F4A7C15
  x = (x ~ x >> 30) * 0xBF58476D1CE4E5B9
  x = (x ~ x >> 27) * 0x94D049BB133111EB
  return x ~ x >> 31
end
-- never below 0
local function dice(seed, id, kind, a, b)
  return mix(mix(mix(mix(mix(seed) ~ id) ~ kind) ~ a) ~ b) >> 1
end
E.dice = dice
local ORDER, WALK, SHUFFLE, PICK, CHANCE = 1, 2, 3, 4, 5
-- the steps as they are played: tied ones are one. {i = first step, last, dur = ticks}
function E.atoms(P, row)
  local o, a, b, base = {}, E.first(row), E.last(P, row), E.rate(P, row)
  local i = a
  while i <= b do
    local q = { i = i, last = i, dur = 0 }
    while true do
      local s = row.steps[i]
      if not (s and s.skip) then
        if q.dur == 0 then
          q.i = i
        end
        q.dur = q.dur + (s and s.rate or base)
      end
      q.last = i
      if not (s and s.tie) or i >= b then
        break
      end
      i = i + 1
    end
    if q.dur > 0 then
      o[#o + 1] = q
    end
    i = i + 1
  end
  return o
end
-- calls fn(start, atom, pass) for everything that begins before "to" and could still be heard at "from", in order
function E.play(P, row, from, to, fn)
  local A, mode = E.atoms(P, row), E.mode(P, row)
  local n = #A
  if n == 0 then
    return
  end
  local all, long, even = 0, 0, true
  for _, q in ipairs(A) do
    all = all + q.dur
    long = max(long, q.dur)
    if q.dur ~= A[1].dur then
      even = false
    end
  end
  -- an offset and the swing move them later
  local t, pass = 0, 0
  from = from - 2 * long - P.div
  -- one step to the left or the right, as the dice say; from the ends only back
  if mode == "wander" then
    local at, k = 1, 0
    while t < to do
      if t + A[at].dur > from then
        fn(t, A[at], k // n, k)
      end
      t = t + A[at].dur
      k = k + 1
      if n > 1 then
        at = at == 1 and 2
          or at == n and n - 1
          or dice(P.seed, row.id, WALK, k, 0) & 1 == 0 and at - 1
          or at + 1
      end
    end
  elseif mode == "random" then
    local k = even and max(0, from // all * n) or 0
    t = k * A[1].dur
    while t < to do
      local q = A[dice(P.seed, row.id, PICK, k, 0) % n + 1]
      if t + q.dur > from then
        fn(t, q, k // n, k)
      end
      t = t + q.dur
      k = k + 1
    end
  elseif mode == "shuffle" then
    pass = max(0, from // all)
    t = pass * all
    while t < to do
      local l = {}
      for i = 1, n do
        l[i] = i
      end
      for i = n, 2, -1 do
        local j = dice(P.seed, row.id, SHUFFLE, pass, i) % i + 1
        l[i], l[j] = l[j], l[i]
      end
      for i = 1, n do
        if t < to then
          fn(t, A[l[i]], pass)
        end
        t = t + A[l[i]].dur
      end
      pass = pass + 1
    end
  else
    local fwd, back = {}, {}
    for i = 1, n do
      fwd[i], back[i] = A[i], A[n + 1 - i]
    end
    local two = { fwd, fwd }
    if mode == "rev" then
      two = { back, back }
    elseif mode == "ping" then
      two = { fwd, back }
    elseif mode == "pend" then
      table.remove(back, 1)
      table.remove(back)
      two = { fwd, back }
    end
    local both = 0
    for _, l in ipairs(two) do
      for _, q in ipairs(l) do
        both = both + q.dur
      end
    end
    pass = max(0, from // both) * 2
    t = pass // 2 * both
    while t < to do
      for _, q in ipairs(two[pass % 2 + 1]) do
        if t < to then
          fn(t, q, pass)
        end
        t = t + q.dur
      end
      pass = pass + 1
    end
  end
end
-- which rows are heard
function E.audible(P)
  local any, o = false, {}
  for _, row in ipairs(P.rows) do
    any = any or row.solo
  end
  for i, row in ipairs(P.rows) do
    o[i] = not row.mute and (not any or row.solo) or false
  end
  return o
end
-- swing: base + num / den ticks -> the same as three whole numbers, later or not
local function swung(P, base, num, den)
  local g = P.div
  local x = base * den + num
  local two = 2 * g * den
  local k = x // two
  local y = x - k * two
  local half, s = g * den, P.swing
  return k * 2 * g, y < half and y * s or half * s + (y - half) * (100 - s), den * 50
end
-- Which step sounds at a tick of the pattern: -> first step, last step (tied), from, to. For the
-- light in the grid; keeps the answer in memo until it changes
function E.now(P, row, t, memo)
  local m = memo[row.id]
  if m and t >= m.from and t < m.to then
    return m.i, m.last
  end
  local function at(x)
    if P.swing == 50 or E.rate(P, row) % 3 ~= 0 and E.rate(P, row) % 5 == 0 then
      return x
    end
    local a, b, c = swung(P, x, 0, 1)
    return a + b / c
  end
  local best, from, to
  E.play(P, row, t, t + P.div + 1, function(x, q)
    local a, b = at(x), at(x + q.dur)
    if t >= a and t < b then
      best, from, to = q, a, b
    end
  end)
  if not best then
    memo[row.id] = nil
    return nil
  end
  memo[row.id] = { i = best.i, last = best.last, from = from, to = to }
  return best.i, best.last
end
-- The step that begins nearest to a tick of the pattern -> step, from, to
function E.near(P, row, t)
  local m = {}
  local i = E.now(P, row, t, m)
  if not i then
    return
  end
  local q = m[row.id]
  if t - q.from <= q.to - t then
    return i, q.from, q.to
  end
  local o = {}
  local k = E.now(P, row, q.to + 0.5, o)
  if k then
    return k, o[row.id].from, o[row.id].to
  end
  return i, q.from, q.to
end
-- other chance and other random orders from now on
function E.roll(P)
  local s = P.seed
  repeat
    P.seed = E.seed()
  until P.seed ~= s
  return true
end
-- 2560, 1280, 640, 320, 160, 80
local function triplet(t)
  return t % 3 ~= 0 and t % 5 == 0
end
-- does this step sound in this pass? k: how many steps were played before it, only where a step can
-- come twice in one pass
local function sounds(P, row, s, i, pass, k, last)
  if not s or not s.on then
    return false
  end
  if
    s.cond == "first" and pass ~= 0
    or s.cond == "last" and pass ~= last
    or s.cond == "cycle" and pass % (s.cyc or 2) + 1 ~= (s.it or 1)
  then
    return false
  end
  local c = s.chance or 100
  return c >= 100 or dice(P.seed, row.id, CHANCE, k and i | 256 or i, k or pass) % 100 < c
end
-- The events of a pattern between two places of the region. W: {phase = ticks of the region from
-- the beginning of the pattern to the beginning of its source, len = length of
-- the source, eff = ticks of the region in a quarter (960 in a region that is not stretched), stop
-- = end of the region in ticks of the pattern, lead = a note that began
-- before the source goes on in it, at = function(quarter) for a region that has a tempo of its own}
-- -> notes {a, b, c (0 to 15), p, v} in order, others {t, msg, shape}
-- sorted by a whole number below 2^43; equal ones stay in their order. Much faster than a function
-- that compares
local function by_number(l, key)
  local k, o = {}, {}
  for i, x in ipairs(l) do
    k[i] = key(x) << 20 | i
  end
  table.sort(k)
  for i, x in ipairs(k) do
    o[i] = l[x & 0xFFFFF]
  end
  return o
end
local ratio = {}
-- as a fraction of 960, nil when it is none with small numbers
local function fraction(eff)
  local m = eff / 960
  if ratio.of == m then
    return ratio.a, ratio.b
  end
  ratio = { of = m }
  for b = 1, 1000 do
    local a = floor(m * b + 0.5)
    if a > 0 and math.abs(m * b - a) < 1e-9 * b then
      ratio.a, ratio.b = a, b
      break
    end
  end
  return ratio.a, ratio.b
end
function E.make(P, W)
  local phase, len = W.phase, W.len
  local ma, mb = fraction(W.eff)
  if W.at then
    ma = nil
  end
  local function place(base, num, den) -- to ticks of the region
    if ma then
      local x = base * ma
      local q = x // mb
      local rest = (x - q * mb) * den + num * ma
      local d = den * mb
      return q + (2 * rest + d) // (2 * d) - phase
    end
    local t = base + num / den
    return floor((W.at and W.at(t / 960) or t * W.eff / 960) + 0.5) - phase
  end
  local m = W.eff / 960
  local from, to = floor(phase / m) - 1, math.ceil((phase + len) / m) + 1
  if W.at then
    from, to = 0, floor(W.stop or to) + 3840
  end
  local heard, notes, others = E.audible(P), {}, {}
  for n, row in ipairs(P.rows) do
    if heard[n] then
      local ch, shift = E.ch(P, row) - 1, P.swing ~= 50 and not triplet(E.rate(P, row))
      local function at(base, num, den)
        if shift then
          return place(swung(P, base, num, den))
        end
        return place(base, num, den)
      end
      local last, waits = -1, false
      for _, s in pairs(row.steps) do
        if s.cond == "last" then
          waits = true
        end
      end
      if waits then
        E.play(P, row, W.stop - 1, W.stop, function(t, _, pass)
          if t < W.stop then
            last = pass
          end
        end)
      end
      local fast = ma == 1 and mb == 1 and not shift
      local note, slide = row.kind == "note", row.slide
      if slide == nil then
        slide = P.slide
      end
      -- automation from the beginning: its last value before the source counts
      E.play(P, row, note and from or 0, to, function(t, q, pass, k)
        local i = q.i
        local s = row.steps[i]
        if not sounds(P, row, s, i, pass, k, last) then
          return
        end
        local grid = at(t, 0, 1)
        if grid >= len then
          return
        end
        local off, D = s.off or 0, q.dur
        if not note then
          -- an offset never moves it out of the region
          local x = max(at(t, D * off, 100), 0)
          if grid < 0 then
            x = grid
          end
          if x < len then
            others[#others + 1] = {
              t = x,
              row = row,
              step = i,
              v = E.automation_value(row, s.val or 64),
              slide = slide,
              ch = ch,
            }
          end
          return
        end
        local p = row.num + (s.note or 0) + 12 * (s.oct or 0)
        while p > 127 do
          p = p - 12
        end
        while p < 0 do
          p = p + 12
        end
        -- one note on the grid: the same as below, in whole numbers
        if fast and not s.off and not s.rep then
          local gate = s.gate or 100
          local a = t - phase
          local b = t + (2 * D * gate + 100) // 200 - phase
          if P.legato and gate == 100 then
            b = b + 1
          end
          if b <= a then
            b = a + 1
          end
          if a < 0 and b > 0 and W.lead then
            a = 0
          end
          if a >= 0 then
            notes[#notes + 1] =
              { a = a, b = min(b, len), c = ch, p = p, v = s.vel or 100, row = row, i = i }
          end
          return
        end
        local c, gate, vel, ramp, curve, dist =
          s.rep or 1, s.gate or 100, s.vel or 100, s.ramp or 0, s.curve or 0, s.dist or 0
        local cc = 400 * c * c
        local den = 100 * cc
        -- where repetition j begins, in cc-ths of the step
        local function part(j)
          return 400 * c * j + 3 * dist * j * (c - j)
        end
        for j = 0, c - 1 do
          local num = D * off * cc + D * part(j) * 100
          local a, b = at(t, num, den), at(t, num + D * gate * (part(j + 1) - part(j)), den)
          if P.legato and gate == 100 then
            b = b + 1
          end
          -- moved out of the region by its offset: it begins with the region
          if grid >= 0 then
            b = max(b, a < 0 and 1 or b)
            a = max(a, 0)
          end
          if b <= a then
            b = a + 1
          end
          if a < 0 and b > 0 and W.lead then
            a = 0
          end
          if a >= 0 and a < len then
            local v = vel
            if c > 1 and ramp ~= 0 then
              local e = c - 1
              local g = 100 * j * e - curve * j * (e - j)
              if ramp > 0 then
                g = 100 * e * e - g
              end
              local d = 10000 * e * e
              v = max(1, min(127, (2 * vel * (d - math.abs(ramp) * g) + d) // (2 * d)))
            end
            notes[#notes + 1] = { a = a, b = min(b, len), c = ch, p = p, v = v, row = row, i = i }
          end
        end
      end)
    end
  end
  -- REAPER and most players end all notes of a pitch at the first end, so one pitch never overlaps
  -- itself: notes that begin together are one, the loudest and
  -- longest counts; the others end where the next one begins
  local voice, o = {}, {}
  for _, n in ipairs(notes) do
    local k = n.c << 7 | n.p
    local l = voice[k]
    if not l then
      l = {}
      voice[k] = l
    end
    l[#l + 1] = n
  end
  for _, l in pairs(voice) do
    local sorted = true
    for i = 2, #l do
      if l[i].a <= l[i - 1].a then
        sorted = false
        break
      end
    end
    if not sorted then
      table.sort(l, function(x, y)
        if x.a ~= y.a then
          return x.a < y.a
        end
        if x.b ~= y.b then
          return x.b < y.b
        end
        return x.v < y.v
      end)
    end
    local was
    for _, n in ipairs(l) do
      if was and was.a == n.a then
        was.b, was.v = max(was.b, n.b), max(was.v, n.v)
      else
        if was then
          was.b = min(was.b, n.a)
        end
        was = n
        o[#o + 1] = n
      end
    end
  end
  o = by_number(o, function(n)
    return n.a << 11 | n.c << 7 | n.p
  end)
  -- automation: one value for each place, the lowest row counts
  local lane, rest = {}, {}
  for i, e in ipairs(others) do
    e.i = i
    local k = e.row.kind .. ":" .. e.ch .. ":" .. (e.row.kind == "cc" and e.row.num or 0)
    lane[k] = lane[k] or {}
    local l = lane[k]
    l[#l + 1] = e
  end
  local names = {}
  for k in pairs(lane) do
    names[#names + 1] = k
  end
  table.sort(names)
  for _, k in ipairs(names) do
    local l = lane[k]
    table.sort(l, function(x, y)
      if x.t ~= y.t then
        return x.t < y.t
      end
      return x.i < y.i
    end)
    for i, e in ipairs(l) do
      -- the last one before the source is its first value
      if
        (not l[i + 1] or l[i + 1].t > e.t)
        and (e.t >= 0 or l[i + 1] and l[i + 1].t > 0 or not l[i + 1])
      then
        local v, kind = e.v, e.row.kind
        local x = max(0, e.t)
        local msg = kind == "cc" and string.char(0xB0 | e.ch, e.row.num, v)
          or kind == "press" and string.char(0xD0 | e.ch, v)
          or string.char(0xE0 | e.ch, (v + 8192) & 127, (v + 8192) >> 7)
        -- REAPER keeps no curve for CC 0 and 32 to 63
        rest[#rest + 1] = {
          row = e.row,
          i = e.step,
          t = x,
          m = msg,
          f = e.slide
              and l[i + 1]
              and not (kind == "cc" and (e.row.num == 0 or e.row.num > 31 and e.row.num < 64))
              and 16
            or 0,
        }
      end
    end
  end
  table.sort(rest, function(x, y)
    if x.t ~= y.t then
      return x.t < y.t
    end
    return x.m < y.m
  end)
  return o, rest
end

-- the events of a region
-- ------------------------------------------------------------------------------------------------------
-- notes {a, b, c, p, v, f = flags}, rest = all others {t, f, m, more = the curve behind it} without
-- the names of notes that are written anew, stop = the end mark {t, f, m}
function E.events(tk, bare) -- bare: without the notes, that is faster
  local ok, s = r.MIDI_GetAllEvts(tk, "")
  if not ok then
    return nil
  end
  local notes, rest, open, t, at, last, stop = {}, {}, {}, 0, 1, nil, nil
  local unpack, byte, size = string.unpack, string.byte, #s
  while at <= size do
    local d, f, long = unpack("<i4BI4", s, at)
    t = t + d
    at = at + 9
    local st, p, v = byte(s, at, at + 2)
    local kind = long == 3 and st >> 4 or 0
    local m
    if at + long > size or kind ~= 8 and kind ~= 9 then
      m = s:sub(at, at + long - 1)
    end
    at = at + long
    if at > size then
      stop = { t = t, f = f, m = m }
    elseif bare and kind >= 8 and kind <= 9 then
    elseif kind == 9 and v > 0 then
      local n = { a = t, c = st & 15, p = p, v = v, f = f & 2 }
      notes[#notes + 1] = n
      local k = n.c << 7 | p
      local l = open[k]
      if l then
        l[#l + 1] = n
      else
        open[k] = { n }
      end
    elseif kind == 8 or kind == 9 then
      local k = (st & 15) << 7 | p
      local l = open[k]
      if l then
        for _, n in ipairs(l) do
          n.b = t
        end
        open[k] = nil
      end
    elseif last and m:sub(1, 5) == "CCBZ " and last.t == t then
      last.more = string.pack("<i4Bs4", 0, f, m)
    elseif #m > 0 and not m:match("^\255\15NOTE ") then
      last = { t = t, f = f, m = m }
      rest[#rest + 1] = last
    end
  end
  if not stop then
    return nil
  end
  for _, l in pairs(open) do
    for _, n in ipairs(l) do
      n.b = stop.t
    end
  end
  notes = by_number(notes, function(n)
    return n.a << 11 | n.c << 7 | n.p
  end)
  for i = 2, #notes do
    local k = i
    while
      k > 1
      and notes[k].b < notes[k - 1].b
      and notes[k].p == notes[k - 1].p
      and notes[k].a == notes[k - 1].a
      and notes[k].c == notes[k - 1].c
    do
      notes[k], notes[k - 1] = notes[k - 1], notes[k]
      k = k - 1
    end
  end
  return notes, rest, stop
end
-- what the automation rows of a pattern write: all other events belong to the user and stay where they are
local function owned(P)
  local o = {}
  for _, row in ipairs(P.rows) do
    local c = E.ch(P, row) - 1
    if row.kind == "cc" then
      o[0xB000 | c << 8 | row.num] = true
    elseif row.kind == "press" then
      o[0xD000 | c << 8] = true
    elseif row.kind == "bend" then
      o[0xE000 | c << 8] = true
    end
  end
  return function(m)
    local x = m:byte(1)
    return x and x < 0xF0 and (o[x << 8] or #m > 1 and o[x << 8 | m:byte(2)]) or false
  end
end
E.owned = owned
local PRIME, START = 0x9E3779B97F4A7C15, 0xCBF29CE484222325 -- check sums of 64 bits
local function notes_sum(notes, len)
  local h = (START ~ len) * PRIME
  for _, n in ipairs(notes) do
    h = (h ~ h >> 31 ~ (n.a << 31 ~ n.b)) * PRIME
    h = (h ~ h >> 29 ~ (n.c << 16 | n.p << 9 | n.v << 2 | (n.f or 0))) * PRIME
  end
  return ("%016x"):format(h ~ h >> 32)
end
local function rest_sum(rest)
  local h = START
  for _, e in ipairs(rest) do
    h = (h ~ h >> 31 ~ (e.t << 9 | e.f & 0xF2)) * PRIME
    for i = 1, #e.m do
      h = (h ~ h >> 29 ~ e.m:byte(i)) * PRIME
    end
  end
  return ("%016x"):format(h ~ h >> 32)
end
local function ours(P, rest)
  local is, o = owned(P), {}
  for _, e in ipairs(rest) do
    if is(e.m) then
      o[#o + 1] = e
    end
  end
  table.sort(o, function(x, y)
    if x.t ~= y.t then
      return x.t < y.t
    end
    return x.m < y.m
  end)
  return o
end
local function put_events(tk, notes, rest, len, stop)
  -- l: time, kind and number of an event in one whole number
  local l, o, t, pack = {}, {}, 0, string.pack
  for i, e in ipairs(rest) do
    l[#l + 1] = e.t << 24 | 1 << 22 | i
  end
  -- ends first, so that a note can begin where one of its pitch ends
  for i, n in ipairs(notes) do
    l[#l + 1] = n.a << 24 | 2 << 22 | i
    l[#l + 1] = n.b << 24 | i
  end
  table.sort(l)
  for k, x in ipairs(l) do
    local at, kind, i = x >> 24, x >> 22 & 3, x & 0x3FFFFF
    local d = at - t
    t = at
    if kind == 1 then
      local e = rest[i]
      o[k] = pack("<i4Bs4", d, e.f, e.m) .. (e.more or "")
    else
      local n = notes[i]
      o[k] = pack(
        "<i4BI4BBB",
        d,
        n.f or 0,
        3,
        (kind == 2 and 0x90 or 0x80) | n.c,
        n.p,
        kind == 2 and n.v or 0
      )
    end
  end
  o[#o + 1] = string.pack(
    "<i4Bs4",
    len - t,
    stop and stop.f or 0,
    stop and #stop.m == 3 and stop.m or "\xB0\x7B\0"
  )
  local ok = r.MIDI_SetAllEvts(tk, table.concat(o))
  r.MIDI_Sort(tk)
  return ok
end

-- a region
-- ----------------------------------------------------------------------------------------------------------------
-- the region parameters of the inspector (quantize, delay, velocity ...)
local Q
local function params()
  Q = Q
    or dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_region_quantize.lua")
  return Q
end
local QKEY = "P_EXT:reapertino_quantize"
local function ext(tk, key, v)
  if v then
    return r.GetSetMediaItemTakeInfo_String(tk, key, v, true)
  end
  return select(2, r.GetSetMediaItemTakeInfo_String(tk, key, "", false))
end
-- the region parameters as a text, "" when all are normal
local function settings(tk)
  if ext(tk, QKEY) == "" then
    return ""
  end
  local v, o, any = params().get(tk), {}, false
  for _, k in ipairs({
    "grid",
    "swing",
    "strength",
    "delay",
    "velocity",
    "dynamics",
    "gate",
    "range",
  }) do
    o[#o + 1] = k .. " " .. ("%.8g"):format(v[k])
    if math.abs(v[k] - Q.NORMAL[k]) > 1e-9 then
      any = true
    end
  end
  return any and table.concat(o, " ") or ""
end
function E.text(tk)
  return ext(tk, KEY)
end
function E.read(tk)
  return E.decode(ext(tk, KEY))
end
-- all takes with the same notes (pooled regions), this one first
-- The usual one of the last values, about a second of rounds. Right from the second value on, and a
-- moment in which the sound falls behind does not count
function E.usual(ring, v)
  ring.i = (ring.i or 0) % 31 + 1
  ring[ring.i] = v
  local l = {}
  for i, q in ipairs(ring) do
    l[i] = q
  end
  table.sort(l)
  return l[#l // 2 + 1]
end
function E.pool(tk)
  local o = { tk }
  if not r.BR_GetMidiTakePoolGUID then
    return o
  end
  local ok, id = r.BR_GetMidiTakePoolGUID(tk)
  if not ok or not id or id == "" then
    return o
  end
  for i = 0, r.CountMediaItems(0) - 1 do
    local it = r.GetMediaItem(0, i)
    for k = 0, r.CountTakes(it) - 1 do
      local x = r.GetTake(it, k)
      if x and x ~= tk and r.TakeIsMIDI(x) then
        local yes, other = r.BR_GetMidiTakePoolGUID(x)
        if yes and other == id then
          o[#o + 1] = x
        end
      end
    end
  end
  return o
end
-- the tempo of a region: ticks in a quarter of the project, and a function when that is not the
-- same everywhere (a region with a tempo of its own)
function E.pace(tk)
  local q0 = r.MIDI_GetProjQNFromPPQPos(tk, 0)
  local eff = r.MIDI_GetPPQPosFromProjQN(tk, q0 + 1)
  local far = r.MIDI_GetPPQPosFromProjQN(tk, q0 + 64)
  if math.abs(far - 64 * eff) > 0.01 then
    return eff, function(q)
      return r.MIDI_GetPPQPosFromProjQN(tk, q0 + q)
    end
  end
  eff = far / 64
  if math.abs(eff - floor(eff + 0.5)) < 1e-6 then
    eff = floor(eff + 0.5)
  end
  return eff
end
-- the loop that L made: Logic repeats the region as it is, from its beginning. Then the source has to keep its length
local function looped(it)
  local _, s = r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", false)
  local long = tonumber(s:match("^%S+ %S+ (%S+)"))
  return long and math.abs(long - r.GetMediaItemInfo_Value(it, "D_LENGTH")) < 1e-3 or false
end
-- the part of the source that the region shows, in its ticks; beyond its length: it is repeated
local function seen(tk)
  local it = r.GetMediaItemTake_Item(tk)
  local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
  local e = p + r.GetMediaItemInfo_Value(it, "D_LENGTH")
  return floor(r.MIDI_GetPPQPosFromProjTime(tk, p) + 0.5),
    floor(r.MIDI_GetPPQPosFromProjTime(tk, e) + 0.5)
end
-- is there silence behind the notes, because the region is longer and does not repeat them?
local function silent(tk, len)
  return r.GetMediaItemInfo_Value(r.GetMediaItemTake_Item(tk), "B_LOOPSRC") == 0
    and select(2, seen(tk)) > len + 1
end
E.silent = silent
local function cycle(P)
  return P.len * P.rate
end
E.cycle = cycle
-- what has to stand in the source of this region now: see E.make. phase: where its beginning lies in the pattern
-- stop: length of the source now, kept when the region is looped. least: other events reach that
-- far, they must not get lost
function E.window(tk, P, phase, lead, stop, all, least, silent)
  local eff, at = E.pace(tk)
  local need, loop = 1, false
  for _, x in ipairs(all or { tk }) do
    local _, b = seen(x)
    need = max(need, b)
    loop = loop or looped(r.GetMediaItemTake_Item(x))
  end
  local W = { phase = phase or 0, eff = eff, at = at, lead = lead or nil, loop = loop or nil }
  local fill = max(need, least or 1, 240) -- REAPER makes no shorter source
  if (loop or silent) and stop then
    W.len = stop
  elseif at then
    local n = 1
    while at(n * cycle(P) / 960) < fill - 0.5 do
      n = n + 1
    end
    W.len = floor(at(n * cycle(P) / 960) + 0.5)
  else
    local one = cycle(P) * eff / 960
    W.len = floor(max(1, math.ceil((W.phase + fill) / one - 1e-6)) * one + 0.5) - W.phase
  end
  local e = W.phase + (loop and W.len or min(need, W.len))
  W.stop = at and math.ceil(cycle(P) * W.len / max(1, at(cycle(P) / 960)))
    or max(1, floor(e * 960 / eff + 0.5))
  return W
end
local function same(l, k) -- two lists of notes
  if #l ~= #k then
    return false
  end
  for i, n in ipairs(l) do
    local x = k[i]
    if
      n.a ~= x.a
      or n.b ~= x.b
      or n.c ~= x.c
      or n.p ~= x.p
      or n.v ~= x.v
      or (n.f or 0) ~= (x.f or 0)
    then
      return false
    end
  end
  return true
end
local function part(l, s, len, lead) -- of a list of notes, as a split leaves it
  local o = {}
  for _, n in ipairs(l) do
    local a, b = n.a - s, min(n.b - s, len)
    if lead and a < 0 and b > 0 then
      a = 0
    end
    if a >= 0 and a < len then
      o[#o + 1] = { a = a, b = b, c = n.c, p = n.p, v = n.v, f = n.f }
    end
  end
  table.sort(o, function(x, y)
    if x.a ~= y.a then
      return x.a < y.a
    end
    if x.c ~= y.c then
      return x.c < y.c
    end
    if x.p ~= y.p then
      return x.p < y.p
    end
    return x.b < y.b
  end)
  return o
end
-- the notes as they were before the parameters of the inspector, out of the memory of reapertino_region_quantize.lua
local function unquantized(tk, count)
  local o = {}
  local s = ext(tk, QKEY)
  for p, c, a0, l0, v0 in s:gmatch("%-?%d+:(%d+):(%d+):%d+:%d+:(%-?%d+):(%d+):(%d+)") do
    a0, l0 = tonumber(a0), tonumber(l0)
    o[#o + 1] = { a = a0, b = a0 + l0, c = tonumber(c), p = tonumber(p), v = tonumber(v0) }
  end
  if #o ~= count then
    return nil
  end
  table.sort(o, function(x, y)
    if x.a ~= y.a then
      return x.a < y.a
    end
    if x.c ~= y.c then
      return x.c < y.c
    end
    return x.p < y.p
  end)
  return o
end
-- Does the region still hold what the pattern has written? -> state, phase, lead
--   "ok"       yes. Also a part of it after a split or a cut: phase says where in the pattern it begins now
--   "short"    yes, but the region has got longer than its notes, and REAPER does not repeat them
--   "stretch"  the region was stretched, its notes left the grid
--   "changed"  somebody has edited the notes
--   "new"      the pattern has not been written yet
function E.check(tk, P)
  local w = P.w
  if not w then
    return "new", 0
  end
  local notes, rest, stop = E.events(tk)
  if not notes then
    return "changed", w.phase, w.lead
  end
  local eff, at = E.pace(tk)
  local len = stop.t
  local auto = rest_sum(ours(P, rest))
  local fits = notes_sum(notes, len) .. auto == w.sum
  if not fits and (w.quant or settings(tk) ~= "") then
    local l = unquantized(tk, #notes)
    fits = l and notes_sum(l, len) .. auto == w.raw or false
    if not fits and settings(tk) == "" then
      fits = notes_sum(notes, len) .. auto == w.raw
    end
  end
  if fits then
    if not at and math.abs(eff - w.eff) > 1e-6 then
      return "stretch", w.phase, w.lead
    end
    return silent(tk, len) and "short" or "ok", w.phase, w.lead
  end
  -- a part of it?
  local W = {
    phase = w.phase,
    len = w.len,
    eff = w.eff,
    stop = w.stop,
    lead = w.lead,
    at = at and w.len ~= len and at or at,
  }
  local all, cc = E.make(P, W)
  local now, was = settings(tk), nil
  local mine = ours(P, rest)
  local function same_automation(s) -- a split may add a value at the edge
    local a, b = {}, {}
    for _, e in ipairs(cc) do
      if e.t - s > 0 and e.t - s < len - 1 then
        a[#a + 1] = { t = e.t - s, f = e.f, m = e.m }
      end
    end
    for _, e in ipairs(mine) do
      if e.t > 0 and e.t < len - 1 and e.t < w.len - s then
        b[#b + 1] = e
      end
    end
    return rest_sum(a) == rest_sum(b)
  end
  if now ~= "" then
    was = unquantized(tk, #notes)
  end
  local tried, short = {}, nil
  local function try(s)
    if tried[s] then
      return
    end
    tried[s] = true
    if not same_automation(s) then
      return
    end
    for i = 1, 2 do
      local l = part(all, s, len, i == 2)
      if same(l, notes) or was and same(l, was) then
        return i == 2
      end
    end
  end
  local list = {}
  if w.q0 then
    local d = floor((r.MIDI_GetProjQNFromPPQPos(tk, 0) - w.q0) * eff + 0.5)
    list = { d, d - 1, d + 1 }
  end
  list[#list + 1] = 0
  list[#list + 1] = w.len - len
  if notes[1] then
    for i, n in ipairs(all) do
      if i > 4000 or #list > 400 then
        break
      end
      if n.p == notes[1].p and n.c == notes[1].c then
        list[#list + 1] = n.a - notes[1].a
      end
    end
  end
  for _, s in ipairs(list) do
    if s >= min(0, w.len - len) - 1 and s <= max(0, w.len - len) + 1 then
      local lead = try(s)
      if lead ~= nil then
        local a, b = seen(tk)
        short = s < 0 and a < -s or len > w.len - s and w.len - s < b - 1 or silent(tk, len)
        if math.abs(eff - w.eff) > 1e-6 then
          return "stretch", w.phase + s, lead or nil
        end
        return short and "short" or "ok", w.phase + s, lead or nil
      end
    end
  end
  return "changed", w.phase, w.lead
end
-- a region that refers to a .mid file: REAPER neither undoes nor saves changes of its notes, so
-- they come into the project first. The take that counts then
local function own(tk)
  local s = r.GetMediaItemTake_Source(tk)
  while s and r.GetMediaSourceParent(s) do
    s = r.GetMediaSourceParent(s)
  end
  if not s or r.GetMediaSourceFileName(s) == "" then
    return tk
  end
  local it, n, was, now =
    r.GetMediaItemTake_Item(tk), r.GetMediaItemTakeInfo_Value(tk, "IP_TAKENUMBER"), {}, nil
  now = r.GetActiveTake(it)
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    was[#was + 1] = r.GetSelectedMediaItem(0, i)
  end
  -- convert active take to in-project MIDI
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(it, true)
  r.SetActiveTake(tk)
  r.Main_OnCommand(40684, 0)
  tk = r.GetTake(it, floor(n))
  if r.ValidatePtr2(0, now, "MediaItem_Take*") then
    r.SetActiveTake(now)
  end
  r.SetMediaItemSelected(it, false)
  for _, x in ipairs(was) do
    r.SetMediaItemSelected(x, true)
  end
  return tk
end
-- what E.write will do -> W, the other events, the pool, the end mark
local function plan(tk, P, phase, lead, still)
  local all = E.pool(tk)
  local _, rest, stop = E.events(tk, true)
  if not rest then
    return nil
  end
  local before = E.read(tk)
  local a, b, keep, least = owned(P), before and before.w and owned(before), {}, 1
  for _, e in ipairs(rest) do
    if not a(e.m) and not (b and b(e.m)) then
      keep[#keep + 1] = e
      least = max(least, e.t + 1)
    end
  end
  -- its left edge was pulled out: the pattern repeats to the left too
  phase = phase or 0
  if phase < 0 then
    local eff = E.pace(tk)
    local one = floor(cycle(P) * eff / 960 + 0.5)
    phase = phase % max(1, one)
  end
  local quiet = false
  if still then
    for _, x in ipairs(all) do
      quiet = quiet or silent(x, stop.t)
    end
  end
  return E.window(tk, P, phase, lead, stop.t, all, least, quiet), keep, all, stop
end
-- Writes the notes of the pattern into the region, and the pattern itself. Other events of the user
-- stay. The caller makes the undo step. -> true, the take
-- still: a silent part behind the notes stays silent, here and in pooled regions
function E.write(tk, P, phase, lead, still)
  tk = own(tk)
  local W, keep, all, stop = plan(tk, P, phase, lead, still)
  if not W then
    return false
  end
  local v
  W.quant = settings(tk)
  if W.quant ~= "" then
    v = {}
    for k, x in pairs(params().get(tk)) do
      v[k] = x
    end
  end
  for _, x in ipairs(all) do
    if ext(x, QKEY) ~= "" then
      ext(x, QKEY, "")
    end
  end
  local notes, auto = E.make(P, W)
  for _, e in ipairs(auto) do
    keep[#keep + 1] = e
  end
  table.sort(auto, function(x, y)
    if x.t ~= y.t then
      return x.t < y.t
    end
    return x.m < y.m
  end)
  if not put_events(tk, notes, keep, W.len, stop) then
    return false
  end
  W.raw = notes_sum(notes, W.len) .. rest_sum(auto)
  W.sum = W.raw
  -- the parameters of the inspector work on the new notes
  if v then
    params().set(tk, v)
    local now, others, e = E.events(tk)
    W.sum = notes_sum(now, e.t) .. rest_sum(ours(P, others))
  end
  if W.quant == "" then
    W.quant = nil
  end
  W.q0, W.at = r.MIDI_GetProjQNFromPPQPos(tk, 0), nil
  P.w = W
  local text = E.encode(P)
  for _, x in ipairs(all) do
    ext(x, KEY, text)
    local it = r.GetMediaItemTake_Item(x)
    -- what waits there belongs to older notes
    if W.loop then
      dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_loop_notes.lua").forget(
        it
      )
    end
  end
  return true, tk
end
-- a plain region from now on, its notes stay
function E.free(tk)
  for _, x in ipairs(E.pool(tk)) do
    ext(x, KEY, "")
  end
end
-- the notes as the parameters of the inspector have made them are the notes now
function E.bake(tk)
  for _, x in ipairs(E.pool(tk)) do
    if ext(x, QKEY) ~= "" then
      ext(x, QKEY, "")
    end
  end
end
-- events of the user that a pattern would replace: {[row] = how many}
function E.foreign(tk, P)
  local _, rest = E.events(tk, true)
  local before = E.read(tk)
  local old = before and before.w and owned(before)
  local o, n = {}, 0
  for _, row in ipairs(P.rows) do
    if row.kind ~= "note" then
      local is, k = owned({ rows = { row }, ch = P.ch }), 0
      for _, e in ipairs(rest or {}) do
        if is(e.m) and not (old and old(e.m)) then
          k = k + 1
        end
      end
      if k > 0 then
        o[row] = k
        n = n + k
      end
    end
  end
  return n, o
end
-- a new region with this pattern, one pattern long. It begins with the bar of the time t and ends
-- before the next region. -> region, or nil and why
function E.create(track, t, P, name)
  local _, bar = r.TimeMap2_timeToBeats(0, t + 1e-7)
  local a = r.TimeMap2_beatsToTime(0, 0, bar)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local it = r.GetTrackMediaItem(track, i)
    local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
    local e = p + r.GetMediaItemInfo_Value(it, "D_LENGTH")
    if p <= t + 1e-7 and e > t + 1e-7 then
      return nil, "There is already a region here"
    end
    if e <= t + 1e-7 then
      a = max(a, e)
    end
  end
  local q = r.TimeMap2_timeToQN(0, a)
  local b = r.TimeMap2_QNToTime(0, q + cycle(P) / 960)
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local p = r.GetMediaItemInfo_Value(r.GetTrackMediaItem(track, i), "D_POSITION")
    if p > a + 1e-7 then
      b = min(b, p)
    end
  end
  local it = r.CreateNewMIDIItemInProj(track, a, b, false)
  if not it then
    return nil, "REAPER could not make a region here"
  end
  -- pulled longer, REAPER repeats it even while the panel is closed
  local tk = r.GetActiveTake(it)
  r.SetMediaItemInfo_Value(it, "B_LOOPSRC", 1)
  r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", name or "Pattern", true)
  E.write(tk, P)
  return it, r.GetActiveTake(it)
end

-- from notes to a pattern
-- -----------------------------------------------------------------------------------------------------
-- rates to try, the longest first
local FIT = { 960, 640, 480, 320, 240, 160, 120, 80, 60 }
local STEPS = {}
for _, g in ipairs(E.LENGTHS) do
  for _, n in ipairs(g[2]) do
    STEPS[n] = true
  end
end
-- short ones only when nothing else holds the notes
for _, n in ipairs({ 1, 2, 3, 4, 5, 6, 7, 8, 9, 10 }) do
  STEPS[n] = true
end
local ALL = {}
for n in pairs(STEPS) do
  ALL[#ALL + 1] = n
end
table.sort(ALL)
-- one try: this rate, this number of steps. The notes of all passes have to be the same; the first pass counts
local function try_fit(notes, D, n, repeats, old)
  local P = E.new(n, D)
  P.seed = old and old.seed or P.seed
  P.ids = old and old.ids or 0
  local by, long = {}, n * D
  local lanes, order = {}, {}
  for _, x in ipairs(notes) do
    if x.a < long then
      local k = x.c << 7 | x.p
      if not lanes[k] then
        lanes[k] = {}
        order[#order + 1] = k
      end
      table.insert(lanes[k], x)
    end
  end
  for _, k in ipairs(order) do
    local row = E.add(P, "note", k & 127)
    if k >> 7 ~= 0 then
      row.ch = (k >> 7) + 1
    end
    local l, i = lanes[k], 1
    while i <= #l do
      local x = l[i]
      local step = floor(x.a / D + (repeats and 0 or 0.5))
      if step >= n then
        step = n - 1
      end
      local g = { x }
      while l[i + #g] and floor(l[i + #g].a / D) == step and repeats and #g < 16 do
        g[#g + 1] = l[i + #g]
      end
      local s = row.steps[step + 1]
      if not s then
        s = { on = true }
        row.steps[step + 1] = s
        if x.v ~= 100 then
          s.vel = x.v
        end
        if #g > 1 then
          s.rep = #g
          local e = g[#g].b - g[#g].a
          local gate = floor(e * #g * 100 / D + 0.5)
          if gate < 100 then
            s.gate = max(1, gate)
          end
          if g[#g].v ~= x.v then
            local a, b = x.v, g[#g].v
            if b < a then
              s.ramp = -floor((a - b) * 100 / a + 0.5)
            else
              s.vel = b ~= 100 and b or nil
              s.ramp = floor((b - a) * 100 / b + 0.5)
            end
            if s.ramp == 0 then
              s.ramp = nil
            end
          end
        else
          local off = floor((x.a - step * D) * 100 / D + 0.5)
          if off ~= 0 then
            s.off = max(-50, min(50, off))
          end
          -- longer than its step: tied with the free ones behind it
          local long_, last = x.b - x.a, step + 1
          local stop = l[i + 1] and floor(l[i + 1].a / D + 0.5) or n
          while long_ > (last - step) * D + D // 200 and last < min(n, stop) do
            row.steps[last] = row.steps[last] or {}
            row.steps[last].tie = true
            last = last + 1
          end
          local gate = max(1, min(100, floor(long_ * 100 / ((last - step) * D) + 0.5)))
          if gate ~= 100 then
            s.gate = gate
          end
        end
      end
      i = i + #g
    end
  end
  return P
end
-- notes as they are and as a pattern makes them, k: 960 / ticks in a quarter, reach: how far a note
-- may move. -> {exact, moved (by one tick or more, or another length or
-- velocity), lost, extra, far = the largest shift in ticks of 960, loud = the largest change of a velocity}
local function compare(notes, made, k, reach)
  local there, t = {}, { exact = 0, moved = 0, lost = 0, extra = 0, far = 0, loud = 0 }
  for _, m in ipairs(made) do
    local key = m.c << 7 | m.p
    there[key] = there[key] or {}
    table.insert(there[key], m)
  end
  for _, n in ipairs(notes) do
    local l, near, at = there[n.c << 7 | n.p] or {}, nil, nil
    for i, m in ipairs(l) do
      local d = math.abs(m.a - n.a) + (m.b == n.b and 0 or 0.3) + (m.v == n.v and 0 or 0.3)
      if not near or d < near then
        near, at = d, i
      end
    end
    if not at or math.abs(l[at].a - n.a) * k > reach then
      t.lost = t.lost + 1
    else
      local m = table.remove(l, at)
      if m.a == n.a and m.b == n.b and m.v == n.v then
        t.exact = t.exact + 1
      else
        t.moved = t.moved + 1
        t.far = max(t.far, math.abs(m.a - n.a) * k, math.abs(m.b - n.b) * k)
        t.loud = max(t.loud, math.abs(m.v - n.v))
      end
    end
  end
  for _, l in pairs(there) do
    t.extra = t.extra + #l
  end
  return t
end
-- Which pattern gives these notes? notes: {a, b, c, p, v}, len: length of the source, eff: ticks in
-- a quarter, old: a pattern whose rows keep their names and places
-- -> pattern, what compare() says. nil when there are no notes
function E.fit(notes, len, eff, old, drums)
  if #notes == 0 then
    return nil
  end
  local k, list = 960 / eff, {}
  for i, n in ipairs(notes) do
    list[i] = { a = n.a * k, b = n.b * k, c = n.c, p = n.p, v = n.v }
  end
  table.sort(list, function(x, y)
    return x.a < y.a
  end)
  local total, best, told, score = len * k, nil, nil, nil
  local function judge(P, cost)
    local t = compare(
      notes,
      E.make(P, { phase = 0, len = len, eff = eff, stop = floor(total + 0.5) }),
      k,
      P.rate / 2
    )
    local c = (t.lost + t.extra) * 1000 + t.moved * 20 + min(400, t.far) / 40 + cost
    if not score or c < score then
      best, told, score = P, t, c
    end
  end
  for i, D in ipairs(FIT) do
    if old and old.rate == D then
      i = 0
    end
    for _, n in ipairs(ALL) do
      local passes = total / (n * D)
      local whole = passes > 1 - 1e-6 and math.abs(passes - floor(passes + 0.5)) < 1e-6
      if whole or n * D >= total and (n * D - total < D or n >= 12) and n * D < total * 2 then
        -- longer than the source: a repeated region would shift
        local cost = i * 0.01
          + (D % 3 ~= 0 and 0.03 or 0)
          + (n < 12 and 0.4 + (12 - n) * 0.02 or n / 1000)
          + (whole and 0 or 0.5)
          - (old and old.rate == D and old.len == n and (whole and 1 or 0.02) or 0)
        if score and score <= cost then
          goto next
        end
        -- the passes are not alike
        if passes > 1.5 and n < 12 then
          local first = 0
          for _, x in ipairs(list) do
            if x.a < n * D - D / 2 then
              first = first + 1
            end
          end
          if math.abs(first * passes - #list) > passes then
            goto next
          end
        end
        for _, q in ipairs({ false, true }) do
          if not q or D >= 240 then
            local P, count, many = try_fit(list, D, n, q, old), 0, false
            for _, row in ipairs(P.rows) do
              for _, s in pairs(row.steps) do
                if s.rep then
                  count = count + 1
                  many = true
                end
                if s.off then
                  count = count + 1
                end
              end
            end
            if not q or many then
              judge(P, cost + min(5, count * 0.5))
            end
          end
        end
      end
      ::next::
    end
  end
  if not best then
    return nil
  end
  -- order and names: as they were, new rows by pitch, the highest on top, drums from the kick up
  local place, w = {}, nil
  local heard, solo, silent_ = old and E.audible(old) or {}, false, false
  if old then
    for i, row in ipairs(old.rows) do
      solo = solo or row.solo
      silent_ = silent_ or not heard[i]
    end
    best.slide, best.drums, best.mono = old.slide, old.drums, old.mono
  end
  for i, row in ipairs(old and old.rows or {}) do
    if row.kind == "note" and heard[i] then
      place[(row.ch or old.ch) << 7 | row.num] = place[(row.ch or old.ch) << 7 | row.num]
        or { i, row }
    end
  end
  local ids = {}
  for _, row in ipairs(best.rows) do
    w = place[(row.ch or 1) << 7 | row.num]
    row.o = w and w[1] or 1000 + (drums and row.num or -row.num)
    if w and not ids[w[2].id] then
      row.id, row.name, row.icon, row.color = w[2].id, w[2].name, w[2].icon, w[2].color
      ids[row.id] = true
    else
      best.ids = best.ids + 1
      row.id = best.ids
    end
    if solo and silent_ then
      row.solo = true
    end
  end
  table.sort(best.rows, function(x, y)
    return x.o < y.o
  end)
  for _, row in ipairs(best.rows) do
    row.o = nil
  end
  -- rows without notes, and those that write automation, stay. Those that are not heard keep their
  -- steps
  for i, row in ipairs(old and old.rows or {}) do
    if row.kind ~= "note" or not ids[row.id] then
      local q = copy(row)
      if row.kind == "note" and heard[i] then
        q.steps = {}
      end
      if old.rate ~= best.rate then
        q.rate = q.rate or old.rate
      end
      if old.mode ~= best.mode then
        q.mode = q.mode or old.mode
      end
      if old.ch ~= best.ch then
        q.ch = q.ch or old.ch
      end
      if old.len < best.len then
        q.b = q.b or old.len
      end
      table.insert(best.rows, min(i, #best.rows + 1), q)
    end
  end
  return best, told
end
-- what is heard of these notes: each round of a looped region, from its left edge to its right one
local function rounds(tk, notes, len)
  local a, b = seen(tk)
  local loop = r.GetMediaItemInfo_Value(r.GetMediaItemTake_Item(tk), "B_LOOPSRC") == 1
  local o = {}
  if loop and (b - a) // len * #notes > 6000 then
    return nil
  end
  for k = loop and a // len or 0, loop and (b - 1) // len or 0 do
    for _, n in ipairs(notes) do
      local s, e = n.a + k * len, min(n.b, len) + k * len
      if e > a and s < b then
        o[#o + 1] = { a = max(s, a), b = min(e, b), c = n.c, p = n.p, v = n.v }
      end
    end
  end
  return o
end
-- brings the rows of a pattern to other events with small changes of single steps. notes, auto: as
-- they are. -> what compare() says, how many controllers differ
local function adapt(P, W, notes, auto)
  local k = 960 / W.eff
  local function differ(key, is, made) -- -> in both, only there, only in the pattern
    local n, o, gone = {}, {}, {}
    for _, e in ipairs(is) do
      local q = key(e)
      n[q] = (n[q] or 0) + 1
    end
    for _, e in ipairs(made) do
      local q = key(e)
      if (n[q] or 0) > 0 then
        n[q] = n[q] - 1
      else
        gone[#gone + 1] = e
      end
    end
    for _, e in ipairs(is) do
      local q = key(e)
      if n[q] > 0 then
        n[q] = n[q] - 1
        o[#o + 1] = e
      end
    end
    return o, gone
  end
  local function note(n)
    return n.a << 32 | (n.b - n.a) << 11 | n.c << 7 | n.p, n.v
  end
  local function nkey(n)
    local a, v = note(n)
    return a .. "," .. v
  end
  local function akey(e)
    return e.t .. "," .. (e.f & 0xF0) .. e.m
  end
  local made, others = E.make(P, W)
  local heard, solo = E.audible(P), false
  for _, row in ipairs(P.rows) do
    solo = solo or row.solo
  end
  local more, gone = differ(nkey, notes, made)
  for _, n in ipairs(gone) do
    E.put(n.row, n.i, "on", false)
  end
  for _, n in ipairs(more) do
    local row
    for i, q in ipairs(P.rows) do
      if heard[i] and q.kind == "note" and q.num == n.p and E.ch(P, q) - 1 == n.c and not row then
        row = q
      end
    end
    if not row then
      for i, q in ipairs(P.rows) do
        if heard[i] and q.melodic and E.ch(P, q) - 1 == n.c and not row then
          local s = E.near(P, q, (n.a + W.phase) * k)
          if s and not E.get(q, s, "on") then
            row = q
          end
        end
      end
    end
    if not row then
      row = E.add(P, "note", n.p)
      heard[#P.rows] = true
      if n.c + 1 ~= P.ch then
        row.ch = n.c + 1
      end
      row.solo = solo or nil
    end
    local t = (n.a + W.phase) * k
    local i, from, to = E.near(P, row, t)
    if not i then
      return
    end
    E.put(row, i, "on", true)
    E.put(row, i, "vel", n.v)
    E.put(row, i, "gate", (n.b - n.a) * k * 100 / (to - from))
    E.put(row, i, "off", (t - from) * 100 / (to - from))
    E.put(row, i, "rep", nil)
    if row.melodic or row.num ~= n.p then
      E.put(row, i, "oct", 0)
      E.put(row, i, "note", n.p - row.num)
    end
  end
  more, gone = differ(akey, auto, others)
  for _, e in ipairs(gone) do
    E.put(e.row, e.i, "on", false)
  end
  for _, e in ipairs(more) do
    for i, q in ipairs(P.rows) do
      if heard[i] and q.kind ~= "note" and owned({ rows = { q }, ch = P.ch })(e.m) then
        local t = (e.t + W.phase) * k
        local s, from, to = E.near(P, q, t)
        local v = q.kind == "cc" and e.m:byte(3)
          or q.kind == "press" and e.m:byte(2)
          or 64 + floor(((e.m:byte(3) << 7 | e.m:byte(2)) - 8192) / 128)
        if s then
          E.put(q, s, "on", true)
          E.put(q, s, "val", v)
          E.put(q, s, "off", (t - from) * 100 / (to - from))
        end
        break
      end
    end
  end
  local now, now_auto = E.make(P, W)
  more, gone = differ(akey, auto, now_auto)
  return compare(notes, now, k, P.rate / 2), max(#more, #gone)
end
-- Settings that make other notes in other rounds, or notes that are not simply on their step: gone
-- when the steps are read from the notes
local function lively(P)
  if P.mode ~= "fwd" or P.swing ~= 50 or P.legato then
    return true
  end
  local heard = E.audible(P)
  for i, row in ipairs(P.rows) do
    if heard[i] and row.kind == "note" then
      if row.rate or row.mode or row.melodic or E.first(row) > 1 or E.last(P, row) < P.len then
        return true
      end
      for _, s in pairs(row.steps) do
        if s.on and (s.chance or s.cond) or s.skip or s.rate then
          return true
        end
      end
    end
  end
  return false
end
-- The pattern for what stands in a region now. old: the pattern it had, as much of it as possible
-- stays. -> pattern, what compare() says and {muted = notes, cc = controllers
-- that change, hidden = steps of the old pattern that this region does not reach, fixed = settings
-- of the old pattern are gone}, phase, lead. nil without notes
function E.from_region(tk, old, drums)
  local all, rest, stop = E.events(tk)
  if not all then
    return nil
  end
  local notes, muted = {}, 0
  for _, n in ipairs(all) do
    if n.f ~= 0 then
      muted = muted + 1
    else
      notes[#notes + 1] = n
    end
  end
  local eff, hidden = E.pace(tk), 0
  local mine = old and ours(old, rest) or {}
  if old and old.w and math.abs(old.w.eff - eff) < 1e-6 then
    local _, phase, lead = E.check(tk, old)
    local Q = copy(old)
    local on, heard, hears = 0, E.audible(old), {}
    for i, row in ipairs(old.rows) do
      if heard[i] and row.kind == "note" then
        for _, s in pairs(row.steps) do
          if s.on then
            on = on + 1
          end
        end
      end
    end
    for _, n in
      ipairs(
        (E.make(old, { phase = phase, len = stop.t, eff = eff, stop = old.w.stop, lead = lead }))
      )
    do
      local x = n.row.id .. ":" .. n.i
      if not hears[x] then
        hears[x] = true
        on = on - 1
      end
    end
    hidden = on
    local t, cc = adapt(
      Q,
      { phase = phase, len = stop.t, eff = eff, stop = old.w.stop, lead = lead },
      notes,
      mine
    )
    if t and cc == 0 and t.lost + t.extra == 0 and t.loud == 0 and t.far <= 5 then
      t.muted, t.cc = muted, 0
      return Q, t, phase, lead
    end
  end
  local Q, t = E.fit(notes, stop.t, eff, old, drums)
  if not Q then
    return nil
  end
  t.muted, t.cc, t.fixed = muted, 0, old and lively(old) or false
  t.hidden = hidden
  local W = plan(tk, Q, 0, nil, true)
  if old then
    local u
    u, t.cc = adapt(
      Q,
      { phase = 0, len = stop.t, eff = eff, stop = W.stop },
      E.make(Q, { phase = 0, len = stop.t, eff = eff, stop = W.stop }),
      mine
    )
  end
  local before, after = rounds(tk, notes, stop.t), rounds(tk, E.make(Q, W), W.len)
  if before and after then
    local u = compare(before, after, 960 / eff, Q.rate / 2)
    t.lost, t.extra = max(t.lost, u.lost), max(t.extra, u.extra)
    if t.moved == 0 then
      t.moved, t.far, t.loud = u.moved, u.far, u.loud
    end
  end
  return Q, t, 0
end
return E
