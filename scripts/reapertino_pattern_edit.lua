-- What the step sequencer does to a pattern: values of steps, rows, pages, copying, chance rolls,
-- the user's own patterns. No window and no region here:
-- everything works on the table of reapertino_pattern.lua, so a test can check it without a mouse.
-- Functions return true when something is new.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
return function(E)
  local X = {}
  local floor, max, min = math.floor, math.max, math.min
  -- edit modes: name, title, also for automation rows, title there
  X.MODES = {
    { "on", "On/Off", true },
    { "vel", "Velocity", true, "Value" },
    { "gate", "Gate" },
    { "tie", "Tie", true },
    { "note", "Note" },
    { "oct", "Octave" },
    { "loop", "Loop", true },
    { "rep", "Repeat" },
    { "chance", "Chance", true },
    { "off", "Offset", true },
    { "rate", "Step Rate", true },
    { "skip", "Skip", true },
  }
  X.MODE = {}
  for _, m in ipairs(X.MODES) do
    X.MODE[m[1]] = m
  end
  X.SWITCH = { on = true, tie = true, skip = true } -- two states, no value
  -- opened first under a row
  X.SUBS = { note = { "vel", "gate", "note", "rep" }, auto = { "vel", "chance", "off" } }
  local AXIS = {}
  for _, q in ipairs(E.RATES) do
    AXIS[#AXIS + 1] = q[2]
  end
  table.sort(AXIS, function(a, b)
    return a > b
  end)
  X.AXIS = AXIS
  local PLACE = {}
  for i, t in ipairs(AXIS) do
    PLACE[t] = i
  end
  function X.fits(row, mode)
    return row.kind == "note" or X.MODE[mode][3] or false
  end
  function X.title(row, mode)
    local m = X.MODE[mode]
    return row and row.kind ~= "note" and m[4] or m[2]
  end
  local function field(row, mode)
    return mode == "vel" and row.kind ~= "note" and "val" or mode
  end
  X.field = field
  -- values: a number for every mode, 0 or 1 for switches, the place in AXIS for a step rate
  function X.get(P, row, mode, i)
    if X.SWITCH[mode] then
      return E.get(row, i, mode) and 1 or 0
    end
    if mode == "rate" then
      return PLACE[E.get(row, i, "rate") or E.rate(P, row)]
    end
    return E.get(row, i, field(row, mode))
  end
  function X.range(row, mode)
    if X.SWITCH[mode] then
      return 0, 1
    elseif mode == "rate" then
      return 1, #AXIS
    end
    local f = E.F[field(row, mode)]
    if mode == "note" then
      return max(-24, -row.num), min(24, 127 - row.num)
    end
    if mode == "oct" then
      return max(-4, -(row.num // 12)), min(4, (127 - row.num) // 12)
    end
    return f.low, f.high
  end
  function X.set(P, row, mode, i, v)
    local a, b = X.range(row, mode)
    v = max(a, min(b, floor(v + 0.5)))
    if X.SWITCH[mode] then
      return E.put(row, i, mode, v == 1)
    end
    if mode == "rate" then
      local t = AXIS[v]
      return E.put(row, i, "rate", t ~= E.rate(P, row) and t or nil)
    end
    local new = E.put(row, i, field(row, mode), v)
    if new and (mode == "note" or mode == "oct") and v ~= 0 then
      row.melodic = true
    end
    return new
  end
  function X.pitch(row, i)
    local p = row.num + E.get(row, i, "note") + 12 * E.get(row, i, "oct")
    while p > 127 do
      p = p - 12
    end
    while p < 0 do
      p = p + 12
    end
    return p
  end
  function X.show(P, row, mode, i) -- as it is written on a step
    if mode == "rate" then
      return E.RATE_NAME[E.get(row, i, "rate") or E.rate(P, row)]
    end
    if mode == "note" then
      return E.pitch_name(X.pitch(row, i))
    end
    local v = X.get(P, row, mode, i)
    if mode == "off" or mode == "oct" then
      return v > 0 and "+" .. v or tostring(v)
    end
    return tostring(v)
  end
  function X.unit(mode)
    return (mode == "gate" or mode == "chance" or mode == "off") and "%" or ""
  end
  -- the first step of the long step that i belongs to, its last one
  function X.group(P, row, i)
    local a, b = i, i
    while a > 1 and row.steps[a - 1] and row.steps[a - 1].tie and a ~= E.first(row) do
      a = a - 1
    end
    while b < P.len and row.steps[b] and row.steps[b].tie and b ~= E.last(P, row) do
      b = b + 1
    end
    return a, b
  end
  -- all steps of a row, in the loop: the buttons of the headers
  -- -----------------------------------------------------------------------------
  -- one more or less for each. Switches: all on or all off
  function X.bump(P, row, mode, by)
    if not X.fits(row, mode) then
      return false
    end
    if mode == "loop" then
      return X.loop(P, row, nil, E.last(P, row) + by)
    end
    local new = false
    local a, b = E.first(row), E.last(P, row)
    if mode == "tie" then
      for i = a, b - 1 do
        if E.put(row, i, "tie", by > 0) then
          new = true
        end
      end
      return new
    end
    for i = a, b do
      if X.SWITCH[mode] then
        if E.put(row, i, mode, by > 0) then
          new = true
        end
      else
        local v = X.get(P, row, mode, i)
        if X.set(P, row, mode, i, v + by) then
          new = true
        end
      end
    end
    return new
  end
  -- a drag: all from where they were at its beginning. starts: {[i] = value}
  function X.shift(P, row, starts, mode, by)
    local new = false
    for i, v in pairs(starts) do
      if X.set(P, row, mode, i, v + by) then
        new = true
      end
    end
    return new
  end
  function X.clear(P, row, mode) -- mode nil: everything
    if not mode then
      if next(row.steps) then
        row.steps = {}
        return true
      end
      return false
    end
    if mode == "loop" then
      if row.a or row.b then
        row.a, row.b = nil, nil
        return true
      end
      return false
    end
    if not X.fits(row, mode) then
      return false
    end
    local new = false
    for i in pairs(E.copy(row.steps)) do
      if E.put(row, i, field(row, mode), nil) then
        new = true
      end
    end
    return new
  end
  function X.dirty(P, row, mode) -- is there something to clear?
    if mode == "loop" then
      return row.a ~= nil or row.b ~= nil
    end
    local k = field(row, mode)
    for _, s in pairs(row.steps) do
      if s[k] then
        return true
      end
    end
    return false
  end
  function X.rotate(P, row, by, mode) -- in the loop; mode nil: whole steps
    if mode == "tie" or mode == "loop" then
      return false
    end
    local a, b = E.first(row), E.last(P, row)
    local n = b - a + 1
    if n < 2 then
      return false
    end
    local was, k = E.copy(row.steps), mode and field(row, mode)
    local new = false
    for i = a, b do
      local s = was[a + (i - a - by) % n]
      if not k then
        if (s and true) ~= (was[i] and true) or s then
          new = true
        end
        row.steps[i] = s and E.copy(s) or nil
      elseif E.put(row, i, k, s and s[k] or nil) then
        new = true
      end
    end
    return new
  end
  -- what the dice do, for each edit mode: how = "chance" (on or off), "range" (between two values)
  -- or "near" (around the value it has, in percent of it)
  X.dice = {}
  for _, m in ipairs(X.MODES) do
    local s = X.SWITCH[m[1]]
    X.dice[m[1]] =
      { how = s and "chance" or "range", chance = m[1] == "on" and 50 or 25, near = 25 }
  end
  local LIMITS = {
    vel = { 40, 127 },
    gate = { 25, 100 },
    note = { -12, 12 },
    oct = { -1, 1 },
    rep = { 1, 4 },
    chance = { 25, 100 },
    off = { -25, 25 },
    rate = { PLACE[480], PLACE[120] },
  }
  for k, q in pairs(LIMITS) do
    X.dice[k].low, X.dice[k].high = q[1], q[2]
  end
  function X.random(P, row, mode, only, rnd) -- only: {[i] = true}
    rnd = rnd or math.random
    if not X.fits(row, mode) then
      return false
    end
    local d, new, a, b = X.dice[mode], false, E.first(row), E.last(P, row)
    if mode == "loop" then
      local x, y = rnd(1, P.len), rnd(1, P.len)
      return X.loop(P, row, min(x, y), max(x, y))
    end
    for i = only and 1 or a, only and P.len or b do
      if not only or only[i] then
        if X.SWITCH[mode] then
          if not (mode == "tie" and i == b) and E.put(row, i, mode, rnd(1, 100) <= d.chance) then
            new = true
          end
        else
          local v = X.get(P, row, mode, i)
          local low, high = X.range(row, mode)
          if d.how == "near" then
            local w = max(1, floor((mode == "vel" and v or high - low) * d.near / 100 + 0.5))
            v = rnd(max(low, v - w), min(high, v + w))
          else
            local x, y = max(low, min(high, d.low)), max(low, min(high, d.high))
            v = rnd(min(x, y), max(x, y))
          end
          if X.set(P, row, mode, i, v) then
            new = true
          end
        end
      end
    end
    return new
  end
  -- the steps of this row silence those of the other rows of notes
  function X.mono(P, row)
    if row.kind == "note" then
      for i, s in pairs(row.steps) do
        if s.on then
          for _, q in ipairs(P.rows) do
            if q ~= row and q.kind == "note" then
              E.put(q, i, "on", false)
            end
          end
        end
      end
    end
  end
  function X.loop(P, row, a, b) -- the steps that a row plays
    a, b = max(1, min(P.len, a or E.first(row))), max(1, min(P.len, b or E.last(P, row)))
    if a > b then
      a, b = b, a
    end
    local x, y = a > 1 and a or nil, b < P.len and b or nil
    if row.a == x and row.b == y then
      return false
    end
    row.a, row.b = x, y
    return true
  end
  -- a click moves the closer end
  function X.loop_near(P, row, i)
    local a, b = E.first(row), E.last(P, row)
    if math.abs(i - a) < math.abs(i - b) then
      return X.loop(P, row, i, b)
    end
    return X.loop(P, row, a, i)
  end
  -- the pattern
  -- --------------------------------------------------------------------------------------------------------------------------------
  -- longer: its steps come again, unless something waits there from before
  function X.length(P, n)
    if n == P.len or n < 1 or n > 64 then
      return false
    end
    local old, waits = P.len, false
    for _, row in ipairs(P.rows) do
      for i in pairs(row.steps) do
        if i > old then
          waits = true
        end
      end
    end
    P.len = n
    for _, row in ipairs(P.rows) do
      if n > old and not waits then
        for i = old + 1, n do
          local s = row.steps[(i - 1) % old + 1]
          row.steps[i] = s and E.copy(s) or nil
        end
      end
      if row.b and row.b >= n then
        row.b = nil
      end
      if row.a and row.a > n then
        row.a = nil
      end
    end
    return true
  end
  -- rows of notes, false when one of them would leave the keyboard
  function X.transpose(P, rows, by)
    local any = false
    for _, row in ipairs(rows) do
      if row.kind == "note" then
        if row.num + by < 0 or row.num + by > 127 then
          return false
        end
        any = true
      end
    end
    for _, row in ipairs(rows) do
      if row.kind == "note" then
        row.num, row.name, row.icon = row.num + by, nil, nil
      end
    end
    return any
  end
  function X.unused(P)
    local o = {}
    for i, row in ipairs(P.rows) do
      local on = false
      for _, s in pairs(row.steps) do
        on = on or s.on
      end
      if not on then
        o[#o + 1] = i
      end
    end
    return o
  end
  function X.find(P, id)
    for i, row in ipairs(P.rows) do
      if row.id == id then
        return i, row
      end
    end
  end
  function X.remove(P, ids)
    local new = false
    for i = #P.rows, 1, -1 do
      if ids[P.rows[i].id] then
        table.remove(P.rows, i)
        new = true
      end
    end
    return new
  end
  function X.move(P, from, to)
    if from == to or not P.rows[from] or to < 1 or to > #P.rows then
      return false
    end
    table.insert(P.rows, to, table.remove(P.rows, from))
    return true
  end
  function X.sort(P, how) -- "up", "down": by pitch; "name"
    local was = {}
    for i, row in ipairs(P.rows) do
      was[i] = row
      row.o = i
    end
    table.sort(P.rows, function(x, y)
      if (x.kind == "note") ~= (y.kind == "note") then
        return x.kind == "note"
      end
      if how == "name" then
        local a, b = (X.name(P, x)):lower(), (X.name(P, y)):lower()
        if a ~= b then
          return a < b
        end
      elseif x.num ~= y.num then
        if how == "up" then
          return x.num < y.num
        end
        return x.num > y.num
      end
      return x.o < y.o
    end)
    local new = false
    for i, row in ipairs(P.rows) do
      row.o = nil
      if was[i] ~= row then
        new = true
      end
    end
    return new
  end
  -- names. names: function(pitch, channel) -> name that the track gives to this note, or nil
  function X.name(P, row, names)
    if row.name and row.name ~= "" then
      return row.name
    end
    if row.kind == "cc" then
      return E.CCS[row.num] or "CC " .. row.num
    elseif row.kind == "bend" then
      return "Pitch Bend"
    elseif row.kind == "press" then
      return "Channel Pressure"
    end
    if row.melodic then
      return "Melodic: " .. E.pitch_name(row.num)
    end
    return X.note(P, row.num, names, E.ch(P, row) - 1)
  end
  function X.note(P, p, names, ch)
    local n = names and names(p, ch or 0)
    return n or P.drums and E.DRUMS[p] or E.pitch_name(p)
  end
  function X.taken(P)
    local o = {}
    for _, row in ipairs(P.rows) do
      o[row.kind == "note" and row.num or row.kind .. (row.kind == "cc" and row.num or "")] = row
    end
    return o
  end
  function X.next_note(P, p) -- the next one that has no row yet
    local t = X.taken(P)
    for i = p + 1, 127 do
      if not t[i] and (not P.drums or E.DRUMS[i]) then
        return i
      end
    end
    for i = p - 1, 0, -1 do
      if not t[i] and (not P.drums or E.DRUMS[i]) then
        return i
      end
    end
  end
  -- copying
  -- ------------------------------------------------------------------------------------------------------------------------------------
  function X.cut_steps(P, r1, r2, i1, i2) -- a block of steps, without its place
    local o = { steps = {}, note = {}, w = i2 - i1 + 1, h = r2 - r1 + 1 }
    for k = r1, r2 do
      local row = P.rows[k]
      o.note[k - r1 + 1] = row.kind == "note"
      o.steps[k - r1 + 1] = {}
      for i = i1, i2 do
        o.steps[k - r1 + 1][i - i1 + 1] = E.copy(row.steps[i]) or false
      end
    end
    return o
  end
  function X.paste_steps(P, b, r1, i1)
    local new = false
    for k = 1, b.h do
      local row = P.rows[r1 + k - 1]
      if row and (row.kind == "note") == b.note[k] then
        for i = 1, b.w do
          local at = i1 + i - 1
          if at <= P.len then
            -- without a rate of its own a step takes the one of its place
            local s, was = b.steps[k][i] and E.copy(b.steps[k][i]) or nil, row.steps[at]
            if s and not s.rate and was then
              s.rate = was.rate
            end
            row.steps[at] = s
            if s or was then
              new = true
            end
            if s and (s.note or s.oct) then
              row.melodic = true
            end
          end
        end
      end
    end
    return new
  end
  local SETTINGS = { "rate", "mode", "a", "b", "ch", "slide" }
  function X.paste_row(P, row, from, only) -- only: its settings, not its steps
    if (row.kind == "note") ~= (from.kind == "note") then
      return false
    end
    for _, k in ipairs(SETTINGS) do
      row[k] = from[k]
    end
    if row.b and row.b >= P.len then
      row.b = nil
    end
    if row.a and row.a > P.len then
      row.a = nil
    end
    if only then
      return true
    end
    row.steps = E.copy(from.steps)
    if from.melodic then
      row.melodic = true
    elseif not row.melodic then
      for i in pairs(E.copy(row.steps)) do
        E.put(row, i, "note", 0)
        E.put(row, i, "oct", 0)
      end
    end
    return true
  end
  function X.new_row(P, from, at)
    P.ids = P.ids + 1
    local row = E.copy(from)
    row.id = P.ids
    if row.b and row.b >= P.len then
      row.b = nil
    end
    table.insert(P.rows, at or #P.rows + 1, row)
    return row
  end
  function X.duplicate(P, k) -- on the next note
    local row = P.rows[k]
    local q = X.new_row(P, row, k + 1)
    q.name, q.icon, q.color = nil, nil, nil
    if row.kind == "note" then
      local p = X.next_note(P, row.num)
      if not p then
        table.remove(P.rows, k + 1)
        return nil
      end
      q.num = p
    elseif row.kind == "cc" then
      local t = X.taken(P)
      local n = row.num
      repeat
        n = n % 119 + 1
      until not t["cc" .. n] or n == row.num
      q.num = n
    else
      table.remove(P.rows, k + 1)
      return nil
    end
    return q
  end
  function X.clear_steps(P, r1, r2, i1, i2)
    local new = false
    for k = r1, r2 do
      for i = i1, i2 do
        if P.rows[k].steps[i] then
          P.rows[k].steps[i] = nil
          new = true
        end
      end
    end
    return new
  end
  -- the user's own patterns
  -- ----------------------------------------------------------------------------------------------------------------------
  -- Data/ReaPertino/patterns.tsv, one in a line: "pattern" or "template", name, text. Written into
  -- a new file first, so a crash never leaves half of it
  local FILE = r.GetResourcePath() .. "/Data/ReaPertino/patterns.tsv"
  X.FILE = FILE
  -- every line, also those this program cannot read: a newer one may have written them
  local function lines()
    local o, f = {}, io.open(FILE, "rb")
    if not f then
      return o
    end
    for l in f:lines() do
      local kind, name, text = l:match("^(%a+)\t([^\t]+)\t([^\r]+)")
      o[#o + 1] = { line = l }
      if (kind == "pattern" or kind == "template") and E.decode(text) then
        o[#o].kind, o[#o].name, o[#o].text = kind, name, text
      end
    end
    f:close()
    return o
  end
  function X.load_all()
    local o = {}
    for _, q in ipairs(lines()) do
      if q.kind then
        o[#o + 1] = q
      end
    end
    table.sort(o, function(a, b)
      if a.kind ~= b.kind then
        return a.kind < b.kind
      end
      local x, y = a.name:lower(), b.name:lower()
      if x ~= y then
        return x < y
      end
      return a.name < b.name
    end)
    return o
  end
  local function write(l)
    r.RecursiveCreateDirectory(r.GetResourcePath() .. "/Data/ReaPertino", 0)
    local f, why = io.open(FILE .. ".tmp", "wb")
    if not f then
      return false, why
    end
    local ok = true
    for _, q in ipairs(l) do
      ok = ok and f:write(q.line or q.kind .. "\t" .. q.name .. "\t" .. q.text, "\n")
    end
    ok = f:close() and ok
    if not ok then
      os.remove(FILE .. ".tmp")
      return false, "the disk may be full"
    end
    return os.rename(FILE .. ".tmp", FILE)
  end
  function X.clean(name)
    name = name:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", "")
    return name ~= "" and name or nil
  end
  function X.save(kind, name, P) -- replaces one of the same name
    name = X.clean(name)
    if not name then
      return false, "it needs a name"
    end
    local Q = E.copy(P)
    Q.w = nil
    if kind == "template" then
      for _, row in ipairs(Q.rows) do
        row.steps = {}
      end
    end
    local l, o = lines(), {}
    for _, q in ipairs(l) do
      if q.kind ~= kind or q.name ~= name then
        o[#o + 1] = q
      end
    end
    o[#o + 1] = { kind = kind, name = name, text = E.encode(Q, true) }
    return write(o)
  end
  function X.delete(kind, name)
    local o = {}
    for _, q in ipairs(lines()) do
      if q.kind ~= kind or q.name ~= name then
        o[#o + 1] = q
      end
    end
    return write(o)
  end
  -- a pattern as a .mid file: what the preview plays
  -- --------------------------------------------------------------------------------------------------
  function X.midi(notes, others, len, bpm) -- 960 ticks in a quarter
    local function var(n)
      local o = string.char(n & 127)
      n = n >> 7
      while n > 0 do
        o = string.char(n & 127 | 128) .. o
        n = n >> 7
      end
      return o
    end
    local l = {}
    for i, e in ipairs(others or {}) do
      l[#l + 1] = { e.t, 1, i, e.m }
    end
    for i, n in ipairs(notes) do
      l[#l + 1] = { n.a, 2, i, string.char(0x90 | n.c, n.p, n.v) }
      l[#l + 1] = { n.b, 0, i, string.char(0x80 | n.c, n.p, 0) }
    end
    table.sort(l, function(x, y)
      for k = 1, 3 do
        if x[k] ~= y[k] then
          return x[k] < y[k]
        end
      end
      return false
    end)
    local o, t =
      { "\0\255\81\3" .. string.pack(">I3", max(1, min(0xFFFFFF, floor(60000000 / bpm + 0.5)))) }, 0
    for _, e in ipairs(l) do
      o[#o + 1] = var(e[1] - t) .. e[4]
      t = e[1]
    end
    o[#o + 1] = var(max(0, len - t)) .. "\255\47\0"
    local s = table.concat(o)
    return "MThd" .. string.pack(">I4I2I2I2", 6, 0, 1, 960) .. "MTrk" .. string.pack(">I4", #s) .. s
  end
  -- what a conversion does to the notes, in words. -> text, true when nothing is lost
  function X.report(t, foreign)
    local o = {}
    local function add(n, one, many)
      if n > 0 then
        o[#o + 1] = n == 1 and one or many:format(n)
      end
    end
    add(t.lost, "1 note does not fit and is lost", "%d notes do not fit and are lost")
    add(t.extra, "1 note is added", "%d notes are added")
    add(
      t.moved,
      ("1 note changes a little (up to %d ticks)"):format(floor(t.far + 0.5)),
      "%d notes change a little (up to " .. floor(t.far + 0.5) .. " ticks)"
    )
    add(foreign or 0, "1 controller event is replaced", "%d controller events are replaced")
    add(t.muted or 0, "1 muted note is left out", "%d muted notes are left out")
    add(t.cc or 0, "1 controller event changes", "%d controller events change")
    add(
      t.hidden or 0,
      "1 step that is not heard here is removed",
      "%d steps that are not heard here are removed"
    )
    if t.fixed then
      o[#o + 1] = "swing, chance, loops and the like become plain steps"
    end
    if #o == 0 then
      return t.exact == 1 and "1 note fits exactly." or t.exact .. " notes fit exactly.", true
    end
    -- 5 ticks are 3 ms: nobody hears that
    return (t.exact > 0 and t.exact .. " fit exactly. " or "") .. table.concat(o, ", ") .. ".",
      #o == 1 and t.moved > 0 and t.far <= 5 and (t.loud or 0) == 0
  end
  return X
end
