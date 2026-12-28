-- Quantize, delay, velocity offset, dynamics and gate time as settings of the region, as in Logic's
-- inspector: the notes change, but the region remembers how they
-- were played, so another value starts from there again and "Off" brings the original back. REAPER
-- only knows these changes for good.
--
-- The memory is a text of the take (P_EXT:reapertino_quantize):
-- "6;grid;swing;strength;delay;velocity;dynamics;gate;range;start of the source in quarter
-- notes;its length;"
-- and then, for every note, "place:pitch:channel:velocity:length:place played:length
-- played:velocity played". Start and length tell which part of the notes is left
-- after a split. A note that somebody has moved or added since then is not in that list: its place
-- counts as played, and delay, velocity and length as what these
-- settings have made of it, so the next change does not add them once more. One that was only
-- transposed is found by its place. Older texts begin with 5 and have no velocity, dynamics, gate
-- and range, those with 4 also no start and length.
-- REAPER ends all sounding notes of a pitch at the first note end, so notes of one pitch must not
-- overlap on the grid: the first one ends where the second begins,
-- and those that begin together end together.
--
-- The notes are read and written as one stream of events (MIDI_GetAllEvts): moving them one by one
-- mixes up notes of the same pitch, and it is slow.
--   grid      length of one step in quarter notes, 0 = off
--   swing     50 (even) to 75: place of every second step, in percent of two steps
--   strength  0 to 100 percent of the way to the grid
--   delay     ticks (960 for a quarter), later or earlier
--   velocity  -127 to 127, added
--   dynamics  percent of the distance to velocity 64: below 100 loud and soft come together, 0 makes all the same
--   gate      percent of the length
--   range     ticks. Above 0: notes that are as near to the grid as this stay where they are; below 0: only these move
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local Q = {}
local KEY = "P_EXT:reapertino_quantize"
Q.GRIDS = {
  { "Off", 0 },
  { "1/1 Note", 4 },
  { "1/2 Note", 2 },
  { "1/4 Note", 1 },
  { "1/8 Note", 0.5 },
  { "1/16 Note", 0.25 },
  { "1/32 Note", 0.125 },
  { "1/64 Note", 0.0625 },
  { "1/4 Triplet (1/6)", 2 / 3 },
  { "1/8 Triplet (1/12)", 1 / 3 },
  { "1/16 Triplet (1/24)", 1 / 6 },
  { "1/32 Triplet (1/48)", 1 / 12 },
}
function Q.name(grid)
  for _, g in ipairs(Q.GRIDS) do
    if math.abs(g[2] - grid) < 1e-6 then
      return g[1]
    end
  end
  return string.format("%.3g", grid)
end
local FIELDS = { "grid", "swing", "strength", "delay", "velocity", "dynamics", "gate", "range" }
Q.NORMAL = {
  grid = 0,
  swing = 50,
  strength = 100,
  delay = 0,
  velocity = 0,
  dynamics = 100,
  gate = 100,
  range = 0,
}
local function as_text(v)
  local o = {}
  for i, k in ipairs(FIELDS) do
    o[i] = string.format(i == 1 and "%.8g" or "%g", v[k])
  end
  return table.concat(o, ";")
end
local function read(tk)
  local _, s = r.GetSetMediaItemTakeInfo_String(tk, KEY, "", false)
  if s:sub(1, 2) == "6;" then
    local v, at = {}, 3
    for _, k in ipairs(FIELDS) do
      local x, e = s:match("^(-?[%d.eE+-]+);()", at)
      v[k] = tonumber(x) or Q.NORMAL[k]
      at = e or #s + 1
    end
    return v, s:sub(at), true
  end
  local kind, g, w, a, d, rest = s:match("^([45]);([%d.eE+-]+);([%d.]+);([%d.]+);(-?[%d.]+);(.*)$")
  local v = {}
  for k, x in pairs(Q.NORMAL) do
    v[k] = x
  end
  if not g then
    return v, ""
  end
  v.grid, v.swing, v.strength, v.delay =
    tonumber(g) or 0, tonumber(w) or 50, tonumber(a) or 100, tonumber(d) or 0
  return v, rest, kind == "5"
end
-- The panel asks for the same values many times while it draws once, and the text is long.
-- Q.hold(true) keeps what was read until Q.hold(false), so for one
-- drawing only: nothing else can run in between, and undo, another project or another script are
-- always seen the next time.
local held
function Q.hold(on)
  held = on and {} or nil
end
function Q.get(tk)
  if not held then
    return (read(tk))
  end
  local v = held[tk]
  if not v then
    v = read(tk)
    held[tk] = v
  end
  return v
end
local function louder(x, v)
  return math.max(1, math.min(127, math.floor(64 + (x - 64) * v.dynamics / 100 + 0.5) + v.velocity))
end
-- what a note that was changed by hand would have been without these settings
local function played(x, v)
  if v.dynamics > 0 then
    x = 64 + (x - v.velocity - 64) * 100 / v.dynamics
  end
  return math.max(1, math.min(127, math.floor(x + 0.5)))
end
-- the nearest step, in quarter notes, counted from the bar
local function grid_place(q, v)
  local _, bar, stop = r.TimeMap_QNToMeasures(0, q + 1e-6)
  local g = v.grid
  local n = math.floor((q - bar) / g)
  local best, dist
  for i = math.max(0, n - 1), n + 2 do
    local p = bar + i * g
    if i % 2 == 1 then
      p = p + (v.swing - 50) / 50 * g
    end
    -- bars that the grid does not divide: the next bar line counts
    if stop and p > stop then
      p = stop
    end
    local d = math.abs(p - q)
    if not dist or d < dist - 1e-9 then
      best, dist = p, d
    end
  end
  return best
end
-- all events of a take: notes = {a (start), b (end), c, p, on (message), off, fa, fb (flags), extra
-- (its notation text)}, others = {t, data (one event, or a CC with its
-- curve)}, stop = the end mark {t, data}
local function events(tk)
  local ok, s = r.MIDI_GetAllEvts(tk, "")
  if not ok then
    return nil
  end
  local notes, others, waiting, t, at, last = {}, {}, {}, 0, 1, nil
  while at <= #s do
    local d, f, m, nxt = string.unpack("<i4Bs4", s, at)
    t = t + d
    local kind, c = #m == 3 and m:byte(1) >> 4 or 0, #m > 0 and m:byte(1) & 15 or 0
    if kind == 9 and m:byte(3) > 0 then
      local n = { a = t, c = c, p = m:byte(2), on = m, fa = f, extra = {} }
      notes[#notes + 1] = n
      local k = c << 7 | n.p
      waiting[k] = waiting[k] or {}
      table.insert(waiting[k], n)
    elseif
      (kind == 8 or kind == 9)
      and waiting[c << 7 | m:byte(2)]
      and #waiting[c << 7 | m:byte(2)] > 0
    then
      -- as REAPER reads it: the first end counts for all of this pitch. It has to be muted and
      -- selected as its note is, or REAPER does not take it for its end
      for _, n in ipairs(waiting[c << 7 | m:byte(2)]) do
        n.b, n.off, n.fb = t, m, n.fa
      end
      waiting[c << 7 | m:byte(2)] = {}
    -- an end without a beginning: nothing hears it, and it could cut a note that moves
    elseif kind == 8 or kind == 9 then
    else
      -- notation: belongs to the note that begins here
      local nc, np = m:match("^\255\15NOTE (%d+) (%d+) ")
      local owner
      if nc then
        for i = #notes, 1, -1 do
          local n = notes[i]
          if n.a ~= t then
            break
          end
          if n.c == tonumber(nc) and n.p == tonumber(np) then
            owner = n
            break
          end
        end
      end
      if owner then
        table.insert(owner.extra, { f, m })
      elseif last and m:sub(1, 5) == "CCBZ " and last.t == t then
        last.data = last.data .. string.pack("<i4Bs4", 0, f, m)
      else
        last = { t = t, f = f, m = m, data = "" }
        others[#others + 1] = last
      end
    end
    at = nxt
  end
  -- the last event marks the end of the source
  local stop = table.remove(others)
  for _, l in pairs(waiting) do
    for _, n in ipairs(l) do
      n.b, n.off, n.fb = stop and stop.t or n.a + 1, string.char(0x80 | n.c, n.p, 0), n.fa
    end
  end
  return notes, others, stop
end
local function write(tk, notes, others, stop)
  local l, o, t = {}, {}, 0
  local function add(at, rank, order, f, m, more)
    l[#l + 1] = { at, rank, order, f, m, more }
  end
  for i, e in ipairs(others) do
    add(e.t, 1, i, e.f, e.m, e.data)
  end
  table.sort(notes, function(x, y)
    if x.a ~= y.a then
      return x.a < y.a
    end
    if x.b ~= y.b then
      return x.b < y.b
    end
    return x.p < y.p
  end)
  for i, n in ipairs(notes) do
    local more = ""
    for _, e in ipairs(n.extra) do
      more = more .. string.pack("<i4Bs4", 0, e[1], e[2])
    end
    -- ends first, so that a note can begin where one of its pitch ends
    add(n.a, 2, i, n.fa, n.on, more)
    add(n.b, 0, i, n.fb, n.off, "")
  end
  table.sort(l, function(x, y)
    for i = 1, 3 do
      if x[i] ~= y[i] then
        return x[i] < y[i]
      end
    end
    return false
  end)
  for _, e in ipairs(l) do
    o[#o + 1] = string.pack("<i4Bs4", e[1] - t, e[4], e[5]) .. e[6]
    t = e[1]
  end
  if stop then
    o[#o + 1] = string.pack("<i4Bs4", math.max(0, stop.t - t), stop.f, stop.m)
  end
  return r.MIDI_SetAllEvts(tk, table.concat(o))
end
-- all takes with the same notes as this one (pooled MIDI): they need the same memory. The list of
-- candidates is made once for a series of calls
local alike, ids, used, items
local function pool(tk)
  local now, n = r.time_precise(), r.CountMediaItems(0)
  if not alike or not alike[tk] or n ~= items or now - used > 0.2 then
    local by = {}
    alike, ids, items = {}, {}, n
    for i = 0, n - 1 do
      local it = r.GetMediaItem(0, i)
      for k = 0, r.CountTakes(it) - 1 do
        local x = r.GetTake(it, k)
        if x and r.TakeIsMIDI(x) then
          local _, h = r.MIDI_GetHash(x, false)
          by[h] = by[h] or {}
          table.insert(by[h], x)
          alike[x] = by[h]
        end
      end
    end
  end
  local function id(x)
    if not ids[x] then
      local _, g = r.BR_GetMidiTakePoolGUID(x)
      ids[x] = g or ""
    end
    return ids[x]
  end
  local o = { tk }
  if r.BR_GetMidiTakePoolGUID and alike[tk] and #alike[tk] > 1 and id(tk) ~= "" then
    for _, x in ipairs(alike[tk]) do
      if x ~= tk and id(x) == id(tk) then
        o[#o + 1] = x
      end
    end
  end
  used = r.time_precise()
  return o
end
-- a split cuts the notes in two and counts each part from its own start: how far the notes of this
-- part stood behind the start of the whole, in ticks. most: what was cut off.
-- Below 0: the source got longer. When the left edge is pulled out, REAPER puts the new room in front of the notes
function Q.shift(tk, notes, memory, base, most)
  local there, first = {}, {}
  for a, p, c, vel in memory:gmatch("(-?%d+):(%d+):(%d+):(%d+):%d+:%-?%d+:%d+") do
    there[a .. ":" .. p .. ":" .. c .. ":" .. vel] = true
    local k = p .. ":" .. c
    first[k] = first[k] or {}
    if #first[k] < 400 then
      table.insert(first[k], tonumber(a))
    end
  end
  local step, best, score = #notes // 200 + 1, 0, 0
  local function try(s)
    s = math.floor(s + 0.5)
    if s < math.min(0, most) - 1 or s > math.max(0, most) + 1 then
      return
    end
    local n = 0
    for i = 1, #notes, step do
      local e = notes[i]
      if there[(e.a + s) .. ":" .. e.p .. ":" .. e.c .. ":" .. e.on:byte(3)] then
        n = n + 1
      end
    end
    if n > score then
      best, score = s, n
    end
  end
  try(
    (r.MIDI_GetProjQNFromPPQPos(tk, 0) - (base or 0))
      * (r.MIDI_GetPPQPosFromProjQN(tk, 1) - r.MIDI_GetPPQPosFromProjQN(tk, 0))
  )
  try(0)
  try(most)
  for i = 1, math.min(3, #notes) do
    for _, a in ipairs(first[notes[i].p .. ":" .. notes[i].c] or {}) do
      try(a - notes[i].a)
    end
  end
  return best
end
-- A region that refers to a .mid file: REAPER neither undoes nor saves changes of its notes. So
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
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(it, true)
  r.SetActiveTake(tk)
  r.Main_OnCommand(40684, 0) -- convert active take to in-project MIDI
  tk = r.GetTake(it, math.floor(n))
  if r.ValidatePtr2(0, now, "MediaItem_Take*") then
    r.SetActiveTake(now)
  end
  r.SetMediaItemSelected(it, false)
  for _, x in ipairs(was) do
    r.SetMediaItemSelected(x, true)
  end
  return tk, true
end
-- new values for a MIDI take, {grid=, swing=, strength=, delay=, velocity=, dynamics=, gate=,
-- range=}; what is left out stays. true when something changed. The caller makes the undo step.
-- again: the same values once more, for notes that were added or moved since then
function Q.set(tk, new, again)
  if held then
    held = {}
  end
  local v, memory, more = read(tk)
  local old, came = {}, nil
  for k, x in pairs(v) do
    old[k] = x
  end
  for k, x in pairs(new) do
    v[k] = x
  end
  v.swing, v.strength = math.max(50, math.min(75, v.swing)), math.max(0, math.min(100, v.strength))
  v.velocity, v.dynamics, v.gate =
    math.max(-126, math.min(126, v.velocity)),
    math.max(0, math.min(400, v.dynamics)),
    math.max(1, math.min(400, v.gate))
  local same = as_text(old) == as_text(v)
  local quiet = v.velocity == 0 and v.dynamics == 100
  if same and (not again or v.grid == 0 and v.delay == 0 and quiet and v.gate == 100) then
    return false
  end
  tk, came = own(tk)
  local notes, others, stop = events(tk)
  if not notes then
    return false
  end
  local all = pool(tk)
  -- where the notes were played
  local exact, loose, every, shift, base, long = {}, {}, {}, 0, nil, nil
  if more then
    base, long, memory = memory:match("^(-?[%d.]+);(%d+);(.*)$")
    base, long, memory = tonumber(base), tonumber(long), memory or ""
  end
  if stop and long and stop.t ~= long then
    shift = Q.shift(tk, notes, memory, base, long - stop.t)
  end
  for one in memory:gmatch("%S+") do
    local a, p, c, vel, len, a0, l0, v0 =
      one:match("^(-?%d+):(%d+):(%d+):(%d+):(%d+):(-?%d+):(%d+):?(%d*)$")
    if not a then
      goto next
    end
    local at = tonumber(a) - shift
    local m = {
      a = tonumber(a0) - shift,
      len = tonumber(l0),
      vel = tonumber(v0) or tonumber(vel),
      p = tonumber(p),
      id = at .. ":" .. c .. ":" .. vel .. ":" .. len,
      nowvel = tonumber(vel),
      nowlen = tonumber(len),
    }
    local k = at .. ":" .. p .. ":" .. c
    local e = k .. ":" .. vel .. ":" .. len
    every[#every + 1] = m
    exact[e] = exact[e] or {}
    table.insert(exact[e], m)
    loose[k] = loose[k] or {}
    table.insert(loose[k], m)
    ::next::
  end
  local function find(l)
    while l and #l > 0 do
      local m = table.remove(l, 1)
      if not m.used then
        m.used = true
        return m
      end
    end
  end
  for _, n in ipairs(notes) do
    n.now, n.nowlen = n.a, n.b - n.a
    n.k = n.a .. ":" .. n.p .. ":" .. n.c
    n.was = find(exact[n.k .. ":" .. n.on:byte(3) .. ":" .. n.nowlen])
  end
  for _, n in ipairs(notes) do
    if not n.was then
      local m = find(loose[n.k])
      if m then
        -- only its length or velocity was changed
        local x = n.on:byte(3)
        n.was = {
          a = m.a,
          len = n.nowlen == m.nowlen and m.len
            or math.max(1, math.floor(n.nowlen * 100 / old.gate + 0.5)),
          vel = x == m.nowvel and m.vel or played(x, old),
        }
      end
    end
  end
  -- only its pitch was changed: of those that begin together the lowest is still the lowest
  local there, rest = {}, {}
  for _, m in ipairs(every) do
    if not m.used then
      rest[#rest + 1] = m
    end
  end
  table.sort(rest, function(x, y)
    return x.p < y.p
  end)
  for _, m in ipairs(rest) do
    there[m.id] = there[m.id] or {}
    table.insert(there[m.id], m)
  end
  rest = {}
  for _, n in ipairs(notes) do
    if not n.was then
      rest[#rest + 1] = n
    end
  end
  table.sort(rest, function(x, y)
    return x.p < y.p
  end)
  for _, n in ipairs(rest) do
    n.was = find(there[n.a .. ":" .. n.c .. ":" .. n.on:byte(3) .. ":" .. n.nowlen])
  end
  -- played beyond the cut
  if long and stop and stop.t < long then
    for _, n in ipairs(notes) do
      if n.was then
        if n.was.a >= stop.t then
          n.was = nil
        else
          n.was.a = math.max(0, n.was.a)
        end
      end
    end
  end
  -- where they go
  local it = r.GetMediaItemTake_Item(tk)
  local start = r.GetMediaItemInfo_Value(it, "D_POSITION")
  local function ppq(q)
    return r.MIDI_GetPPQPosFromProjQN(tk, q)
  end
  local first, final =
    math.ceil(r.MIDI_GetPPQPosFromProjTime(tk, start) - 0.01), stop and stop.t or math.huge
  if r.GetMediaItemInfo_Value(it, "B_LOOPSRC") == 0 then
    final = math.min(
      final,
      math.floor(
        r.MIDI_GetPPQPosFromProjTime(tk, start + r.GetMediaItemInfo_Value(it, "D_LENGTH")) + 0.01
      )
    )
  end
  local quarter = ppq(1) - ppq(0)
  local changed, voice = false, {}
  local function whole(l)
    return old.gate == 100 and l or math.max(1, math.floor(l * 100 / old.gate + 0.5))
  end
  for _, n in ipairs(notes) do
    if not n.was then
      n.was = {
        a = math.max(0, math.floor(n.a - old.delay / 960 * quarter + 0.5)),
        len = whole(n.nowlen),
        vel = played(n.on:byte(3), old),
      }
    end
  end
  for _, n in ipairs(notes) do
    local a0, len, v0 = n.was.a, n.was.len, n.was.vel
    local x = a0
    if v.grid > 0 then
      local q = r.MIDI_GetProjQNFromPPQPos(tk, a0)
      local g = grid_place(q, v)
      -- the last step inside the region, not its end: there the note would be silent
      if a0 < final and ppq(g) >= final - 1 then
        g = grid_place(q - v.grid * 0.75, v)
      end
      local far = math.abs(q - g) * 960
      if not (v.range > 0 and far <= v.range or v.range < 0 and far > -v.range) then
        x = ppq(q + (g - q) * v.strength / 100)
      end
    end
    x = math.floor(x + v.delay / 960 * quarter + 0.5)
    if a0 >= first and x < first then
      x = first
    end
    if a0 < final and x >= final then
      x = final - 1
    end
    -- never outside of the source: that would move all notes, or make it longer, and loops drift
    if stop then
      x = math.min(x, stop.t - 1)
    end
    x = math.max(0, x)
    n.a0, n.len0, n.vel0, n.a, n.b =
      a0, len, v0, x, x + math.max(1, v.gate == 100 and len or math.floor(len * v.gate / 100 + 0.5))
    local loud = quiet and v0 or louder(v0, v)
    if loud ~= n.on:byte(3) then
      n.on = n.on:sub(1, 2) .. string.char(loud)
      changed = true
    end
    if stop then
      n.b = math.max(x + 1, math.min(n.b, stop.t))
    end
    if v.grid > 0 or v.delay ~= 0 or v.gate ~= 100 then
      local k = n.c << 7 | n.p
      voice[k] = voice[k] or {}
      table.insert(voice[k], n)
    end
  end
  for _, l in pairs(voice) do
    table.sort(l, function(x, y)
      if x.a ~= y.a then
        return x.a < y.a
      end
      return x.b < y.b
    end)
    local i = 1
    while i <= #l do
      -- the shortest of those that begin together stands first
      local j, stop_at = i, l[i].b
      while l[j + 1] and l[j + 1].a == l[i].a do
        j = j + 1
      end
      if l[j + 1] then
        stop_at = math.min(stop_at, l[j + 1].a)
      end
      for q = i, j do
        l[q].b = stop_at
      end
      i = j + 1
    end
  end
  local list, idle = {}, as_text(v) == as_text(Q.NORMAL)
  for _, n in ipairs(notes) do
    if n.a ~= n.now or n.b - n.a ~= n.nowlen then
      changed = true
    end
    if not idle then
      list[#list + 1] = string.format(
        "%d:%d:%d:%d:%d:%d:%d:%d",
        n.a,
        n.p,
        n.c,
        n.on:byte(3),
        n.b - n.a,
        n.a0,
        n.len0,
        n.vel0
      )
    end
  end
  if same and not changed and not came then
    return false
  end
  if changed then
    write(tk, notes, others, stop)
    r.MIDI_Sort(tk)
  end
  list = table.concat(list, " ")
  for _, x in ipairs(all) do
    r.GetSetMediaItemTakeInfo_String(
      x,
      KEY,
      idle and ""
        or string.format(
            "6;%s;%.6f;%d;",
            as_text(v),
            r.MIDI_GetProjQNFromPPQPos(x, 0),
            stop and stop.t or 0
          )
          .. list,
      true
    )
  end
  return true
end
Q.own, Q.place = own, grid_place -- for the list editors
return Q
