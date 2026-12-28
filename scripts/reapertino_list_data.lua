-- What the list editors show and change: the events of a MIDI region, regions, markers, tempo
-- changes, time signatures. No drawing here, the window is
-- reapertino_panel_lists.lua. The caller makes the undo steps; a function that changes nothing
-- returns false, and as second value a sentence when something is in the way.
--
-- Places are quarter notes from the start of the project (q). Shown they are bar, beat, division
-- (1/16) and tick (240 to a division), as in Logic; a beat is the
-- lower number of the time signature, so a bar of 7/8 has seven beats of two divisions.
--
-- Events are read and written as one stream (MIDI_GetAllEvts): only what is edited moves, all other
-- events keep their bytes and their order. Moving notes one by one
-- (MIDI_SetNote) mixes up notes of the same pitch. REAPER ends all sounding notes of a pitch at the
-- first note end, so an edited note ends where the next one of its
-- pitch begins.
--
-- REAPER keeps tempo and time signature in the same markers. Here they are two lists: a change of
-- one half leaves the other as it is. The markers are always placed
-- by bar and beat: with a time in seconds REAPER counts with the old tempo, and what follows ends up somewhere else.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local E = {}
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local function round(v)
  return floor(v + 0.5)
end
local function quantize()
  E.Q = E.Q or dofile(HERE .. "reapertino_region_quantize.lua")
  return E.Q
end
local function config(name)
  return tonumber((select(2, r.get_config_var_string(name)))) or 0
end
local function on(id)
  return r.GetToggleCommandState(id) == 1
end

-- places
-- ----------------------------------------------------------------------------------------------------------------------------------
function E.first_bar()
  return floor(config("projmeasoffs")) + 1
end
-- the bar of a place: its number from 0, start and end, length of a beat, and the signature
local function info(m)
  local _, a, b, n, d = r.TimeMap_GetMeasureInfo(0, m)
  return a, b, 4 / d, floor(n), floor(d)
end
local function bar_of(q)
  local m
  if q < 0 then
    local a, b = info(0)
    m = floor(q / (b - a) + 1e-9)
  else
    m = floor(r.TimeMap_QNToMeasures(0, q + 1e-7)) - 1
  end
  local a, b, beat, n, d = info(m)
  return m, a, b, beat, n, d
end
E.bar_of = bar_of
local function parts_of(ticks, beat)
  return ticks // beat, ticks % beat // 240, ticks % beat % 240
end
-- {bar, beat, division, tick}, and how much one of each is, in quarter notes
function E.place(q)
  local m, a, b, beat = bar_of(q)
  local t = round((q - a) * 960)
  -- less than half a tick before the bar line
  if t >= round((b - a) * 960) then
    m = m + 1
    a, b, beat = info(m)
    t = 0
  end
  local x, y, z = parts_of(t, round(beat * 960))
  return { m + E.first_bar(), x + 1, y + 1, z + 1 }, { b - a, beat, 0.25, 1 / 960 }
end
function E.from_place(p) -- what is left out is the first one
  local a, _, beat = info(floor(p[1]) - E.first_bar())
  return a
    + max(0, (p[2] or 1) - 1) * beat
    + max(0, (p[3] or 1) - 1) * 0.25
    + max(0, (p[4] or 1) - 1) / 960
end
-- counted from 0, with the bars and beats of the place where it begins
function E.length(q, to)
  local _, a, b, beat = bar_of(q)
  local bar, t = round((b - a) * 960), round((to - q) * 960)
  local n = t // bar
  local x, y, z = parts_of(t - n * bar, round(beat * 960))
  return { n, x, y, z }, { b - a, beat, 0.25, 1 / 960 }
end
function E.from_length(q, p)
  local _, a, b, beat = bar_of(q)
  return (p[1] or 0) * (b - a) + (p[2] or 0) * beat + (p[3] or 0) * 0.25 + (p[4] or 0) / 960
end
-- typed numbers: "3 2 1 1", "3.2.2.2", "3, 2"; nil when there are none
function E.numbers(s)
  local o = {}
  for v in s:gmatch("%-?%d+") do
    o[#o + 1] = tonumber(v)
  end
  if #o > 0 and #o < 5 and not s:find("[^%d%s.,;:%-]") then
    return o
  end
end
-- so many bars, beats, ... further (part 1 to 4). A bar further is the same place in another bar,
-- however long the bars between are
function E.step(q, part, n)
  if part > 1 then
    return q + n * ({ E.place(q) })[2][part]
  end
  local m, a = bar_of(q)
  return info(m + n) + q - a
end
-- time as Logic shows it: hours, minutes, seconds, frames, 80ths of a frame. A place counts from
-- the start time of the project (1:00:00 for a film), a length (long = true) from 0
local function start()
  return config("projtimeoffs")
end
function E.clock(t, long)
  if long then
    t = t - start()
  end
  local fps = r.TimeMap_curFrameRate(0)
  if fps <= 0 then
    fps = 30
  end
  local s = r.format_timestr_pos(t + 1e-7, "", 5)
  local at = r.parse_timestr_pos(s, 5)
  local sign, h, m, sec, f = s:match("^(%-?)(%d+)[:;](%d+)[:;](%d+)[:;](%d+)")
  if not h then
    return { 0, 0, 0, 0, 0 }
  end
  return {
    tonumber(sign .. h),
    tonumber(m),
    tonumber(sec),
    tonumber(f),
    max(0, min(79, floor((t + 1e-7 - at) * fps * 80))),
  }
end
-- "1:05" are minutes and seconds, "0:1:5:12" hours to frames
function E.from_clock(s, long)
  local n = {}
  for v in s:gmatch("[%d.]+") do
    n[#n + 1] = tonumber(v)
  end
  if #n == 0 or #n > 5 or s:find("[^%d%s.,:;]") then
    return
  end
  if #n <= 3 then
    local t = 0
    for _, v in ipairs(n) do
      t = t * 60 + v
    end
    return long and t or t - start()
  end
  local t =
    r.parse_timestr_pos(("%d:%02d:%02d:%02d"):format(n[1] // 1, n[2] // 1, n[3] // 1, n[4] // 1), 5)
  local fps = r.TimeMap_curFrameRate(0)
  return t + (long and start() or 0) + (n[5] or 0) / 80 / (fps > 0 and fps or 30)
end
local NOTES = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }
-- middle C is C3, as ReaPertino sets it
function E.note_name(n)
  return NOTES[n % 12 + 1] .. (n // 12 - 2 + floor(config("midioctoffs")))
end
function E.note_number(s)
  if s:match("^%s*%d+%s*$") then
    return tonumber(s)
  end
  local l, sharp, o = s:upper():match("^%s*([A-G])([#B]?)%s*(%-?%d+)%s*$")
  if not l then
    return
  end
  local n = ({ C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11 })[l]
    + (sharp == "#" and 1 or sharp == "B" and -1 or 0)
    + (tonumber(o) + 2 - floor(config("midioctoffs"))) * 12
  return n >= 0 and n < 128 and n or nil
end

-- the events of a region
-- --------------------------------------------------------------------------------------------------------------------
-- E.read(take) -> {tk, it, rows, text (the stream), stop (its length in ticks of the source),
-- first, last (what the region shows of it), loop}
-- a row: {k = "note", "ctrl", "bend", "prog", "touch", "poly", "sysex", "text", t (place in the
-- source), c (channel 0..), f (1 selected, 2 muted), m (the message)},
-- a note also b (its end), off (the message of its end), extra (its notation); others also curve
-- (what follows a controller)
local KIND = {
  [8] = "off",
  [9] = "note",
  [10] = "poly",
  [11] = "ctrl",
  [12] = "prog",
  [13] = "touch",
  [14] = "bend",
}
local function parse(s)
  -- all: every event of the stream as {t, f, m, row}
  local all, rows, open, t, at, last = {}, {}, {}, 0, 1, nil
  local unpack, byte = string.unpack, string.byte
  while at <= #s do
    local d, f, m, nxt = unpack("<i4Bs4", s, at)
    at = nxt
    t = t + d
    local a, b, v = byte(m, 1, 3)
    local k = a and a < 240 and KIND[a >> 4]
    if k == "note" and v == 0 then
      k = "off"
    end
    local e = { t, f, m }
    if k == "off" then
      local key = (a & 15) << 7 | b
      local l = open[key]
      -- lost: its end is the one of another note
      if l then
        e.off = true
        e.row = l[1]
        for i, n in ipairs(l) do
          n.b, n.off = t, m
          if i > 1 then
            n.lost = true
          end
        end
        open[key] = nil
      else
        e.orphan = true
      end
    elseif k == "note" then
      local n = { k = k, t = t, c = a & 15, f = f, m = m }
      rows[#rows + 1] = n
      e.row = n
      last = n
      local key = n.c << 7 | b
      if open[key] then
        table.insert(open[key], n)
      else
        open[key] = { n }
      end
    elseif k then
      last = { k = k, t = t, c = a & 15, f = f, m = m }
      rows[#rows + 1] = last
      e.row = last
    elseif a == 240 then
      last = { k = "sysex", t = t, c = 0, f = f, m = m }
      rows[#rows + 1] = last
      e.row = last
    elseif a == 255 and b and b > 0 and b < 15 then
      last = { k = "text", t = t, c = 0, f = f, m = m }
      rows[#rows + 1] = last
      e.row = last
    elseif m:find("^\255?\15?CCBZ ") and last and last.t == t and last.k ~= "note" then
      last.curve = (last.curve or "") .. string.pack("<i4Bs4", 0, f, m)
      e.with = last
    else
      local c, p = m:match("^\255\15NOTE (%d+) (%d+) ")
      c, p = tonumber(c), tonumber(p)
      if c then
        for i = #rows, 1, -1 do
          local n = rows[i]
          if n.t ~= t then
            break
          end
          if n.k == "note" and n.c == c and byte(n.m, 2) == p then
            n.extra = n.extra or {}
            table.insert(n.extra, { f, m })
            e.with = n
            break
          end
        end
      end
    end
    all[#all + 1] = e
  end
  -- the last event marks the end of the source
  local stop = table.remove(all)
  if stop and rows[#rows] and stop.row == rows[#rows] then
    rows[#rows] = nil
  end
  for _, l in pairs(open) do
    for _, n in ipairs(l) do
      n.b, n.off, n.lost =
        stop and stop[1] or n.t + 1, string.char(0x80 | n.c, byte(n.m, 2), 0), true
    end
  end
  return all, rows, stop
end
local function bounds(o)
  local tk, it = o.tk, o.it
  local at, len =
    r.GetMediaItemInfo_Value(it, "D_POSITION"), r.GetMediaItemInfo_Value(it, "D_LENGTH")
  o.first, o.last =
    r.MIDI_GetPPQPosFromProjTime(tk, at) - 0.01, r.MIDI_GetPPQPosFromProjTime(tk, at + len) - 0.01
  o.loop = r.GetMediaItemInfo_Value(it, "B_LOOPSRC") == 1
  o.at, o.len = at, len
end
function E.read(tk)
  local ok, s = r.MIDI_GetAllEvts(tk, "")
  if not ok then
    return
  end
  -- was: as it is in the project
  local o = {
    tk = tk,
    it = r.GetMediaItemTake_Item(tk),
    guid = select(2, r.GetSetMediaItemTakeInfo_String(tk, "GUID", "", false)),
    text = s,
    was = s,
  }
  local stop
  o.all, o.rows, stop = parse(s)
  o.stop, o.mark = stop and stop[1] or 0, stop
  bounds(o)
  return o
end
function E.midi(it)
  local tk = it and r.GetActiveTake(it)
  if tk and r.TakeIsMIDI(tk) then
    return tk
  end
end
function E.q(o, t)
  return r.MIDI_GetProjQNFromPPQPos(o.tk, t)
end
function E.ticks(o, q)
  return r.MIDI_GetPPQPosFromProjQN(o.tk, q)
end
-- does the region play this place of the source? In a loop also in a later round
function E.heard(o, t)
  if t >= o.first and t < o.last then
    return true
  end
  if not o.loop or o.stop < 1 then
    return false
  end
  if t < o.first then
    t = t + o.stop
  end
  return t >= o.first and t < o.last
end
-- a time of the project as a place in the source, nil outside of the region
function E.playhead(o, time)
  if time < o.at - 1e-9 or time >= o.at + o.len - 1e-9 then
    return
  end
  local t = r.MIDI_GetPPQPosFromProjTime(o.tk, time)
  if o.loop and o.stop > 0 then
    t = t % o.stop
  elseif t > o.stop then
    return
  end
  return t
end
-- the numbers of a row: "t", "len", "ch" (1 to 16), "num", "val", "info" (pitch bend, -8192 to 8191). nil: it has none
function E.get(n, what)
  local k, a, b = n.k, n.m:byte(2, 3)
  if what == "t" then
    return n.t
  elseif what == "len" then
    return n.b and n.b - n.t
  end
  if k == "sysex" or k == "text" then
    return
  end
  if what == "ch" then
    return n.c + 1
  end
  if k == "prog" or k == "touch" then
    return what == "val" and a or nil
  end
  if what == "num" then
    return a
  elseif what == "val" then
    return b
  elseif what == "info" and k == "bend" then
    return (b << 7 | a) - 8192
  end
end
local function limits(o, n, what)
  if what == "t" then
    return 0, max(0, o.stop - (n.b and max(1, n.b - n.t) or 0))
  elseif what == "len" then
    return 1, max(1, o.stop - n.t)
  elseif what == "ch" then
    return 1, 16
  elseif what == "info" then
    return -8192, 8191
  end
  return what == "val" and n.k == "note" and 1 or 0, 127
end
E.limits = limits
-- what an edit makes of the rows: {[row] = {t, b, c, a (second byte), v (third byte)}}. rows: the
-- selected ones, the first is the one under the mouse, d: how far it goes.
-- Values and lengths change only in rows of the same kind. how: nil = all keep their distance and
-- stop together, "past" = each stops at its own limit, "same" = all get the
-- value of the first
function E.plan(o, rows, what, d, how)
  local lead, list = rows[1], {}
  if not lead or not E.get(lead, what) then
    return
  end
  for _, n in ipairs(rows) do
    if E.get(n, what) and (what == "t" or what == "ch" or n.k == lead.k) then
      list[#list + 1] = n
    end
  end
  if not how then
    for _, n in ipairs(list) do
      local v, lo, hi = E.get(n, what), limits(o, n, what)
      if d < 0 then
        d = max(d, min(0, lo - v))
      else
        d = min(d, max(0, hi - v))
      end
    end
  end
  local lo, hi = limits(o, lead, what)
  local to, new, any = max(lo, min(hi, E.get(lead, what) + d)), {}, false
  for _, n in ipairs(list) do
    lo, hi = limits(o, n, what)
    local was = E.get(n, what)
    local v = max(lo, min(hi, how == "same" and to or was + d))
    if v ~= was then
      any = true
      if what == "t" then
        new[n] = { t = v, b = n.b and min(o.stop, v + max(1, n.b - n.t)) }
      elseif what == "len" then
        new[n] = { b = n.t + v }
      elseif what == "ch" then
        new[n] = { c = v - 1 }
      elseif what == "info" then
        new[n] = { a = v + 8192 & 127, v = v + 8192 >> 7 }
      elseif what == "num" then
        new[n] = { a = v }
      elseif n.k == "prog" or n.k == "touch" then
        new[n] = { a = v }
      else
        new[n] = { v = v }
      end
    end
  end
  return any and new or nil, to - E.get(lead, what)
end
-- ticks of the source for a way in quarter notes: never nothing, and the same way there and back
function E.way(o, t, q)
  local d = E.ticks(o, E.q(o, t) + q) - t
  if q == 0 then
    return 0
  end
  return (d < 0 and -1 or 1) * max(1, floor(abs(d) + 0.5))
end
local function message(n, e)
  local a, b, v = n.m:byte(1, 3)
  local c = e.c or n.c
  if n.k == "sysex" or n.k == "text" then
    return e.m or n.m
  end
  a = a & 0xF0 | c
  if n.k == "prog" or n.k == "touch" then
    return string.char(a, e.a or b)
  end
  return string.char(a, e.a or b, e.v or v)
end
E.message = message
-- notes of one pitch must not overlap. ends: the new end of a note, also of one that was not edited
-- but lies under an edited one
local function untangle(o, new)
  local keys, voice = {}, {}
  local function key(n, e)
    return (e and e.c or n.c) << 7 | (e and e.a or n.m:byte(2))
  end
  for n, e in pairs(new) do
    if n.k == "note" and not e.del then
      keys[key(n, e)] = true
    end
  end
  local function add(n)
    if n.k == "note" then
      local e = new[n]
      local k = key(n, e)
      if keys[k] and not (e and e.del) then
        local l = voice[k] or {}
        voice[k] = l
        l[#l + 1] = { n = n, e = e, t = e and e.t or n.t, b = e and e.b or n.b, i = #l }
      end
    end
  end
  for _, n in ipairs(o.rows) do
    add(n)
  end
  for n in pairs(new) do
    if n.new then
      add(n)
    end
  end
  for _, l in pairs(voice) do
    table.sort(l, function(x, y)
      if x.t ~= y.t then
        return x.t < y.t
      end
      return x.i < y.i
    end)
    for i, x in ipairs(l) do
      local j = i + 1
      while l[j] and l[j].t < x.b do
        local y = l[j]
        if x.e or y.e then
          -- they lay over each other before: as REAPER reads that, both end together
          local old = not x.n.new
            and not y.n.new
            and key(x.n) == key(y.n)
            and x.n.t < y.n.t
            and x.n.b > y.n.t
          if x.t == y.t or old then
            local b = min(x.b, y.b)
            x.b, y.b = b, b
          else
            x.b = y.t
          end
        end
        j = j + 1
      end
    end
    for _, x in ipairs(l) do
      local e = new[x.n]
      if x.b ~= (e and e.b or x.n.b) then
        if not e then
          e = {}
          new[x.n] = e
        end
        e.b = x.b
      end
    end
  end
end
local PARAM = {
  [6] = true,
  [38] = true,
  [96] = true,
  [97] = true,
  [98] = true,
  [99] = true,
  [100] = true,
  [101] = true,
}
-- the stream after an edit. new: from E.plan; {del = true} takes a row out; a row that is not in
-- o.rows has to be marked new = true
function E.build(o, new)
  local pack, char, all, fresh = string.pack, string.char, {}, {}
  untangle(o, new)
  -- fresh: events at a new place {t, class (1 note end, 2 others, 3 notes), rank inside of the
  -- class, flags, message, what follows it, its line, the edit}; the text is written with the
  -- distance 0 and repaired below
  local at = math.huge -- its number in the old stream; a new one comes after all
  local function put(t, class, order, f, m, more, n, e)
    fresh[#fresh + 1] = { t, class, order, f, m, more, n, e, o = at }
  end
  -- where one stands among those that were there: bank, program, texts, then the numbers. What
  -- selects a parameter and sets it (RPN, NRPN) always comes last
  local function rank(n, a)
    if n.k == "ctrl" then
      return a == 0 and 0 or a == 32 and 1 or PARAM[a] and 400 or 10 + a
    elseif n.k == "prog" then
      return 2
    elseif n.k == "sysex" or n.k == "text" then
      return 3
    elseif n.k == "bend" then
      return 200
    end
    return 201 + a
  end
  -- events that only mean something in their order: those of one chain never overtake each other
  -- when they come to one place
  local none = {}
  local function chain(x)
    local n, e = x[7], x[8] or none
    if not n or n.k == "note" then
      return
    end
    local c, a = e.c or n.c, e.a or n.m:byte(2) or 0
    if n.k == "prog" or n.k == "ctrl" and (a == 0 or a == 32) then
      return "bank" .. c
    elseif n.k == "ctrl" and PARAM[a] then
      return "param" .. c
    end
    return n.k .. c .. ":" .. (n.k == "ctrl" and a or "")
  end
  local function extra(n, e)
    local s = ""
    for _, x in ipairs(n.extra or {}) do
      s = s
        .. pack(
          "<i4Bs4",
          0,
          x[1],
          (
            x[2]:gsub(
              "^(\255\15NOTE )%d+ %d+",
              "%1" .. (e.c or n.c) .. " " .. (e.a or n.m:byte(2)),
              1
            )
          )
        )
    end
    return s
  end
  -- notes and their ends at one place: by pitch
  local function key(n, e)
    return (e.a or n.m:byte(2)) << 4 | (e.c or n.c)
  end
  local function finish(n, e)
    local a = n.off:byte(1)
    return char(a & 0xF0 | (e.c or n.c), e.a or n.m:byte(2), n.off:byte(3) or 0)
  end
  for i, x in ipairs(o.all) do
    at = i
    local n = x.row or x.with
    local e = n and new[n]
    -- an end without a beginning could cut a note that comes here
    if x.orphan or e and e.del then
    elseif x.with then
      if not (e and e.t) then
        all[#all + 1] = {
          x[1],
          2,
          0,
          x[2],
          e and n.extra and x[3]:gsub(
            "^(\255\15NOTE )%d+ %d+",
            "%1" .. (e.c or n.c) .. " " .. (e.a or n.m:byte(2)),
            1
          ) or x[3],
          "",
          with = true,
        }
      end
    elseif x.off then
      if not e then
        all[#all + 1] = { x[1], 1, key(n, none), n.f, x[3], "" }
      elseif e.b and e.b ~= n.b then
        put(e.b, 1, key(n, e), e.f or n.f, finish(n, e), "")
      else
        all[#all + 1] = { x[1], 1, key(n, e), e.f or n.f, finish(n, e), "" }
      end
    elseif not e then
      all[#all + 1] = {
        x[1],
        n and n.k == "note" and 3 or 2,
        n and (n.k == "note" and n.m:byte(2) << 4 | n.c or rank(n, n.m:byte(2) or 0)) or 3,
        x[2],
        x[3],
        "",
        n,
        o = i,
      }
    else
      local m, a = message(n, e), e.a or n.m:byte(2) or 0
      local class = n.k == "note" and 3 or 2
      local order = class == 3 and a << 4 | (e.c or n.c) or rank(n, a)
      if e.t and e.t ~= n.t then
        put(e.t, class, order, e.f or n.f, m, extra(n, e) .. (n.curve or ""), n, e)
      else
        all[#all + 1] = { x[1], class, order, e.f or n.f, m, "", n, e, o = i }
      end
    end
  end
  for _, n in ipairs(o.rows) do
    if n.lost then
      local e = new[n] or none
      if not e.del then
        put(e.b or n.b, 1, key(n, e), e.f or n.f, finish(n, e), "")
      end
    end
  end
  at = math.huge
  local added = {}
  for n, e in pairs(new) do
    if n.new and not e.del then
      added[#added + 1] = n
    end
  end
  table.sort(added, function(a, b)
    return (a.order or 0) < (b.order or 0)
  end)
  for _, n in ipairs(added) do
    do
      local e, a = new[n], n.m:byte(2) or 0
      put(
        n.t,
        n.k == "note" and 3 or 2,
        n.k == "note" and a << 4 | n.c or rank(n, a),
        n.f,
        n.m,
        extra(n, none) .. (n.curve or ""),
        n
      )
      if n.k == "note" then
        put(e.b or n.b, 1, key(n, none), n.f, finish(n, none), "")
      end
    end
  end
  for i, x in ipairs(fresh) do
    x.i = i
  end
  table.sort(fresh, function(x, y)
    if x[1] ~= y[1] then
      return x[1] < y[1]
    elseif x[2] ~= y[2] then
      return x[2] < y[2]
    end
    return x.i < y.i
  end)
  -- both streams together. At one place: ends, then the others, then the notes; the old ones keep
  -- their order, and so do the edited ones among themselves
  local out, t, i, j = {}, 0, 1, 1
  -- a bank counts for the program after it, so it goes in front of one that was there, the coarse
  -- half in front of a lone fine one
  local function first(x)
    local n, e = x[7], x[8] or none
    return n.k == "prog" and 2 or n.k == "ctrl" and (e.a or n.m:byte(2)) == 32 and 1 or 0
  end
  local function write(x)
    out[#out + 1] = pack("<i4Bs4", x[1] - t, x[4], x[5]) .. x[6]
    t = x[1]
  end
  while i <= #all or j <= #fresh do
    local a, b = all[i], fresh[j]
    if not b or a and a[1] < b[1] then
      write(a)
      i = i + 1
    elseif not a or b[1] < a[1] then
      write(b)
      j = j + 1
    else
      local at, group = a[1], {}
      while all[i] and all[i][1] == at do
        group[#group + 1] = all[i]
        i = i + 1
      end
      while fresh[j] and fresh[j][1] == at do
        local x = fresh[j]
        j = j + 1
        local p = #group + 1
        for k, y in ipairs(group) do
          if y[2] > x[2] or not y.i and y[2] == x[2] and y[3] > x[3] then
            p = k
            break
          end
        end
        local c, before, behind = chain(x), nil, nil
        if c then
          -- a whole bank onto another one stays together
          local whole, fx = false, first(x)
          for _, y in ipairs(group) do
            if y[2] == 2 and chain(y) == c and first(y) == fx then
              whole = true
            end
          end
          for k, y in ipairs(group) do
            if y[2] == 2 and chain(y) == c then
              local fy = first(y)
              if whole and fx < 2 and fy < 2 then
                fy = fx
              end
              if y.i or fy < fx or fy == fx and y.o <= x.o then
                before = k
              elseif not behind then
                behind = k
              end
            end
          end
        end
        if before then
          p = before + 1
          while group[p] and group[p].with do
            p = p + 1
          end
        elseif behind then
          p = behind
        end
        table.insert(group, p, x)
      end
      for _, x in ipairs(group) do
        write(x)
      end
    end
  end
  local s = o.mark
  if s then
    out[#out + 1] = pack("<i4Bs4", max(0, s[1] - t), s[2], s[3])
  end
  return table.concat(out)
end
-- No MIDI_Sort: the text is sorted, and REAPER would put selected controllers in front of all
-- others at their place, which tears an RPN apart when one part of it is selected
function E.write(tk, text)
  return r.MIDI_SetAllEvts(tk, text)
end
-- a region that refers to a .mid file: REAPER neither undoes nor saves changes of its notes, so
-- they come into the project first
function E.from_file(tk)
  local s = r.GetMediaItemTake_Source(tk)
  while s and r.GetMediaSourceParent(s) do
    s = r.GetMediaSourceParent(s)
  end
  return s and r.GetMediaSourceFileName(s) ~= "" or false
end
function E.own(tk)
  return (quantize().own(tk))
end
local function locked(it)
  return floor(r.GetMediaItemInfo_Value(it, "C_LOCK")) & 1 == 1 or on(1135) and on(40576)
end
E.locked = locked
local LOCKED = "This region is locked. Take the tick from Lock Time Position first."
-- An edit belongs to the project, the take and the events it began on. In the meantime the piano
-- roll, an action or Undo may have changed the take: the edit is laid on what is there
-- now, everything else stays as it is. nil when an edited event is not there any more as it was
E.GONE = "This was changed elsewhere in the meantime: the edit was left out."
function E.alive(o) -- Undo makes new takes: the same one by its number
  if not r.ValidatePtr2(0, o.tk, "MediaItem_Take*") then
    o.tk = r.GetMediaItemTakeByGUID(0, o.guid)
  end
  if not o.tk or not r.TakeIsMIDI(o.tk) then
    return false
  end
  o.it = r.GetMediaItemTake_Item(o.tk)
  -- ValidatePtr2 says yes to a take of any project that is open
  return r.GetItemProjectContext(o.it) == r.EnumProjects(-1)
end
local function face(n)
  return n.k .. n.t .. ":" .. (n.b or "") .. ":" .. n.m
end
function E.renew(o, new)
  if not E.alive(o) then
    return
  end
  if select(2, r.MIDI_GetAllEvts(o.tk, "")) == o.was then
    return o, new
  end
  local now, at, same, out = E.read(o.tk), {}, {}, {}
  for _, n in ipairs(now.rows) do
    local k = face(n)
    local l = at[k]
    if l then
      l[#l + 1] = n
    else
      at[k] = { n }
    end
  end
  for _, l in pairs(at) do
    l.i = 0
  end
  for _, n in ipairs(o.rows) do
    local l = at[face(n)]
    if l then
      l.i = l.i + 1
      same[n] = l[l.i]
    end
  end
  -- a selection only the list knows
  if o.text ~= o.was then
    local w = {}
    for _, n in ipairs(o.rows) do
      if n.f & 1 == 1 and same[n] then
        w[same[n]] = true
      end
    end
    E.select(now, w, true)
  end
  for n, e in pairs(new) do
    local y = n.new and n or same[n]
    -- only its selection
    local only = not n.new and e.f and (n.f ~ e.f) == 1
    for k in pairs(e) do
      if k ~= "f" then
        only = false
      end
    end
    if y then
      local z = {}
      for k, v in pairs(e) do
        z[k] = v
      end
      if e.f and not n.new then
        local c = n.f ~ e.f
        z.f = y.f & ~c | e.f & c
      end
      out[y] = z
      if max(z.t or y.t, z.b or 0) > now.stop or n.new and max(n.t + 1, n.b or 0) > now.stop then
        return
      end
    elseif not only then
      return
    end
  end
  return now, out
end
-- writes an edit into the project. Returns the take: it is a new one when the notes came out of a file
function E.commit(o, new)
  if not new or not next(new) then
    return false
  end
  local now
  now, new = E.renew(o, new)
  if not now then
    return false, E.GONE
  end
  if locked(now.it) then
    return false, LOCKED
  end
  local text = E.build(now, new)
  local tk = E.own(now.tk)
  E.write(tk, text)
  r.UpdateItemInProject(now.it)
  if tk == now.tk and select(2, r.MIDI_GetAllEvts(tk, "")) == now.was then
    return false
  end
  return tk
end
-- lines of the other lists as they are now, for an edit that began a while ago. nil when one of them is gone
function E.again(rows, what)
  local by, out = {}, {}
  local function key(x)
    return x.it and tostring(x.it) or x.id or what == "signature" and x.m or ("%.5f"):format(x.q)
  end
  for _, x in
    ipairs(
      what == "regions" and E.regions()
        or what == "marker" and E.markers()
        or what == "tempo" and E.tempos()
        or E.signatures()
    )
  do
    by[key(x)] = x
  end
  for i, x in ipairs(rows) do
    out[i] = by[key(x)]
    if not out[i] then
      return
    end
  end
  return out
end
-- wanted: {[row] = true}. here: only in o, not in the project. REAPER counts the selection of notes
-- as a change of the project (so does its piano roll, "Select events"):
-- without a step of its own the next command, whatever it is, makes a step "(Unknown action)", and Redo is lost
function E.select(o, wanted, here)
  local new, any = {}, false
  for _, n in ipairs(o.rows) do
    local f = n.f & ~1 | (wanted[n] and 1 or 0)
    if f ~= n.f then
      new[n] = { f = f }
      any = true
    end
  end
  if not any then
    return false
  end
  -- only the flags change: the stream keeps its length, no sorting, no new order
  local out, t = {}, 0
  for n, e in pairs(new) do
    n.f = e.f
  end
  for _, x in ipairs(o.all) do
    local n = x.row
    local f = n and n.f or x[2]
    x[2] = f
    out[#out + 1] = string.pack("<i4Bs4", x[1] - t, f, x[3])
    t = x[1]
  end
  local s = o.mark
  if s then
    out[#out + 1] = string.pack("<i4Bs4", max(0, s[1] - t), s[2], s[3])
  end
  o.text = table.concat(out)
  if not here then
    E.pass(o)
  end
  return true
end
-- a selection of the list into the project
function E.pass(o)
  if o.text == o.was then
    return false
  end
  o.was = o.text
  r.MIDI_SetAllEvts(o.tk, o.text)
  return true
end
-- new events. Lengths in ticks of the source
local FRESH = {
  note = { 0x90, 60, 80 },
  ctrl = { 0xB0, 1, 64 },
  bend = { 0xE0, 0, 64 },
  prog = { 0xC0, 0 },
  touch = { 0xD0, 64 },
  poly = { 0xA0, 60, 64 },
}
function E.new(o, kind, t, like)
  local n =
    { k = kind, t = max(0, min(round(t), o.stop - 1)), c = like and like.c or 0, f = 1, new = true }
  if kind == "sysex" then
    n.m = "\xF0\x7D\xF7"
  elseif kind == "text" then
    n.m = "\xFF\x01Text"
  else
    local b = { table.unpack(FRESH[kind]) }
    b[1] = b[1] | n.c
    n.m = string.char(table.unpack(b))
  end
  if kind == "note" then
    n.b = min(o.stop, n.t + max(1, round(E.ticks(o, E.q(o, n.t) + 0.25) - n.t)))
    n.off = string.char(0x80 | n.c, 60, 0)
  end
  return n
end
-- the clipboard: {q (from the first one), len (in quarter notes), row}
function E.copy(o, rows)
  local first = math.huge
  for _, n in ipairs(rows) do
    first = min(first, n.t)
  end
  local q0, l = E.q(o, first), { from = E.q(o, first) }
  for _, n in ipairs(rows) do
    l[#l + 1] = { q = E.q(o, n.t) - q0, len = n.b and E.q(o, n.b) - E.q(o, n.t), n = n }
  end
  return l
end
-- the edit that adds them; events that find no place in the region are not lost in silence: how
-- many
function E.paste(o, clip, q)
  -- in a later round of a loop: into the source
  local new, out = {}, 0
  local at = E.ticks(o, q)
  local back = o.loop
      and o.stop > 0
      and at >= o.stop
      and r.TimeMap2_QNToTime(0, q) < o.at + o.len
      and at // o.stop * o.stop
    or 0
  for _, n in ipairs(o.rows) do
    if n.f & 1 == 1 then
      new[n] = { f = n.f & ~1 }
    end
  end
  for i, x in ipairs(clip) do
    local t = round(E.ticks(o, q + x.q) - back)
    if t < 0 or t >= o.stop then
      out = out + 1
    else
      local n = {}
      for k, v in pairs(x.n) do
        n[k] = v
      end
      n.t, n.new, n.lost, n.f, n.order = t, true, nil, n.f | 1, i
      if x.len then
        n.b = min(o.stop, t + max(1, round(E.ticks(o, q + x.q + x.len) - E.ticks(o, q + x.q))))
      end
      new[n] = {}
    end
  end
  return new, out
end
-- to the nearest step of the grid, counted from the bar
function E.grid(o, rows, grid)
  local Q, new, out = quantize(), {}, 0
  for _, n in ipairs(rows) do
    local t = max(0, round(E.ticks(o, Q.place(E.q(o, n.t), { grid = grid, swing = 50 }))))
    if t >= o.stop then
      out = out + 1
    elseif t ~= n.t then
      new[n] = { t = t, b = n.b and min(o.stop, t + max(1, n.b - n.t)) }
    end
  end
  -- out: these stay, their step of the grid is the end of the region
  return new, out
end
function E.grids()
  return quantize().GRIDS
end
function E.doubles(o, rows) -- the same note twice at one place
  local seen, new = {}, {}
  for _, n in ipairs(rows) do
    local k = n.t .. n.k .. n.c .. ":" .. (n.k == "note" and n.m:byte(2) or n.m)
    if seen[k] then
      new[n] = { del = true }
    end
    seen[k] = true
  end
  return new
end
function E.hex(m)
  local o = {}
  for i = 1, #m do
    o[i] = ("%02X"):format(m:byte(i))
  end
  return table.concat(o, " ")
end
function E.from_hex(s) -- a SysEx message; F0 and F7 may be left out
  local o = {}
  if s:find("[^%x%s,]") then
    return
  end
  for v in s:gmatch("%x+") do
    if #v % 2 == 1 then
      v = "0" .. v
    end
    for b in v:gmatch("%x%x") do
      o[#o + 1] = tonumber(b, 16)
    end
  end
  if o[1] == 0xF0 then
    table.remove(o, 1)
  end
  if o[#o] == 0xF7 then
    table.remove(o)
  end
  if #o == 0 then
    return
  end
  for _, b in ipairs(o) do
    if b > 127 then
      return
    end
  end
  return "\xF0" .. string.char(table.unpack(o)) .. "\xF7"
end
-- the names of the MIDI standard, short. Each with its number: a list that counts by itself went wrong here once
E.CONTROL = {
  [0] = "Bank MSB",
  [1] = "Modulation",
  [2] = "Breath",
  [4] = "Foot Control",
  [5] = "Portam. Time",
  [6] = "Data MSB",
  [7] = "Volume",
  [8] = "Balance",
  [10] = "Pan",
  [11] = "Expression",
  [12] = "Effect 1",
  [13] = "Effect 2",
  [16] = "General 1",
  [17] = "General 2",
  [18] = "General 3",
  [19] = "General 4",
  [64] = "Sustain",
  [65] = "Portamento",
  [66] = "Sostenuto",
  [67] = "Soft Pedal",
  [68] = "Legato",
  [69] = "Hold 2",
  [70] = "Variation",
  [71] = "Resonance",
  [72] = "Release Time",
  [73] = "Attack Time",
  [74] = "Cutoff",
  [75] = "Decay Time",
  [76] = "Vibrato Rate",
  [77] = "Vibrato Depth",
  [78] = "Vibrato Delay",
  [79] = "Sound Ctrl 10",
  [80] = "General 5",
  [81] = "General 6",
  [82] = "General 7",
  [83] = "General 8",
  [84] = "Portam. Ctrl",
  [88] = "Fine Velocity",
  [91] = "Reverb",
  [92] = "Tremolo",
  [93] = "Chorus",
  [94] = "Detune",
  [95] = "Phaser",
  [96] = "Data +1",
  [97] = "Data -1",
  [98] = "NRPN LSB",
  [99] = "NRPN MSB",
  [100] = "RPN LSB",
  [101] = "RPN MSB",
  [120] = "All Sound Off",
  [121] = "Reset Ctrls",
  [122] = "Local Control",
  [123] = "All Notes Off",
  [124] = "Omni Off",
  [125] = "Omni On",
  [126] = "Mono On",
  [127] = "Poly On",
}
-- 32 to 63: the fine half of 0 to 31
for i = 0, 31 do
  local s = E.CONTROL[i]
  if s then
    E.CONTROL[i + 32] = s:gsub(" MSB$", "") .. " LSB"
  end
end

-- regions
-- -----------------------------------------------------------------------------------------------------------------------------------
local function qn(t)
  return r.TimeMap2_timeToQN(0, t)
end
local function time(q)
  return r.TimeMap2_QNToTime(0, q)
end
E.qn, E.time = qn, time
function E.regions(only) -- only: those of the selected tracks
  local o = {}
  for i = 0, r.CountMediaItems(0) - 1 do
    local it = r.GetMediaItem(0, i)
    local t = r.GetMediaItem_Track(it)
    if not only or r.IsTrackSelected(t) then
      local tk, at, len =
        r.GetActiveTake(it),
        r.GetMediaItemInfo_Value(it, "D_POSITION"),
        r.GetMediaItemInfo_Value(it, "D_LENGTH")
      o[#o + 1] = {
        it = it,
        tk = tk,
        track = t,
        tn = floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")),
        at = at,
        to = at + len,
        q = qn(at),
        e = qn(at + len),
        midi = tk and r.TakeIsMIDI(tk) or false,
        i = i,
        us = floor(at * 1e6 + 0.5),
      }
    end
  end
  table.sort(o, function(a, b)
    if a.us ~= b.us then
      return a.us < b.us
    end
    if a.tn ~= b.tn then
      return a.tn < b.tn
    end
    return a.i < b.i
  end)
  return o
end
function E.region_name(x)
  if x.tk and r.ValidatePtr2(0, x.tk, "MediaItem_Take*") then
    return r.GetTakeName(x.tk)
  end
  local _, s = r.GetSetMediaItemInfo_String(x.it, "P_NOTES", "", false)
  return s:match("^[^\r\n]*")
end
-- moves items or their ends by the steps of REAPER's nudge: automation goes along where REAPER is
-- set so. to: {{item, new time}}
local function nudge(to, what)
  local was, key, shift, even = {}, what == 0 and "D_POSITION" or "D_LENGTH", nil, true
  for _, x in ipairs(to) do
    x.d = x[2] - r.GetMediaItemInfo_Value(x[1], key)
    if shift and abs(x.d - shift) > 1e-9 then
      even = false
    end
    shift = shift or x.d
  end
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    was[#was + 1] = r.GetSelectedMediaItem(0, i)
  end
  local function go(d)
    if abs(d) > 1e-10 then
      r.ApplyNudge(0, 0, what, 1, abs(d), d < 0, 0)
    end
  end
  r.SelectAllMediaItems(0, false)
  local at = {}
  for i, x in ipairs(to) do
    at[i] = r.GetMediaItemInfo_Value(x[1], key)
  end
  if even then
    for _, x in ipairs(to) do
      r.SetMediaItemSelected(x[1], true)
    end
    go(shift)
  -- a tempo change lies between them: the same way in bars is not the same in seconds. Each by
  -- itself, without its group
  else
    local groups = on(1156)
    if groups then
      r.Main_OnCommand(1156, 0)
    end
    for _, x in ipairs(to) do
      r.SelectAllMediaItems(0, false)
      r.SetMediaItemSelected(x[1], true)
      go(x.d)
    end
    if groups then
      r.Main_OnCommand(1156, 0)
    end
  end
  -- exactly
  for _, x in ipairs(to) do
    if abs(r.GetMediaItemInfo_Value(x[1], key) - x[2]) < 1e-4 then
      r.SetMediaItemInfo_Value(x[1], key, x[2])
    end
  end
  r.SelectAllMediaItems(0, false)
  for _, it in ipairs(was) do
    r.SetMediaItemSelected(it, true)
  end
  for i, x in ipairs(to) do
    if abs(r.GetMediaItemInfo_Value(x[1], key) - at[i]) > 1e-9 then
      return true
    end
  end
  return false, "Nothing has changed: the region is in a group with a locked one."
end
local function held(rows)
  for _, x in ipairs(rows) do
    if locked(x.it) then
      return LOCKED
    end
  end
end
function E.move_regions(rows, d, how) -- d in quarter notes for the first one
  local bad = held(rows)
  if bad then
    return false, bad
  end
  local lead, to, any = rows[1], {}, false
  if not how then
    for _, x in ipairs(rows) do
      d = max(d, -x.q)
    end
  end
  for _, x in ipairs(rows) do
    local q = max(0, how == "same" and lead.q + d or x.q + d)
    if abs(q - x.q) > 1e-7 then
      any = true
      to[#to + 1] = { x.it, time(q) }
    end
  end
  if not any then
    return false
  end
  return nudge(to, 0)
end
function E.size_regions(rows, d, how)
  local bad = held(rows)
  if bad then
    return false, bad
  end
  local lead, to = rows[1], {}
  local function len(x)
    return x.e - x.q
  end
  if not how then
    for _, x in ipairs(rows) do
      d = max(d, min(0, 1 / 960 - len(x)))
    end
  end
  for _, x in ipairs(rows) do
    local l = max(1 / 960, how == "same" and len(lead) + d or len(x) + d)
    if abs(l - len(x)) > 1e-7 then
      to[#to + 1] = { x.it, time(x.q + l) - x.at }
    end
  end
  if #to == 0 then
    return false
  end
  return nudge(to, 3)
end
function E.name_region(x, s)
  if s == E.region_name(x) then
    return false
  end
  if x.tk then
    r.GetSetMediaItemTakeInfo_String(x.tk, "P_NAME", s, true)
  else
    r.GetSetMediaItemInfo_String(x.it, "P_NOTES", s, true)
  end
  return true
end
function E.mute_regions(rows, v)
  local any
  for _, x in ipairs(rows) do
    if r.GetMediaItemInfo_Value(x.it, "B_MUTE") ~= v then
      r.SetMediaItemInfo_Value(x.it, "B_MUTE", v)
      any = true
    end
  end
  return any or false
end
function E.delete_regions(rows)
  local bad = held(rows)
  if bad then
    return false, bad
  end
  for _, x in ipairs(rows) do
    r.DeleteTrackMediaItem(x.track, x.it)
  end
  return #rows > 0
end

-- markers
-- -----------------------------------------------------------------------------------------------------------------------------------
-- arrangement markers are REAPER's regions. A marker reaches to the next one
local function mark(id)
  return r.GetRegionOrMarker(0, -1, id)
end
local function value(m, k, v)
  if v then
    return r.SetRegionOrMarkerInfo_Value(0, m, k, v)
  end
  return r.GetRegionOrMarkerInfo_Value(0, m, k)
end
local function field(m, k, v)
  return select(2, r.GetSetRegionOrMarkerInfo_String(0, m, k, v or "", v ~= nil))
end
function E.markers()
  local o = {}
  for i = 0, r.GetNumRegionsOrMarkers(0) - 1 do
    local m = r.GetRegionOrMarker(0, i, "")
    local a, b, area = value(m, "D_STARTPOS"), value(m, "D_ENDPOS"), value(m, "B_ISREGION") == 1
    o[#o + 1] = {
      id = field(m, "GUID"),
      area = area,
      at = a,
      q = qn(a),
      to = area and b,
      e = area and qn(b),
      name = field(m, "P_NAME"),
      n = floor(value(m, "I_NUMBER")),
      c = floor(value(m, "I_DISPLAYEDCOLOR")),
      own = value(m, "I_CUSTOMCOLOR") ~= 0,
      sel = value(m, "B_UISEL") == 1,
      i = i,
    }
  end
  for _, m in ipairs(o) do
    m.us = floor(m.at * 1e6 + 0.5)
  end
  table.sort(o, function(a, b)
    if a.us ~= b.us then
      return a.us < b.us
    end
    if a.area ~= b.area then
      return a.area
    end
    return a.i < b.i
  end)
  local nxt
  for i = #o, 1, -1 do
    local x = o[i]
    if not x.area then
      x.e = nxt
      nxt = x.q
    end
  end
  return o
end
local function fixed(rows)
  for _, x in ipairs(rows) do
    if on(1135) and on(x.area and 40588 or 40591) then
      return (x.area and "Arrangement markers" or "Markers")
        .. " are locked in REAPER's lock settings."
    end
  end
end
-- the end first on the way to the right: REAPER swaps start and end when they cross
local function put_mark(m, a, b)
  if not b then
    value(m, "D_STARTPOS", a)
  elseif a > value(m, "D_STARTPOS") then
    value(m, "D_ENDPOS", b)
    value(m, "D_STARTPOS", a)
  else
    value(m, "D_STARTPOS", a)
    value(m, "D_ENDPOS", b)
  end
end
function E.move_markers(rows, d, how)
  local bad = fixed(rows)
  if bad then
    return false, bad
  end
  local lead, any = rows[1], false
  if not how then
    for _, x in ipairs(rows) do
      d = max(d, -x.q)
    end
  end
  for _, x in ipairs(rows) do
    local q = max(0, how == "same" and lead.q + d or x.q + d)
    if abs(q - x.q) > 1e-7 then
      any = true
      put_mark(mark(x.id), time(q), x.area and time(q + x.e - x.q))
    end
  end
  return any
end
function E.size_markers(rows, d, how)
  local list, any = {}, false
  for _, x in ipairs(rows) do
    if x.area then
      list[#list + 1] = x
    end
  end
  if #list == 0 then
    return false
  end
  local bad = fixed(list)
  if bad then
    return false, bad
  end
  local function len(x)
    return x.e - x.q
  end
  if not how then
    for _, x in ipairs(list) do
      d = max(d, min(0, 1 / 960 - len(x)))
    end
  end
  for _, x in ipairs(list) do
    local l = max(1 / 960, how == "same" and len(list[1]) + d or len(x) + d)
    if abs(l - len(x)) > 1e-7 then
      any = true
      value(mark(x.id), "D_ENDPOS", time(x.q + l))
    end
  end
  return any
end
function E.name_marker(x, s)
  if s == x.name then
    return false
  end
  field(mark(x.id), "P_NAME", s)
  return true
end
function E.color_markers(rows, native)
  local any = false
  for _, x in ipairs(rows) do
    local m = mark(x.id)
    if value(m, "I_CUSTOMCOLOR") ~= native then
      value(m, "I_CUSTOMCOLOR", native)
      any = true
    end
  end
  return any
end
function E.delete_markers(rows)
  local bad = fixed(rows)
  if bad then
    return false, bad
  end
  for _, x in ipairs(rows) do
    local m = mark(x.id)
    if m then
      r.DeleteProjectMarkerByIndex(0, floor(value(m, "I_INDEX")))
    end
  end
  return #rows > 0
end
-- to: an arrangement marker up to there. Returns its id
function E.new_marker(q, to)
  local had = {}
  for _, x in ipairs(E.markers()) do
    had[x.id] = true
    if not to and not x.area and abs(x.q - q) < 0.5 / 960 then
      return false, "There is already a marker here."
    end
  end
  if on(1135) and on(to and 40588 or 40591) then
    return false,
      (to and "Arrangement markers" or "Markers") .. " are locked in REAPER's lock settings."
  end
  r.AddProjectMarker2(0, to ~= nil, time(q), to and time(to) or 0, "", -1, 0)
  for _, x in ipairs(E.markers()) do
    if not had[x.id] then
      return x.id
    end
  end
  return false
end

-- tempo and time signature
-- ------------------------------------------------------------------------------------------------------------------
E.SLOW, E.FAST = 5, 960
-- flags of a marker: it sets the signature, it sets no tempo, what else belongs to a signature
-- (partial bar before it, metronome pattern, grid)
local SIG, ONLY, REST = 1, 2, 28
local function flags(i, v)
  return floor(r.GetSetTempoTimeSigMarkerFlag(0, i, v or 0, v ~= nil))
end
-- all markers as REAPER keeps them: {i, t, q, m (bar), b (beat, in beats of the bar), bpm, n, d,
-- line (a ramp to the next one), f (flags)}
local function map()
  local o = {}
  for i = 0, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, t, m, b, bpm, n, d, line = r.GetTempoTimeSigMarker(0, i)
    -- REAPER says 1e-11 for a marker on the bar line. Written back like that, the bar before gets a
    -- rest and all bars behind another number
    if b < 1e-6 then
      b = 0
    end
    o[#o + 1] =
      { i = i, t = t, q = qn(t), m = m, b = b, bpm = bpm, n = n, d = d, line = line, f = flags(i) }
  end
  return o
end
E.map = map
-- writes x again. n, d: 0 takes the signature away, nil leaves it as it is. f: new flags, REAPER
-- forgets some of them here
local function set(x, bpm, line, n, d, f)
  n, d = n or (x.f & SIG ~= 0 and x.n or 0), d or (x.f & SIG ~= 0 and x.d or 0)
  r.SetTempoTimeSigMarker(0, x.i, -1, x.m, x.b, bpm, n, d, line)
  f = f or x.f
  f = n == 0 and f & REST or f | SIG
  if flags(x.i) ~= f then
    flags(x.i, f)
  end
end
local function there(q)
  for _, x in ipairs(map()) do
    if abs(x.q - q) < 1e-4 then
      return x
    end
  end
end
local function spot(q)
  local m, a, _, beat = bar_of(q)
  local b = (q - a) / beat
  return m, abs(b) < 1e-7 and 0 or b
end
-- inside a ramp? The tempo there. REAPER breaks the ramp at a marker without tempo, so a signature
-- in it has to carry that value
local function ramp(q, but)
  local from, to
  for _, x in ipairs(map()) do
    if x.i ~= but and x.f & ONLY == 0 then
      if x.q < q - 1e-6 then
        from = x
      elseif not to then
        to = x
      end
    end
  end
  if from and from.line and to and to.q > q + 1e-6 then
    local t = time(q)
    return from.bpm + (to.bpm - from.bpm) * (t - from.t) / (to.t - from.t)
  end
  return nil, from and from.bpm or r.Master_GetTempo()
end
E.ramp = ramp
local FIRST = "The first %s belongs to the start of the project."
local function guard()
  if on(1135) and on(40594) then
    return "Tempo and time signature are locked in REAPER's lock settings."
  end
end
local function put_tempo(q, bpm, line)
  local x = there(q)
  if x then
    set(x, bpm, line, nil, nil, x.f & ~ONLY)
    return
  end
  local m, b = spot(q)
  r.SetTempoTimeSigMarker(0, -1, -1, m, b, bpm, 0, 0, line)
end
local function take_tempo(x) -- false: it has to stay
  if x.f & SIG == 0 then
    return r.DeleteTempoTimeSigMarker(0, x.i)
  end
  local inside, before = ramp(x.q, x.i)
  if inside then
    return false
  end
  set(x, before, false, nil, nil, x.f | ONLY)
  return true
end
local function put_sig(m, n, d, f) -- f: the flags it brings along from another place
  local q = info(m)
  local x = there(q)
  if x then
    set(x, x.bpm, x.line, n, d, x.f | (f or 0) & REST)
    return
  end
  local inside, before = ramp(q)
  r.SetTempoTimeSigMarker(0, -1, -1, m, 0, inside or before, n, d, inside ~= nil)
  x = there(q)
  if x then
    f = SIG | (f or 0) & REST | (inside and 0 or ONLY)
    if x.f ~= f then
      flags(x.i, f)
    end
  end
end
-- first made a tempo of the same value: deleted at once, what follows would keep its bar number and
-- move in the music
local function take_sig(x)
  set(x, x.bpm, x.line, 0, 0)
  if x.f & ONLY ~= 0 then
    r.DeleteTempoTimeSigMarker(0, x.i)
  end
end

function E.tempos() -- without markers: the tempo of the project
  local o = {}
  for _, x in ipairs(map()) do
    if x.f & ONLY == 0 then
      o[#o + 1] = x
    end
  end
  if #o == 0 then
    o[1] = { t = 0, q = 0, bpm = r.Master_GetTempo(), line = false }
  end
  o[1].first = true
  return o
end
-- the time base of the tempo map: 1 = beats, the other markers keep their bars, else they keep
-- their time. So that is how to find one again
local function still(x)
  local beats = config("tempoenvtimelock") == 1
  for _, y in ipairs(map()) do
    if beats and abs(y.q - x.q) < 1e-4 or not beats and abs(y.t - x.t) < 1e-7 then
      return y
    end
  end
end
function E.set_tempo(rows, d, how)
  local bad = guard()
  if bad then
    return false, bad
  end
  local lead, any = rows[1], false
  if not how then
    for _, x in ipairs(rows) do
      if d < 0 then
        d = max(d, min(0, E.SLOW - x.bpm))
      else
        d = min(d, max(0, E.FAST - x.bpm))
      end
    end
  end
  for _, x in ipairs(rows) do
    local v = max(E.SLOW, min(E.FAST, how == "same" and lead.bpm + d or x.bpm + d))
    if abs(v - x.bpm) > 1e-9 then
      any = true
      if not x.i then
        r.SetCurrentBPM(0, v, false)
      else
        local y = still(x)
        if y then
          set(y, v, y.line)
        end
      end
    end
  end
  return any
end
function E.set_curve(rows, line)
  local bad = guard()
  if bad then
    return false, bad
  end
  local any = false
  for _, x in ipairs(rows) do
    if x.i and x.line ~= line then
      local y = still(x)
      if y then
        set(y, y.bpm, line)
        any = true
      end
    end
  end
  return any
end
-- When a tempo passes a time signature, or a signature a tempo, REAPER can count wrong: in its
-- dialog too, bar 6 is typed and the marker stands in bar 7, or what stands behind gets another
-- bar. Here all come back to the bar and beat they should have. i: the marker that moves, m, b:
-- where to, part: SIG or ONLY (the tempo), the half that goes
local function face(x)
  return (x.f & SIG ~= 0 and x.n .. "/" .. x.d or "")
    .. (x.f & ONLY == 0 and (" %.4f"):format(x.bpm) or "")
end
local function places(i, m, b, part)
  -- the others keep their time, not their bars
  if config("tempoenvtimelock") ~= 1 then
    return
  end
  local l, at = {}, {}
  local function add(x, half, m, b)
    local k = ("%d %.5f"):format(m, b)
    local o = at[k] or { m = m, b = b, f = ONLY }
    if not at[k] then
      at[k] = o
      l[#l + 1] = o
    end
    if half == SIG then
      o.f, o.n, o.d = o.f | SIG, x.n, x.d
    else
      o.f, o.bpm = o.f & ~ONLY, x.bpm
    end
  end
  for _, x in ipairs(map()) do
    for _, half in ipairs({ SIG, ONLY }) do
      if half == SIG and x.f & SIG ~= 0 or half == ONLY and x.f & ONLY == 0 then
        if x.i == i and part == half then
          add(x, half, m, b)
        else
          add(x, half, x.m, x.b)
        end
      end
    end
  end
  table.sort(l, function(a, b)
    if a.m ~= b.m then
      return a.m < b.m
    end
    return a.b < b.b
  end)
  return l
end
local function settle(l)
  if not l then
    return
  end
  for _ = 1, 3 do
    local right = true
    -- too far on the right: from the first one on; too far on the left: from the last
    for way = 1, -1, -2 do
      for k = way > 0 and 1 or #l, way > 0 and #l or 1, way do
        local w, n, x = l[k], 0, nil
        for j = 1, k do
          if face(l[j]) == face(w) then
            n = n + 1
          end
        end
        for _, y in ipairs(map()) do
          if face(y) == face(w) then
            n = n - 1
            if n == 0 then
              x = y
              break
            end
          end
        end
        local d = x and (x.m ~= w.m and x.m - w.m or abs(x.b - w.b) > 1e-7 and x.b - w.b) or 0
        if d ~= 0 then
          right = false
        end
        if d * way > 0 then
          x.m, x.b = w.m, w.b
          set(x, x.bpm, x.line)
        end
      end
    end
    if right then
      return
    end
  end
end
-- one tempo to another place. A signature that stands with it stays, one that stands there takes it in
local function move_tempo(x, q)
  if x.f & SIG ~= 0 then
    if not take_tempo(x) then
      return false
    end
    put_tempo(q, x.bpm, x.line)
  elseif there(q) and there(q).i ~= x.i then
    put_tempo(q, x.bpm, x.line)
    r.DeleteTempoTimeSigMarker(0, still(x).i)
  else
    local m, b = spot(q)
    r.SetTempoTimeSigMarker(0, x.i, -1, m, b, x.bpm, 0, 0, x.line)
  end
  return true
end
local RAMP = "The time signature at this place lies inside a tempo ramp and needs its tempo there."
function E.move_tempos(rows, d, how) -- returns true and the new places
  local bad = guard()
  if bad then
    return false, bad
  end
  for _, x in ipairs(rows) do
    if x.first then
      return false, FIRST:format("tempo")
    end
  end
  if not how then
    for _, x in ipairs(rows) do
      d = max(d, 1 / 960 - x.q)
    end
  end
  local list, mine = {}, {}
  for _, x in ipairs(rows) do
    list[#list + 1] = { x = x, q = max(1 / 960, x.q + d) }
    mine[x.i] = true
  end
  if abs(d) < 1e-7 then
    return false
  end
  table.sort(list, function(a, b)
    if d > 0 then
      return a.q > b.q
    end
    return a.q < b.q
  end)
  for i, x in ipairs(list) do
    if x.x.f & SIG ~= 0 and ramp(x.x.q, x.x.i) then
      return false, RAMP
    end
    for _, y in ipairs(E.tempos()) do
      if not mine[y.i] and abs(y.q - x.q) < 1e-4 then
        return false, "There is already a tempo change at this place."
      end
    end
  end
  local beats = config("tempoenvtimelock") == 1
  for _, x in ipairs(list) do
    x.m, x.b = spot(x.q)
  end
  for _, x in ipairs(list) do
    local y = still(x.x)
    if y then
      local goal = places(y.i, x.m, x.b, ONLY)
      move_tempo(y, x.q)
      settle(goal)
      x.now = there(x.q)
    end
  end
  -- the others keep their time: moving one shifts the bars of those behind it. Once more from the
  -- first one
  if not beats and #list > 1 then
    table.sort(list, function(a, b)
      return a.q < b.q
    end)
    for _, x in ipairs(list) do
      local y = x.now and still(x.now)
      if y and abs(y.q - x.q) > 1e-7 then
        move_tempo(y, x.q)
      end
    end
  end
  local o = {}
  for i, x in ipairs(list) do
    o[i] = x.q
  end
  return true, o
end
function E.delete_tempos(rows)
  local bad = guard()
  if bad then
    return false, bad
  end
  local any, why = false, nil
  for i = #rows, 1, -1 do
    local x = rows[i]
    if x.first then
      why = FIRST:format("tempo")
    else
      local y = still(x)
      if y and take_tempo(y) then
        any = true
      else
        why = RAMP
      end
    end
  end
  return any, why
end
function E.new_tempo(q) -- with the tempo that is heard there
  local bad = guard()
  if bad then
    return false, bad
  end
  for _, x in ipairs(E.tempos()) do
    if abs(x.q - q) < 1e-4 then
      return false, "There is already a tempo change at this place."
    end
  end
  local inside, before = ramp(q)
  local ok = r.CountTempoTimeSigMarkers(0) > 0
  if not ok then
    local n, dd = r.TimeMap_GetTimeSigAtTime(0, 0)
    r.SetTempoTimeSigMarker(0, -1, -1, 0, 0, before, n, dd, false)
  end
  put_tempo(q, inside or before, inside ~= nil)
  return true, { q }
end
-- {q, m (bar), n, d}. The first one also when the project has no marker
function E.signatures()
  local o = {}
  for _, x in ipairs(map()) do
    if x.f & SIG ~= 0 then
      o[#o + 1] = x
    end
  end
  if not o[1] or o[1].q > 1e-6 then
    local n, d = r.TimeMap_GetTimeSigAtTime(0, 0)
    table.insert(o, 1, { t = 0, q = 0, m = 0, n = floor(n), d = floor(d) })
  end
  o[1].first = true
  return o
end
local function whole(d)
  return d == 1 or d == 2 or d == 4 or d == 8 or d == 16 or d == 32 or d == 64
end
-- the same for all rows; nil leaves the number as it is
function E.set_signature(rows, n, d)
  local bad = guard()
  if bad then
    return false, bad
  end
  local any = false
  local bars = {}
  for _, x in ipairs(rows) do
    bars[#bars + 1] =
      { m = x.m, first = x.first, n = max(1, min(255, n or x.n)), d = d or x.d, was = x }
  end
  -- the last one first: what follows a new signature can get another bar number
  table.sort(bars, function(a, b)
    return a.m > b.m
  end)
  for _, x in ipairs(bars) do
    if whole(x.d) and (x.n ~= x.was.n or x.d ~= x.was.d) then
      any = true
      if r.CountTempoTimeSigMarkers(0) == 0 then
        r.SetTempoTimeSigMarker(0, -1, -1, 0, 0, r.Master_GetTempo(), x.n, x.d, false)
      else
        put_sig(x.m, x.n, x.d)
      end
    end
  end
  return any
end
-- whole bars, REAPER knows a new signature only at a bar line
function E.move_signatures(rows, bars)
  local bad = guard()
  if bad then
    return false, bad
  end
  local taken, list = {}, {}
  for _, x in ipairs(E.signatures()) do
    taken[x.m] = true
  end
  for _, x in ipairs(rows) do
    if x.first then
      return false, FIRST:format("time signature")
    end
    bars = max(bars, 1 - x.m)
  end
  if bars == 0 then
    return false
  end
  for _, x in ipairs(rows) do
    taken[x.m] = nil
  end
  for i, x in ipairs(rows) do
    list[i] = { i = x.i, m = x.m + bars }
    if taken[x.m + bars] then
      return false, "There is already a time signature at this bar."
    end
  end
  table.sort(list, function(a, b)
    return a.m < b.m
  end)
  -- the marker is moved as a whole, as REAPER's dialog does it: what stands behind it keeps its bar
  -- and its flags. Its own tempo comes back to the old place, a tempo at the new one stays
  -- which marker stands where now
  local ids = {}
  for i = 1, r.CountTempoTimeSigMarkers(0) do
    ids[i] = i - 1
  end
  local function ids_of(id)
    for i, v in ipairs(ids) do
      if v == id then
        return i - 1
      end
    end
  end
  local function here(m, like) -- like: the nearest one with this signature
    local o
    for _, x in ipairs(map()) do
      if
        like
          and x.f & SIG ~= 0
          and x.n == like.n
          and x.d == like.d
          and (not o or abs(x.m - m) < abs(o.m - m))
        or not like and x.m == m and x.b == 0
      then
        o = x
      end
    end
    return o
  end
  for k = bars > 0 and #list or 1, bars > 0 and 1 or #list, bars > 0 and -1 or 1 do
    local x, at = list[k], nil
    local other, goal = here(x.m), places(ids_of(x.i), x.m, 0, SIG)
    if other then
      r.DeleteTempoTimeSigMarker(0, other.i)
      table.remove(ids, other.i + 1)
    end
    at = ids_of(x.i) + 1
    local y = map()[at]
    r.SetTempoTimeSigMarker(0, y.i, -1, x.m, 0, y.bpm, y.n, y.d, y.line)
    local z = here(x.m, y)
    table.remove(ids, at)
    table.insert(ids, z.i + 1, x.i)
    if y.f & ONLY == 0 then
      r.SetTempoTimeSigMarker(0, -1, -1, y.m, 0, y.bpm, 0, 0, y.line)
      table.insert(ids, here(y.m).i + 1, -1)
      z = here(x.m, y)
    end
    local inside, before = ramp(z.q, z.i)
    if other then
      set(z, other.bpm, other.line, nil, nil, y.f & ~ONLY)
    elseif inside then
      set(z, inside, true, nil, nil, y.f & ~ONLY)
    else
      set(z, before, false, nil, nil, y.f | ONLY)
    end
    settle(goal)
  end
  local o = {}
  for i, x in ipairs(list) do
    o[i] = x.m
  end
  return true, o
end
function E.delete_signatures(rows)
  local bad = guard()
  if bad then
    return false, bad
  end
  local any, why = false, nil
  for i = #rows, 1, -1 do
    local x = rows[i]
    if x.first then
      why = FIRST:format("time signature")
    else
      local y = there((info(x.m)))
      if y and y.f & SIG ~= 0 then
        take_sig(y)
        any = true
      end
    end
  end
  return any, why
end
-- at the bar of this place, with the signature that is valid there
function E.new_signature(q)
  local bad = guard()
  if bad then
    return false, bad
  end
  local m, a, _, _, n, d = bar_of(q)
  for _, x in ipairs(E.signatures()) do
    if x.m == m then
      return false, "There is already a time signature at this bar."
    end
  end
  if r.CountTempoTimeSigMarkers(0) == 0 then
    r.SetTempoTimeSigMarker(0, -1, -1, 0, 0, r.Master_GetTempo(), n, d, false)
  end
  put_sig(m, n, d)
  return true, { m }
end
-- the key of the project: the setting behind the key in the control bar (L.lcd_key in
-- reapertino_core.lua). As there it makes no undo step, REAPER's undo knows nothing of it
E.KEYS = {
  "C major",
  "Db major",
  "D major",
  "Eb major",
  "E major",
  "F major",
  "F# major",
  "G major",
  "Ab major",
  "A major",
  "Bb major",
  "B major",
  "C minor",
  "C# minor",
  "D minor",
  "Eb minor",
  "E minor",
  "F minor",
  "F# minor",
  "G minor",
  "G# minor",
  "A minor",
  "Bb minor",
  "B minor",
}
function E.key()
  local _, v = r.GetProjExtState(0, "ReaPertino", "key")
  return (tonumber(v) or 0) + 1
end
function E.set_key(i)
  if i ~= E.key() then
    r.SetProjExtState(0, "ReaPertino", "key", tostring(i - 1))
    r.MarkProjectDirty(0)
  end
end
return E
