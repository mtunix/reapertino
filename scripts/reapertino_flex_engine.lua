-- The engine of the Flex panel: which hit goes where, and the stretch markers that do it. No window
-- here, that is reapertino_panel_flex.lua; the hits come from
-- reapertino_flex_ear.lua. docs/development/flex.md has the rules and the words (base, point,
-- member, plan). (reapertino_flex.lua is only the command that opens it.)
--
-- The result is normal stretch markers of REAPER. What the user asked for is a text of the take
-- (P_EXT:reapertino_flex), it goes along with undo, copies and splits.
--
-- Times: in the document and in the plan project seconds. In the text places count from the
-- beginning of the region and at the speed of the take, as REAPER counts
-- its stretch markers: so they still fit after trimming, splitting, moving, another speed or another tempo.
--
-- How a plan is made: every point has a wish (its line, or where it is). The wishes are served in
-- this order: placed by hand, stays, quantised, keeps its distance to
-- another one. Within one of these groups the points get the places with the smallest (weighted)
-- sum of squares of the distances to their wishes that keep all limits.
-- There is always exactly one such answer, and when a wish moves a little the answer moves a
-- little, so nothing jumps while a slider is dragged.
local r = reaper
local F = {}
local KEY = "P_EXT:reapertino_flex"
-- the crossfade at the markers for a held sound, in seconds: a bass, keys, strings. Between the two
-- markers of an attack REAPER's short one makes the pitch wobble. Drums keep the short one
local HOLD = 0.025
local floor, ceil, max, min, abs, sqrt, huge =
  math.floor, math.ceil, math.max, math.min, math.abs, math.sqrt, math.huge
-- the smallest distance of two points, the limits of the stretching
local GAP, SQUEEZE, PULL = 0.010, 0.25, 4
-- so much behind each attack is never stretched, and this part of it before the attack where the
-- piece is pulled far. Measured, see flex.md
local BEHIND, LEAD = 0.040, 0.3
local TWIN = 0.001 -- points closer than this are one
-- so far from the remembered place a hit may be found again: with other members the ear may take
-- the attack of another microphone
local HAND = 0.010
-- places that differ by less are the same, a tenth of a sample
local SAME = 2e-6
local NEAR = SAME * 4 -- the same after REAPER has written and read it
-- the rank of a pin: after the hand, before all hits
local PIN = 1.5
local TURNS = { 1, PIN, 2, 3, 4, 5, 6 }
-- nearer than this to a cut edge a point does nothing any more
local CLOSE = 1e-5

-- settings
-- --------------------------------------------------------------------------------------------------------------
F.GRIDS = {
  "1/4",
  "1/8",
  "1/16",
  "1/32",
  "1/4T",
  "1/8T",
  "1/16T",
  "1/32T",
  "1/4D",
  "1/8D",
  "1/16D",
  "1/32D",
}
-- in quarters
local STEP = {}
for _, g in ipairs(F.GRIDS) do
  local n, x = g:match("^1/(%d+)(%a?)$")
  STEP[g] = 4 / tonumber(n) * (x == "T" and 2 / 3 or x == "D" and 1.5 or 1)
end
-- the lowest three bits of I_STRETCHFLAGS
F.SOUNDS =
  { { "precise", 5 }, { "default", 0 }, { "balanced", 1 }, { "tonal", 2 }, { "rhythmic", 4 } }
local BITS = {}
for _, q in ipairs(F.SOUNDS) do
  BITS[q[1]] = q[2]
end
local SOUND =
  { [0] = "default", "balanced", "tonal", "tonal", "rhythmic", "precise", "default", "default" }
-- for a region that Flex touches for the first time and whose sound nobody has chosen: nearest to
-- the original in all measurements, see flex.md
local BEST = "precise"
local RANGE = { swing = { 50, 75 }, strength = { 0, 100 }, leave = { 0, 60 }, sense = { 0, 100 } }
-- the sound is not in the text, it stands in the take itself
local ORDER = { "on", "quantize", "grid", "swing", "strength", "leave", "sense", "feel" }
function F.defaults()
  return {
    on = true,
    quantize = false,
    grid = "1/16",
    swing = 50,
    strength = 100,
    leave = 5,
    sense = 50,
    feel = false,
    sound = BEST,
  }
end
function F.can_swing(grid)
  return grid == "1/8" or grid == "1/16"
end

-- the grid
-- --------------------------------------------------------------------------------------------------------------
-- counted from the beginning of each bar, so 7/8 and triplets begin anew there and the last step of
-- a bar may be a short one
local function lines_of(set)
  local step = STEP[set.grid] or 0.25
  -- so much later comes every second line
  local late = F.can_swing(set.grid) and (max(50, min(75, set.swing or 50)) - 50) / 50 * step or 0
  return step, late
end
local function bar(m)
  local _, a, b, _, den = r.TimeMap_GetMeasureInfo(0, m)
  return a, b, 4 / (den and den > 0 and den or 4)
end
local function bar_at(t)
  local _, m = r.TimeMap2_timeToBeats(0, t)
  return m
end
function F.grid_lines(set, from, to)
  local o, step, late = {}, lines_of(set)
  local m = bar_at(from)
  while #o < 200000 do
    local a, b, beat = bar(m)
    if not a or b <= a or r.TimeMap2_QNToTime(0, a) > to + 1e-9 then
      break
    end
    for j = 0, floor((b - a) / step) + 1 do
      local q = j * step + (j % 2 == 1 and late or 0)
      if q >= b - a - 1e-6 then
        break
      end
      local t = r.TimeMap2_QNToTime(0, a + q)
      if t > to + 1e-9 then
        break
      end
      if t >= from - 1e-9 then
        local x = q / beat
        o[#o + 1] = { t, j == 0 and 1 or abs(x - floor(x + 0.5)) < 1e-6 and 2 or 3 }
      end
    end
    m = m + 1
  end
  return o
end
-- time to quarters and back, without asking REAPER thousands of times: between two tempo markers it
-- is a straight line. Not with a tempo that glides
local function clock()
  local n, T, Q, K = r.CountTempoTimeSigMarkers(0), {}, {}, {}
  local from_time, from_qn = r.TimeMap2_timeToQN, r.TimeMap2_QNToTime
  if n > 16 then
    return from_time, from_qn
  end
  for i = 0, n - 1 do
    local _, t, _, _, _, _, _, glides = r.GetTempoTimeSigMarker(0, i)
    if glides then
      return from_time, from_qn
    end
    if t > (T[#T] or 0) + 1e-9 then
      T[#T + 1] = t
    end
  end
  -- the tempo before the first marker is that of the project
  if (T[1] or 1) > 1e-9 then
    table.insert(T, 1, 0)
  end
  for i, t in ipairs(T) do
    Q[i] = from_time(0, t)
    K[i] = (from_time(0, T[i + 1] or t + 60) - Q[i]) / ((T[i + 1] or t + 60) - t)
  end
  local many = #T
  return function(_, t)
    local i = many
    while i > 1 and t < T[i] do
      i = i - 1
    end
    return Q[i] + (t - T[i]) * K[i]
  end, function(_, q)
    local i = many
    while i > 1 and q < Q[i] do
      i = i - 1
    end
    return T[i] + (q - Q[i]) / K[i]
  end
end
-- a function: time -> the time of the nearest line and a number that belongs to this line only
local function nearest(set)
  local QN, TIME = clock()
  local step, late = lines_of(set)
  local m, a, b
  local function at(j)
    return j % 2 == 1 and j * step + late or j * step
  end
  return function(t)
    local q = QN(0, t)
    if not a or q < a or q >= b then
      m = bar_at(t)
      a, b = bar(m)
    end
    local x = q - a
    local j = max(0, x // step | 0)
    if j > 0 and at(j) > x then
      j = j - 1
    end
    local n1, n2 = m * 65536 + j, m * 65536 + j + 1
    local q1, q2 = at(j), at(j + 1)
    if q2 >= b - a - 1e-6 then
      q2 = b - a
      n2 = (m + 1) * 65536
    end
    if q1 >= b - a - 1e-6 then
      q1 = b - a
      n1 = n2
    end
    local t1, t2 = TIME(0, a + q1), TIME(0, a + q2)
    if t - t1 <= t2 - t then
      return t1, n1, q
    end
    return t2, n2, q
  end
end

-- how markers bend time
-- -------------------------------------------------------------------------------------------------
-- a map is a list of {p, s, k}: place in the region, seconds in the source, slope of the piece
-- behind it; off = the source at 0 when there are none
-- the last marker that is not behind p, by field f; 0 = before the first
local function piece(map, p, f)
  local lo, hi = 0, #map
  while lo < hi do
    local m = (lo + hi + 1) // 2
    if map[m][f] <= p then
      lo = m
    else
      hi = m - 1
    end
  end
  return lo
end
local function bent(k)
  return max(-0.9999, min(0.9999, k or 0))
end
local function source_at(map, off, p)
  local n = #map
  if n == 0 then
    return off + p
  end
  local i = piece(map, p, 1)
  if i == 0 then
    return map[1][2] + p - map[1][1]
  end
  local a, b = map[i], map[i + 1]
  if not b then
    return a[2] + p - a[1]
  end
  local x, k = (p - a[1]) / (b[1] - a[1]), bent(a[3])
  return a[2] + (b[2] - a[2]) * x * (1 - k + k * x)
end
local function place_of(map, off, s)
  local n = #map
  if n == 0 then
    return s - off
  end
  local i = piece(map, s, 2)
  if i == 0 then
    return map[1][1] + s - map[1][2]
  end
  local a, b = map[i], map[i + 1]
  if not b then
    return a[1] + s - a[2]
  end
  local y, k = (s - a[2]) / (b[2] - a[2]), bent(a[3])
  return a[1] + (b[1] - a[1]) * 2 * y / (1 - k + sqrt((1 - k) ^ 2 + 4 * k * y))
end
-- a part of a bent piece is a bent piece again; its slope
local function slope_of(map, p1, p2)
  local i = piece(map, (p1 + p2) / 2, 1)
  local a, b = map[i], map[i + 1]
  if not a or not b or a[3] == 0 then
    return 0
  end
  if abs(p1 - a[1]) < 1e-9 and abs(p2 - b[1]) < 1e-9 then
    return a[3]
  end
  local w, k = b[1] - a[1], bent(a[3])
  local x1, x2 = max(0, min(1, (p1 - a[1]) / w)), max(0, min(1, (p2 - a[1]) / w))
  return k * (x2 - x1) / (1 - k + k * (x1 + x2))
end
function F.src(m, t0)
  return source_at(m.base, m.off, (t0 - m.pos) * m.rate)
end
function F.base(m, s)
  return m.pos + place_of(m.base, m.off, s) / m.rate
end

-- the text in the take
-- --------------------------------------------------------------------------------------------------
-- 1|settings|hand|base|written|edges|the rest|beats|pins|first|hits. Places in seconds times speed, from the beginning of the region
-- beats: the tempo under the region when it was written, as {place, quarters, slope}: with it a
-- tempo change is told from a change by somebody else.
-- pins, first: see F.read. hits: what the ear found, for the whole set: so a region that is alone
-- later, or a later version with another ear, still has the same plan
local function num(v)
  return v == floor(v) and abs(v) < 1e15 and ("%d"):format(v) or ("%.17g"):format(v)
end
local function short(v)
  return (("%.9f"):format(v):gsub("%.?0+$", ""))
end
local function map_text(map, f)
  local o = {}
  for i, q in ipairs(map) do
    o[i] = f(q[1]) .. ":" .. f(q[2]) .. (q[3] ~= 0 and ":" .. f(q[3]) or "")
  end
  return table.concat(o, ",")
end
local function map_of(s)
  local o = {}
  for one in s:gmatch("[^,]+") do
    local p, q, k = one:match("^([^:]+):([^:]+):?(.*)$")
    p, q = tonumber(p), tonumber(q)
    if not p or not q then
      return nil
    end
    o[#o + 1] = { p, q, tonumber(k) or 0 }
  end
  return o
end
local function set_text(set)
  local o = {}
  for i, k in ipairs(ORDER) do
    local v = set[k]
    o[i] = k
      .. "="
      .. (
        v == true and "yes"
        or v == false and "no"
        or type(v) == "number" and num(v)
        or tostring(v)
      )
  end
  return table.concat(o, ";")
end
local function set_of(s)
  local set = F.defaults()
  for k, v in s:gmatch("(%w+)=([^;]*)") do
    local n, a = tonumber(v), RANGE[k]
    if k == "on" or k == "quantize" or k == "feel" then
      set[k] = v == "yes"
    elseif k == "grid" then
      if STEP[v] then
        set.grid = v
      end
    elseif a and n then
      set[k] = max(a[1], min(a[2], n))
    end
  end
  return set
end
local function hand_text(hand, f) -- f: from seconds in the document to a place
  local o = {}
  for i, e in ipairs(hand) do
    o[i] = short(f(e.t))
      .. ":"
      .. (e.to and short(f(e.to)) or "-")
      .. ":"
      .. (e.gone and "g" or "")
      .. (e.own and "o" or "")
  end
  return table.concat(o, ",")
end
-- How much a hit counts, 0 to 1. The ear tells how loud it is within its own microphone (l, in dB):
-- a kick counts more than the hi-hat that comes just before, however
-- sudden that one is. Without it the strength decides
local function weight(h)
  return h.l and max(0, min(1, 1 + h.l / 25)) or max(0, min(1, h.v or 1))
end
-- hundred millionths of a second since the one before, strength in thousandths, weight if it is
-- another one
local function hits_text(hits, f)
  local o, last = {}, 0
  for i, h in ipairs(hits) do
    local t = floor(f(h.t) * 1e8 + 0.5)
    o[i] = ("%d.%d"):format(t - last, floor(max(0, min(1, h.v or 1)) * 1000 + 0.5))
      .. (h.l and (".%d"):format(floor(weight(h) * 1000 + 0.5)) or "")
    last = t
  end
  return table.concat(o, ",")
end
local function hits_of(s)
  local o, last = {}, 0
  for d, v, w in s:gmatch("(%-?%d+)%.(%d+)%.?(%d*)") do
    last = last + tonumber(d)
    o[#o + 1] =
      { t = last / 1e8, v = tonumber(v) / 1000, l = tonumber(w) and (tonumber(w) / 1000 - 1) * 25 }
  end
  return o
end
-- the same regions are read again and again. Nobody writes into these
local parsed, texts = {}, 0
local parse_text
local function parse(s)
  if s == "" then
    return nil
  end
  local k = parsed[s]
  if not k then
    if texts > 200 then
      parsed, texts = {}, 0
    end
    k = { parse_text(s) }
    parsed[s] = k
    texts = texts + 1
  end
  return k[1], k[2]
end
function parse_text(s)
  local v = tonumber(s:match("^(%d+)|"))
  if v and v > 1 then
    return nil, true
  end
  local f = {}
  for x in (s .. "|"):gmatch("([^|]*)|") do
    f[#f + 1] = x
  end
  if #f < 7 or f[1] ~= "1" then
    return nil
  end
  local o = {
    set = set_of(f[2]),
    hand = {},
    base = map_of(f[4]),
    written = map_of(f[5]),
    edges = {},
    beats = map_of(f[8] or "") or {},
    pins = map_of(f[9] or "") or {},
    hits = hits_of(f[11] or ""),
  }
  for one in f[3]:gmatch("[^,]+") do
    local t, to, l = one:match("^([^:]+):([^:]+):(%a*)$")
    t = tonumber(t)
    if t then
      o.hand[#o.hand + 1] = {
        t = t,
        to = tonumber(to),
        gone = l:find("g") and true or nil,
        own = l:find("o") and true or nil,
      }
    end
  end
  for e in f[6]:gmatch("[^:]+") do
    o.edges[#o.edges + 1] = tonumber(e)
  end
  for k, n in f[7]:gmatch("(%w+)=([^;]*)") do
    if k == "id" or k == "me" or k == "track" then
      o[k] = n
    elseif k == "ends" or k == "part" then
      local z = {}
      for e in n:gmatch("[^:]+") do
        z[#z + 1] = tonumber(e)
      end
      o[k] = #z >= 4 and z or nil
    else
      o[k] = tonumber(n)
    end
  end
  if
    not (
      o.base
      and o.written
      and #o.edges == 4
      and o.off
      and o.scale
      and o.flags
      and o.pos
      and o.len
      and o.start
    )
  then
    return nil
  end
  local off, g, map = (f[10] or ""):match("^([^;]+);([^;]+);(.*)$")
  if tonumber(off) and tonumber(g) then
    o.first = { map = map_of(map) or {}, off = tonumber(off), g = tonumber(g) }
  end
  return o
end

-- reading
-- ---------------------------------------------------------------------------------------------------------------
local function copy(map)
  local o = {}
  for i, q in ipairs(map) do
    o[i] = { q[1], q[2], q[3] }
  end
  return o
end
-- the same place in a loop, as near to 0 as possible
local function around(d, size)
  return d - floor(d / size + 0.5) * size
end
local function on(id)
  return r.GetToggleCommandState(id) == 1
end
-- the markers of a take, in order. REAPER itself leaves the same one twice at times. Second value:
-- true when they play the sound backwards or not at all somewhere in
-- the region. Outside of it nobody hears that, such markers are left out. Third: true when there is
-- one that is no number
local function markers(tk, size)
  local all, o, broken = {}, {}, false
  for i = 0, r.GetTakeNumStretchMarkers(tk) - 1 do
    local _, p, s = r.GetTakeStretchMarker(tk, i)
    local k = r.GetTakeStretchMarkerSlope(tk, i)
    -- where a marker is there twice, pulling the edge makes one without a place
    if p - p == 0 and s - s == 0 then
      all[#all + 1] = { p, s, k == k and k or 0 }
    else
      broken = true
    end
  end
  table.sort(all, function(a, b)
    if a[1] ~= b[1] then
      return a[1] < b[1]
    end
    return a[2] < b[2]
  end)
  local bad = false
  for _, q in ipairs(all) do
    local l = o[#o]
    -- before the region: only what fits to the first one in it counts
    while l and q[1] - l[1] >= 1e-6 and q[2] - l[2] < -1e-6 and q[1] <= 0 do
      o[#o] = nil
      l = o[#o]
    end
    if not l then
      o[1] = q
    elseif q[1] - l[1] < 1e-6 then
      if abs(q[2] - l[2]) < 1e-5 then
        l[3] = q[3]
      elseif l[1] <= 0 then
        o[#o] = q
      elseif l[1] < size then
        bad = true
      end
    elseif q[2] - l[2] < -1e-6 then
      if l[1] < size then
        bad = true
      end
    -- a sound that stands still goes on a tiny bit, or places could not be found again
    else
      if q[2] - l[2] < 1e-7 then
        q[2] = l[2] + 1e-7
      end
      o[#o + 1] = q
    end
  end
  return o, bad, broken
end
local function same_map(a, b)
  if #a ~= #b then
    return false
  end
  for i, q in ipairs(a) do
    local w = b[i]
    if
      abs(q[1] - w[1]) > NEAR
      or abs(q[2] - w[2]) > NEAR
      or abs((q[3] or 0) - (w[3] or 0)) > 1e-5
    then
      return false
    end
  end
  return true
end
-- a = what the plan wants, b = what is there: the same inside of the region, whatever else stands
-- there? wide: also where it could be pulled out to
local function same_sound(a, b, m, wide)
  if #a > 0 and same_map(a, b) then
    return true
  end
  local size = m.len * m.speed
  local places = { 0, size }
  for _, l in ipairs({ a, b }) do
    for i, q in ipairs(l) do
      local n = l[i + 1]
      places[#places + 1] = q[1]
      if n then
        places[#places + 1] = (q[1] + n[1]) / 2
      end
    end
  end
  for _, p in ipairs(places) do
    if wide or p >= 0 and p <= size then
      local d = (#a == 0 and m.off + p / m.scale or source_at(a, 0, p)) - source_at(b, m.start, p)
      if m.loop then
        d = around(d, m.size)
      end
      -- two samples
      if abs(d) > 4e-5 then
        return false
      end
    end
  end
  return true
end
local function info(it, tk) -- all of the region that matters here
  return {
    pos = r.GetMediaItemInfo_Value(it, "D_POSITION"),
    len = r.GetMediaItemInfo_Value(it, "D_LENGTH"),
    rate = r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE"),
    start = r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"),
    flags = floor(r.GetMediaItemTakeInfo_Value(tk, "I_STRETCHFLAGS")),
    loop = r.GetMediaItemInfo_Value(it, "B_LOOPSRC") == 1,
    fade = r.GetMediaItemTakeInfo_Value(tk, "F_STRETCHFADESIZE"),
  }
end
local function guid(x, track)
  return (
    (track and r.GetTrackGUID(x) or select(2, r.GetSetMediaItemInfo_String(x, "GUID", "", false))):gsub(
      "%W",
      ""
    )
  )
end
local function no_flex(it, tk) -- why this region cannot be flexed
  if not tk then
    return "This region is empty."
  end
  if r.TakeIsMIDI(tk) then
    return "This is a MIDI region. Flex works with audio regions."
  end
  local src = r.GetMediaItemTake_Source(tk)
  if not src then
    return "This region has no audio file."
  end
  local size, quarters = r.GetMediaSourceLength(src)
  if quarters then
    return "Flex works with audio regions only."
  end
  if not size or size <= 0 or r.GetMediaSourceNumChannels(src) < 1 then
    return "The audio file of this region cannot be read."
  end
  if r.GetMediaItemInfo_Value(it, "D_LENGTH") <= 0.001 then
    return "This region is too short."
  end
end

-- is that still what we wrote? --
-- Not the markers are compared but what they do in the region: REAPER adds some that change
-- nothing, at an edge or where the tempo changes. Three things happen to
-- them without anybody touching them: all are shifted (trimmed, split), shifted and scaled (another
-- tempo), or each stays on its beat (the tempo changes under the region).
-- Gives two functions, from an old place to the new one and back, and scale and shift when that is all
local function beats_under(m, from, to) -- the tempo now: a map from places to quarters
  local a, b, o = m.pos + from / m.speed, m.pos + to / m.speed, {}
  local at = { a }
  for i = max(0, r.FindTempoTimeSigMarker(0, a)), r.CountTempoTimeSigMarkers(0) - 1 do
    local _, t = r.GetTempoTimeSigMarker(0, i)
    if t >= b then
      break
    end
    if t > at[#at] + 1e-9 then
      at[#at + 1] = t
    end
  end
  at[#at + 1] = b
  local q0 = r.TimeMap2_timeToQN(0, m.pos)
  local function qn(t)
    return r.TimeMap2_timeToQN(0, t) - q0
  end
  for i, t in ipairs(at) do
    local n, k = at[i + 1], 0
    if n then
      local q, h, e = qn(t), qn((t + n) / 2), qn(n)
      k = e > q and (0.5 - (h - q) / (e - q)) * 4 or 0
      if abs(k) < 1e-9 then
        k = 0
      end
    end
    o[i] = { (t - m.pos) * m.speed, qn(t), k }
  end
  return o
end
-- by_beat: rather each on its beat, outside: see new()
local function following(q, m, by_beat, outside)
  local W, M, size = q.written, m.now, m.len * m.speed
  -- no markers: the start in the source tells how far the region was trimmed
  if #W == 0 then
    if #M > 0 then
      return
    end
    local d = q.start - m.start
    -- there it says only where in the loop. Trimmed at its place on the time line, or else the
    -- nearest
    if m.loop and m.size > 0 then
      local trim = (q.pos - m.pos) * m.speed
      d = abs(around(d - trim, m.size)) < 1e-5 and trim or around(d, m.size)
    end
    return function(p)
      return p + d
    end, function(p)
      return p - d
    end, 1, d
  end
  local pairs_, j = {}, 1 -- a marker keeps its place in the source
  for _, w in ipairs(W) do
    while M[j] and M[j][2] < w[2] - NEAR do
      j = j + 1
    end
    if M[j] and abs(M[j][2] - w[2]) <= NEAR then
      pairs_[#pairs_ + 1] = { w[1], M[j][1] }
      j = j + 1
    end
  end
  local n = #pairs_
  if n == 0 then
    return
  end
  local mid = pairs_[1]
  for _, c in ipairs(pairs_) do
    if abs(c[2] - size / 2) < abs(mid[2] - size / 2) then
      mid = c
    end
  end
  -- Where the tempo changes between two of our markers REAPER adds one of its own. When there was a
  -- change already, it divides by the quarters, though it had played on evenly
  local function turn(at, was, src, tol)
    local t = m.pos + at / m.speed
    local i = r.FindTempoTimeSigMarker(0, t + 1e-6)
    if i < 0 or abs(select(2, r.GetTempoTimeSigMarker(0, i)) - t) > 1e-6 then
      return false
    end
    local k = piece(W, was, 1)
    local e, f = W[k], W[k + 1]
    if not e or not f then
      return false
    end
    local b0, b1 = source_at(q.beats, 0, e[1]), source_at(q.beats, 0, f[1])
    return abs(
      source_at(W, 0, e[1] + (f[1] - e[1]) * (source_at(q.beats, 0, was) - b0) / (b1 - b0)) - src
    ) <= tol
  end
  local function fits(go, back, tol, bends)
    -- Pulled out beyond our outermost markers there is new sound. After another tempo it runs at
    -- its own speed there, or REAPER puts a marker at the new edge and goes on as steep as
    -- in the last piece: that is no change of ours
    local n = #W
    local first, final = go(W[1][1]), go(W[n][1])
    local function new(p)
      local e, f, at = W[1], W[2], first
      if p > final + 1e-5 then
        e, f, at = W[n], W[n - 1], final
      elseif p >= first - 1e-5 then
        return false
      end
      if not outside or n < 2 or p > 1e-5 and p < size - 1e-5 or abs(go(1) - go(0) - 1) < 1e-6 then
        return false
      end
      local s = source_at(M, 0, p) - e[2]
      return abs(s - (p - at)) < 3e-5 or abs(s - (p - at) * (f[2] - e[2]) / (go(f[1]) - at)) < 3e-5
    end
    for _, w in ipairs(W) do
      local p = go(w[1])
      if p >= -SAME and p <= size + SAME and abs(source_at(M, 0, p) - w[2]) > tol then
        return false
      end
    end
    for i, q2 in ipairs(M) do
      local e = M[i + 1]
      if
        q2[1] >= -SAME
        and q2[1] <= size + SAME
        and not new(q2[1])
        and abs(source_at(W, 0, back(q2[1])) - q2[2]) > tol
        and (bends or not turn(q2[1], back(q2[1]), q2[2], tol))
      then
        return false
      end
      if bends and e and e[1] > 0 and q2[1] < size then
        local p = (max(0, q2[1]) + min(size, e[1])) / 2
        if p > first and p < final and abs(source_at(W, 0, back(p)) - source_at(M, 0, p)) > tol then
          return false
        end
      end
    end
    return not bends
      or (new(0) or abs(source_at(W, 0, back(0)) - source_at(M, 0, 0)) <= tol)
        and (new(size) or abs(source_at(W, 0, back(size)) - source_at(M, 0, size)) <= tol)
  end
  local function line(a, d)
    local go, back =
      function(p)
        return a * p + d
      end, function(p)
        return (p - d) / a
      end
    if fits(go, back, NEAR, true) then
      return go, back, a, d
    end
  end
  local d = mid[2] - mid[1]
  -- one marker alone: trimmed, or moved by hand? Trimming changes the start as well
  if #W == 1 and abs(d) > SAME then
    local x = q.start - m.start - d
    if m.loop and m.size > 0 then
      x = around(x, m.size)
    end
    if abs(x) > 1e-5 then
      return
    end
  end
  -- REAPER and the text round a little: that must not add up
  if abs(d) < 1e-7 then
    d = 0
  end
  local go, back, a, s = line(1, d)
  if go and (n < 2 or not by_beat) then
    return go, back, a, s
  end
  if n < 2 then
    return
  end
  local on_beat, off_beat
  if #q.beats > 1 then
    local q0 = r.TimeMap2_timeToQN(0, m.pos + mid[2] / m.speed) - source_at(q.beats, 0, mid[1])
    on_beat = function(p)
      return (r.TimeMap2_QNToTime(0, q0 + source_at(q.beats, 0, p)) - m.pos) * m.speed
    end
    off_beat = function(p)
      return place_of(q.beats, 0, r.TimeMap2_timeToQN(0, m.pos + p / m.speed) - q0)
    end
    if not fits(on_beat, off_beat, 3e-5) then
      on_beat = nil
    end
  end
  if by_beat then
    if on_beat then
      return on_beat, off_beat
    elseif go then
      return go, back, a, s
    end
  end
  local e, f = pairs_[1], pairs_[n]
  a = f[1] - e[1] > 1e-6 and (f[2] - e[2]) / (f[1] - e[1]) or 0
  if a > 1e-3 and (on_beat or n > 2 or abs(size - a * q.len) < 1e-4) then
    go, back, a, s = line(a, e[2] - a * e[1])
    if go then
      return go, back, a, s
    end
  end
  return on_beat, off_beat
end
-- only when nothing else fits, sound from outside may be there
local function follow(q, m, by_beat)
  local go, back, a, s = following(q, m, by_beat)
  if go or #q.written == 0 then
    return go, back, a, s
  end
  return following(q, m, by_beat, true)
end
-- somebody changed some of them: what most of them did, as scale and shift. How many of those that
-- bent something are still there
local function guess(q, m, W, straight)
  local c, j, M, n = {}, 1, m.now, 0
  for _, w in ipairs(W) do
    while M[j] and M[j][2] < w[2] - NEAR do
      j = j + 1
    end
    if M[j] and abs(M[j][2] - w[2]) <= NEAR then
      c[#c + 1] = { w[1], M[j][1] }
      j = j + 1
      if w.bent then
        n = n + 1
      end
    end
  end
  if #c == 0 then
    return 1, straight and q.start - m.start or 0, 0
  end
  local function middle(l)
    table.sort(l)
    return l[(#l + 1) // 2]
  end
  local a, s = {}, {}
  for i = 2, #c do
    if c[i][1] - c[i - 1][1] > 1e-6 then
      a[#a + 1] = (c[i][2] - c[i - 1][2]) / (c[i][1] - c[i - 1][1])
    end
  end
  local k = #a > 0 and middle(a) or 1
  if k < 1e-3 or abs(k - 1) < 1e-4 then
    k = 1
  end
  for i, x in ipairs(c) do
    s[i] = x[2] - k * x[1]
  end
  return k, middle(s), n
end
-- the region as it was before Flex: {map, off, g}. Without markers the source at 0 and how much of
-- it goes by per place (1, or less after REAPER put a tempo change into markers of ours)
-- outside of its markers a region runs at its own speed. When the markers move apart with the
-- tempo, its edges a and b need one too, as REAPER gives them
local function edged(map, a, b)
  if #map > 0 and b > a then
    if map[1][1] > a + 1e-6 then
      table.insert(map, 1, { a, source_at(map, 0, a), 0 })
    end
    if map[#map][1] < b - 1e-6 then
      map[#map + 1] = { b, source_at(map, 0, b), 0 }
    end
  end
  return map
end
-- the base under the tempo of now
local function scaled(base, scale)
  local o = copy(base)
  for _, q in ipairs(o) do
    q[1] = q[1] * scale
  end
  return o
end
local function original(base, off, scale, first)
  return first or { map = scaled(base, scale), off = off, g = 1 / scale }
end
local function moved(first, a, d)
  for _, q in ipairs(first.map) do
    q[1] = q[1] * a + d
  end
  first.g = first.g / a
  first.off = first.off - first.g * d
  return first
end
-- did the markers bend anything
local function still_there(q)
  for _, w in ipairs(q.written) do
    if abs(source_at(q.base, q.off, w[1] / q.scale) - w[2]) > NEAR then
      return true
    end
  end
  return false
end
-- A tempo change inside of a region without markers: REAPER gives all of it one speed, from the
-- edges that it had then. So Remove Flex must know them. Ours, when it was trimmed or split
-- only after that. Was it trimmed before, REAPER has put a marker of its own at the new end. At a
-- new beginning there is none: that one goes with the end, or else it was before
-- the places now, those in the region as it was written, and whether it was surely trimmed before
local function edges_then(m, go, back)
  local W, M, size = m.mem.written, m.now, m.len * m.speed
  local n = #W
  local function now(w)
    for _, x in ipairs(M) do
      if abs(x[2] - w[2]) < NEAR then
        return x[1]
      end
    end
    return go(w[1])
  end
  local a, b, a0, b0, before = 0, size, back(0), back(size), nil
  local e, h = go(0), go(m.mem.len)
  if n > 1 then
    if abs(W[1][1]) < SAME then
      e = now(W[1])
    end
    if abs(W[n][1] - m.mem.len) < SAME then
      h = now(W[n])
    end
  end
  -- Only where the tempo changes inside of what is left of it, a missing marker says something
  local change = false
  for i, x in ipairs(beats_under(m, 0, size)) do
    change = change or i > 1 and x[1] > 1e-5 and x[1] < size - 1e-5
  end
  if h - size > 1e-5 and change then
    -- the last one of REAPER, not that at a tempo change
    for i = #M, 1, -1 do
      local x = M[i]
      if x[1] < size - 1e-5 then
        break
      end
      local ours = false
      for _, w in ipairs(W) do
        ours = ours or abs(w[2] - x[2]) < NEAR
      end
      if not ours then
        local i = r.FindTempoTimeSigMarker(0, m.pos + x[1] / m.speed + 1e-6)
        if
          x[1] < size + 1e-5
          or i < 0
          or abs(select(2, r.GetTempoTimeSigMarker(0, i)) - m.pos - x[1] / m.speed) > 1e-6
        then
          before = x
        end
      end
      if before or abs(x[1] - size) < 1e-5 then
        before = before or x
        break
      end
    end
    if before then
      b, b0 = before[1], place_of(W, 0, before[2])
    else
      a, a0, b, b0 = e, 0, h, m.mem.len
    end
  end
  return a, b, a0, b0, before
end
local function one_speed(m, f, go, back)
  local a, b, a0, b0 = edges_then(m, go, back)
  if b - a > 1e-4 then
    local s1, s2 = f.off + f.g * a0, f.off + f.g * b0
    f.g = (s2 - s1) / (b - a)
    f.off = s1 - f.g * a
  end
end
-- Takes what is remembered over to the region as it is now. m.at: from a remembered place to the
-- one now, m.base_at: the same for a place in the base. False: somebody else changed the markers
local function take_over(m, by_beat)
  local q = m.mem
  local go, back, a, d = follow(q, m, by_beat)
  m.bent = still_there(q)
  m.other = 1
  m.first = q.first and { map = copy(q.first.map), off = q.first.off, g = q.first.g }
  if a then
    m.scale = a * q.scale
    local s = d / m.scale
    m.rate = m.speed / m.scale
    m.base = copy(q.base)
    for _, x in ipairs(m.base) do
      x[1] = x[1] + s
    end
    -- the edges it had when the tempo changed: ours, or if it was trimmed before, where REAPER
    -- added markers
    if abs(a - 1) > 1e-6 then
      local lo, hi, k = d, a * q.len + d, 1
      for _, w in ipairs(m.now) do
        while q.written[k] and q.written[k][2] < w[2] - NEAR do
          k = k + 1
        end
        if not q.written[k] or q.written[k][2] > w[2] + NEAR then
          if w[1] < m.len * m.speed / 2 then
            lo = w[1]
          else
            hi = w[1]
          end
        end
      end
      edged(m.base, lo / m.scale, hi / m.scale)
      if m.first then
        edged(m.first.map, (lo - d) / a, (hi - d) / a)
      end
    end
    m.off = q.off - s
    if m.first then
      moved(m.first, a, d)
    end
    m.at = function(p)
      return p + s
    end
    m.base_at = m.at
    -- quarters in 10 ms, then and now
    local w = back(0)
    local then_ = #q.beats > 1 and source_at(q.beats, 0, w + 0.01) - source_at(q.beats, 0, w) or 0
    local now = r.TimeMap2_timeToQN(0, m.pos + 0.01 / m.speed) - r.TimeMap2_timeToQN(0, m.pos)
    local f = then_ > 0 and a * now / then_ or 1
    -- another tempo, but the markers did not go along (or another speed): the same place of the
    -- sound is another number of quarters
    if abs(f - 1) > 1e-3 then
      m.other = f
    end
    return true
  -- each on its beat: the base goes through the new tempo as well, bent where our markers are
  elseif go then
    local function old(p)
      return source_at(q.base, q.off, p / q.scale)
    end
    local at, o, b, W = {}, {}, {}, q.written
    local function add(p, place, src)
      at[#at + 1] = { place or go(p), src or old(p), 0, p }
    end
    local function was(src)
      return place_of(q.base, q.off, src) * q.scale
    end
    for _, w in ipairs(W) do
      add(was(w[2]))
    end
    for _, w in ipairs(q.base) do
      add(w[1] * q.scale)
    end
    -- with auto-stretch REAPER bends a region at each tempo change itself, between two markers of ours in proportion
    local size, changes = m.len * m.speed, {}
    if r.GetMediaItemInfo_Value(m.it, "C_AUTOSTRETCH") == 1 then
      for i, x in ipairs(beats_under(m, 0, size)) do
        if i > 1 and x[1] < size then
          local p = back(x[1])
          local src, k = source_at(m.now, 0, x[1]), piece(W, p, 1)
          local e, f = W[k], W[k + 1]
          changes[#changes + 1] = p
          if e and f then
            local a, b, c, d = go(e[1]), go(f[1]), go(was(e[2])), go(was(f[2]))
            add(was(src), c + (d - c) * (x[1] - a) / (b - a), src)
          else
            add(was(src))
          end
        end
      end
    end
    table.sort(at, function(e, f)
      return e[1] < f[1]
    end)
    for _, n in ipairs(at) do
      local l = o[#o]
      if not l or n[1] - l[1] > 1e-5 and n[2] - l[2] > 1e-5 then
        o[#o + 1] = n
      end
    end
    for i, n in ipairs(o) do
      if o[i + 1] then
        n[3] = slope_of(q.base, n[4] / q.scale, o[i + 1][4] / q.scale)
      end
    end
    for i, n in ipairs(o) do
      local l, e = b[#b], o[i + 1] -- not more bends than there are
      if
        not (
          l
          and e
          and l[3] == 0
          and n[3] == 0
          and abs(l[2] + (e[2] - l[2]) * (n[1] - l[1]) / (e[1] - l[1]) - n[2]) < 1e-7
        )
      then
        b[#b + 1] = { n[1], n[2], n[3] }
      end
    end
    local f = original(q.base, q.off, q.scale, m.first)
    if #f.map > 0 then
      local _, _, a, b, before = edges_then(m, go, back)
      if before then
        edged(f.map, a, b)
      else
        edged(f.map, 0, q.len)
      end
    end
    if #changes > 0 then
      local z, t = {}, { back(0), table.unpack(changes) }
      t[#t + 1] = back(size)
      for _, x in ipairs(f.map) do
        t[#t + 1] = x[1]
      end
      table.sort(t)
      for i, p in ipairs(t) do
        local s = #f.map > 0 and source_at(f.map, 0, p) or f.off + f.g * p
        local l = z[#z]
        if not l or p - l[4] > 1e-5 then
          if l then
            l[3] = slope_of(f.map, l[4], p)
          end
          z[#z + 1] = { go(p), s, 0, p }
        end
      end
      f.map = copy(z)
    elseif #f.map > 0 then
      for _, x in ipairs(f.map) do
        x[1] = go(x[1])
      end
    else
      one_speed(m, f, go, back)
    end
    m.first, m.scale, m.rate, m.base, m.off, m.on_beat = f, 1, m.speed, b, 0, true
    m.at = function(p)
      return go(p * q.scale)
    end
    m.base_at = function(p)
      return place_of(b, 0, old(p * q.scale))
    end
    return true
  end
  local W = {}
  for i, w in ipairs(q.written) do
    W[i] = { w[1], w[2], bent = abs(source_at(q.base, q.off, w[1] / q.scale) - w[2]) > NEAR }
  end
  local k, s, n = guess(q, m, W, true)
  -- there was nothing of ours in the region: whatever stands there now is how it is without Flex
  if not m.bent and not q.first then
    m.scale, m.rate, m.base, m.off = 1, m.speed, copy(m.now), m.start
    m.fresh = true
    m.at = function(p)
      return p * q.scale * k + s
    end
    m.base_at = function(p)
      return place_of(m.base, m.off, source_at(q.base, q.off, p))
    end
    return true
  end
  -- The original stays in the memory beside the new base, and Remove Flex brings it back. Only when
  -- none of the markers of Flex is there any more, the region is as somebody made it
  local f = original(q.base, q.off, q.scale, m.first)
  if #m.now > 0 and m.size > 0 then -- played backwards now?
    local T, size, all = {}, q.len, 0
    for i = #W, 1, -1 do
      local w = W[i]
      T[#T + 1] = { size - w[1], m.size - w[2], bent = w.bent }
      if w.bent then
        all = all + 1
      end
    end
    local k2, s2, n2 = guess(q, m, T, false)
    if n2 > n and n2 > all / 2 then
      local o = {}
      for i = #f.map, 1, -1 do
        local x, l = f.map[i], f.map[i - 1]
        o[#o + 1] = { size - x[1], m.size - x[2], l and -(l[3] or 0) or 0 }
      end
      f = { map = o, off = m.size - (f.off + f.g * size), g = f.g }
      k, s, n = k2, s2, n2
    end
  end
  if abs(k - 1) > 1e-6 then
    edged(f.map, 0, q.len)
  end
  m.first = n > 0 and moved(f, k, s) or nil
  m.gone = n == 0
  -- about where it is now, F.sets asks
  m.at = function(p)
    return (p * q.scale * k + s)
  end
  m.base_at = nil
  return false
end

-- a region as it stands in the project, or nothing and why it cannot be flexed
local function load(it)
  local tk = r.GetActiveTake(it)
  local why = no_flex(it, tk)
  if why then
    return nil, why
  end
  local m, bad, newer = info(it, tk), nil, nil
  m.it, m.tk, m.src = it, tk, r.GetMediaItemTake_Source(tk)
  m.size = r.GetMediaSourceLength(m.src)
  m.speed, m.scale = m.rate, 1
  m.now, bad, m.broken = markers(tk, m.len * m.speed)
  local _, s = r.GetSetMediaItemTakeInfo_String(tk, KEY, "", false)
  m.text = s
  m.mem, newer = parse(s)
  if newer then
    return nil, "This region was flexed with a newer version of ReaPertino."
  end
  -- somebody did that to our markers: a change like any other, or not even Remove Flex could help
  if bad and m.mem then
    bad = false
    m.broken = true
  end
  -- The stretch mode. before: the one without Flex. When somebody chose another one after Flex, it
  -- is his. play: the one for when the region is bent
  local q = m.mem
  local his = q and q.mode and q.mode ~= m.flags
  m.before = q and not his and q.flags or m.flags
  m.play = q and not his and q.play or (q or m.flags & 7 ~= 0) and m.flags or nil
  -- The crossfade at the markers, see HOLD, in the same way. plain: the one without Flex. chosen:
  -- somebody has set his own one after Flex, that stays
  local old = q and q.fade
  m.chosen = old and (old < 0 or abs(m.fade - HOLD) > 1e-6) or false
  m.plain = old and not m.chosen and old or m.fade
  if bad then
    return nil, "The stretch markers of this region play it backwards. Flex cannot work with them."
  end
  return m
end
-- the sound a set has: what the flexed ones have, or what somebody has chosen for one of them
local function sound_of(order)
  for _, m in ipairs(order) do
    if m.mem then
      return SOUND[m.play & 7]
    end
  end
  for _, m in ipairs(order) do
    if m.play then
      return SOUND[m.play & 7]
    end
  end
  -- a bent piece: REAPER is about 33 ms behind with the bend, so an early hit is heard up to 6 ms
  -- beside its marker. In its own sound the errors nearly cancel out
  -- More than twice as long: an attack is heard 10 ms too early as well, before the real one. In a
  -- region that is played slowly many pieces are that long
  for _, m in ipairs(order) do
    if m.speed < 0.75 then
      return "default"
    end
    for _, q in ipairs(m.now) do
      if q[3] ~= 0 then
        return "default"
      end
    end
  end
  return BEST
end
local function state_text(doc)
  return set_text(doc.set)
    .. ";"
    .. doc.set.sound
    .. "|"
    .. hand_text(doc.hand, function(t)
      return floor(t * 1e6 + 0.5) / 1e6
    end)
end
function F.read(items)
  local doc, seen, first =
    {
      members = {},
      hand = {},
      pins = {},
      gap = GAP,
      skipped = 0,
      added = 0,
      frozen = items and items.frozen or false,
      foreign = false,
      mixed = false,
    },
    {},
    nil
  for _, it in ipairs(items or {}) do
    if not seen[it] and r.ValidatePtr2(0, it, "MediaItem*") then
      seen[it] = true
      local m, why = load(it)
      if not m then
        first = first or why
        doc.skipped = doc.skipped + 1
      else
        doc.members[#doc.members + 1] = m
        for _, x in ipairs(items.added or {}) do
          if x == it then
            m.added = true
            doc.added = doc.added + 1
          end
        end
      end
    end
  end
  if #doc.members == 0 then
    return nil, first or "Select an audio region."
  end
  doc.lead = doc.members[1]
  -- Whichever region was selected first, the document is the same: the one that begins first
  -- counts, then the longer one, then the upper track
  local order = {}
  for i, m in ipairs(doc.members) do
    order[i] = m
    m.track = r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(m.it), "IP_TRACKNUMBER")
    m.nth = r.GetMediaItemInfo_Value(m.it, "IP_ITEMNUMBER")
  end
  table.sort(order, function(a, b)
    if abs(a.pos - b.pos) > SAME then
      return a.pos < b.pos
    end
    if abs(a.len - b.len) > SAME then
      return a.len > b.len
    end
    if a.track ~= b.track then
      return a.track < b.track
    end
    return a.nth < b.nth
  end)
  doc.order = order
  doc.pos = order[1].pos
  doc.stop = doc.pos
  for _, m in ipairs(order) do
    doc.stop = max(doc.stop, m.pos + m.len)
  end
  local owner
  for _, m in ipairs(order) do
    -- one of them is enough: only with the same base for all they stay in phase
    if m.mem then
      owner = owner or m
      if not take_over(m) then
        doc.foreign = true
      end
    else
      m.base, m.off = copy(m.now), m.start
    end
  end
  -- The tempo changes under one of them: then the bend counts for all, also for one that ends
  -- before it. Or the bases would not fit to each other
  local beat = false
  for _, m in ipairs(order) do
    beat = beat or m.on_beat
  end
  if beat and not doc.foreign then
    for _, m in ipairs(order) do
      if m.mem and m.bent and not m.on_beat then
        take_over(m, true)
      end
    end
  end
  if doc.foreign then
    for _, m in ipairs(order) do
      if m.mem and m.base_at then
        m.first = original(m.base, m.off, m.scale, m.first)
      end
      m.base, m.off, m.scale, m.rate = copy(m.now), m.start, 1, m.speed
    end
  end
  doc.set = owner and set_of(set_text(owner.mem.set)) or F.defaults()
  doc.set.sound = sound_of(order)
  doc.sound = doc.set.sound
  doc.edges = { doc.pos, doc.pos, doc.stop, doc.stop }
  doc.cut = { false, false }
  if owner and not doc.foreign then
    doc.behind = (owner.mem.behind or 0) * owner.other
  -- only where the sound runs at its own speed there is something to protect
  else
    doc.behind = BEHIND
      * 2
      * (r.TimeMap2_timeToQN(0, doc.pos + 0.5) - r.TimeMap2_timeToQN(0, doc.pos))
    for _, m in ipairs(order) do
      if abs(m.speed - 1) > 1e-6 then
        doc.behind = 0
      end
    end
  end
  if doc.foreign then
    doc.set.quantize = false
  elseif owner then
    -- when the tempo changes, the smallest distance goes along: or a hit that stands as near as it
    -- may would have to move
    doc.gap = (owner.mem.gap or GAP) * owner.scale / owner.mem.scale
    local function time(m, p)
      return m.pos + p / m.rate
    end
    local function hands(m)
      local o = {}
      for i, e in ipairs(m.mem.hand) do
        o[i] = {
          t = time(m, m.base_at(e.t)) - doc.pos,
          to = e.to and time(m, m.at(e.to)) - doc.pos,
          gone = e.gone,
          own = e.own,
        }
      end
      return o
    end
    doc.hand = hands(owner)
    local together, id = true, owner.mem.id
    for _, m in ipairs(order) do
      if
        not m.mem
        or m.fresh
        or m.mem.id ~= id
        or not m.mem.ends
        or abs(time(m, m.base_at(m.mem.ends[1])) - time(owner, owner.base_at(owner.mem.ends[1])))
          > TWIN
      then
        together = false
      end
      if m ~= owner then
        -- a tempo change inside of the regions bends them a little differently
        local near = m.on_beat and HAND or TWIN
        local l = m.mem and hands(m)
        local same = l and #l == #doc.hand and set_text(m.mem.set) == set_text(owner.mem.set)
        if same then
          for i, e in ipairs(l) do
            local w = doc.hand[i]
            if
              abs(e.t - w.t) > near
              or abs((e.to or 1e9) - (w.to or 1e9)) > near
              or e.gone ~= w.gone
              or e.own ~= w.own
            then
              same = false
            end
          end
        end
        if not same then
          doc.mixed = true
        end
      end
    end
    local k = owner.mem.ends
    -- the hits as they were heard when this was written
    if together and id and k and #owner.mem.hits > 0 then
      doc.id = id
      local l = {}
      for i, h in ipairs(owner.mem.hits) do
        l[i] = { t = time(owner, owner.base_at(h.t)), v = h.v, l = h.l }
      end
      doc.heard = {
        list = l,
        sense = owner.mem.set.sense,
        ends = {
          time(owner, owner.base_at(k[1])),
          time(owner, owner.at(k[2])),
          time(owner, owner.base_at(k[3])),
          time(owner, owner.at(k[4])),
        },
      }
    end
    -- An edge keeps the sound it has. Normally that is the one of the base; after a split or a cut
    -- between two moved hits it is a little off, and must stay so, or
    -- the two halves would not fit any more. Such an edge is a cut: hits beyond it are still known.
    -- When the edge was pulled out, the old one stays as a pin: a place that
    -- keeps the sound around it as it is. It is no point, and only the hand can push it away
    local e = owner.mem.edges
    local function edge(at, n, p_was, p_at, sign) -- at: the time of the edge
      local m
      for _, x in ipairs(order) do
        if x.mem and abs((n == 1 and x.pos or x.pos + x.len) - at) < SAME then
          m = m or x
        end
      end
      if not m then
        return at
      end
      local q = m.mem
      local here = (at - m.pos) * m.rate
      local was = m.at(q.edges[p_at])
      if abs(was - here) < NEAR then
        doc.cut[n] = (q.cut or 0) & n == n
        local t = time(m, m.base_at(q.edges[p_was]))
        return abs(t - at) < NEAR and at or t
      end
      doc.cut[n] = (here - was) * sign > 0
      if not m.bent then
        return at
      end
      local now = {}
      for i, x in ipairs(m.now) do
        now[i] = { x[1] / m.scale, x[2], x[3] }
      end
      local t = time(m, place_of(m.base, m.off, source_at(now, m.off, here)))
      return abs(t - at) < NEAR and at or t
    end
    local a, b = edge(doc.pos, 1, 1, 2, 1), edge(doc.stop, 2, 3, 4, -1)
    -- also beyond our limits: a slower tempo stretches further than we do
    if b - a > 1e-4 then
      doc.edges = { a, doc.pos, b, doc.stop }
    end
    if owner.bent then
      -- side: where the region goes on now, -1 before it, 1 behind it
      local function pin(t0, t1, side)
        if
          abs(t1 - doc.pos) > NEAR
          and abs(t1 - doc.stop) > NEAR
          and (doc.cut[1] or t1 > doc.pos + NEAR)
          and (doc.cut[2] or t1 < doc.stop - NEAR)
        then
          doc.pins[#doc.pins + 1] = { t0, t1, side }
        end
      end
      for _, q in ipairs(owner.mem.pins) do
        pin(time(owner, owner.base_at(q[1])), time(owner, owner.at(q[2])), q[3])
      end
      pin(time(owner, owner.base_at(e[1])), time(owner, owner.at(e[2])), -1)
      pin(time(owner, owner.base_at(e[3])), time(owner, owner.at(e[4])), 1)
      table.sort(doc.pins, function(x, y)
        return x[1] < y[1]
      end)
      local function piece_of(e, cut)
        return {
          {
            time(owner, owner.base_at(e[1])),
            time(owner, owner.at(e[2])),
            time(owner, owner.base_at(e[3])),
            time(owner, owner.at(e[4])),
          },
          cut & 1 == 1,
          cut & 2 == 2,
        }
      end
      doc.last = piece_of(e, owner.mem.cut or 0)
      local w = owner.mem.part
      if w and w[5] then
        doc.part = piece_of(w, w[5])
      end
    end
  end
  -- Is it a held sound? Decided once, at the first write that moves something, and it stays so.
  -- Only when there are others in the set now it is asked again
  if owner then
    doc.ring = owner.mem.ring
    for _, m in ipairs(order) do
      if not m.mem or m.mem.ring ~= doc.ring then
        doc.ring = nil
      end
    end
  end
  doc.asked = state_text(doc)
  return doc
end
-- Which regions belong together? Those of different tracks that sound at the same time, for more
-- than a tenth of a second or half of the shorter one, and so on through
-- others. Neighbours on one track never do, whatever their crossfade. What was flexed together
-- comes in by itself when only one of them is selected, or it would leave
-- the others behind: the same id, the same rule. A copy has the same id too, but it is another
-- region on another track: the copies of a set are a set of their own. Not the
-- ones that were moved away from the others or have no marker of Flex left: those are regions of
-- their own now. The locked ones do come in, F.blocked says it then.
-- A list of lists, in the order of the selection; second value: why the first one left out cannot
-- be flexed. A set has added = the regions that came in by themselves and
-- frozen = true when one of them is on a frozen track. As long as nothing changed it is the very
-- same list again: ask as often as you like. Afterwards, when their hits are
-- known, F.parts tells the microphones of one take from other players
-- so far from the others a region has been moved away
local AWAY = 0.1
-- what the user said: with=X, the regions with the same X are one take, or apart=X, they are and no
-- other one belongs to them. Stays when Flex is removed
local WORD = "P_EXT:reapertino_flex_take"
local last_sets, last_parts
local function word_of(it)
  local _, s = r.GetSetMediaItemInfo_String(it, WORD, "", false)
  local k, x = (s or ""):match("^(%a+)=(%w+)$")
  return k, x
end
-- true: together, false: apart, nil: nobody said anything
local function word(k1, x1, k2, x2)
  if x1 and x1 == x2 then
    return true
  end
  if k1 == "apart" or k2 == "apart" then
    return false
  end
end
local function id_of(it)
  local tk = r.GetActiveTake(it)
  if not tk then
    return
  end
  local _, s = r.GetSetMediaItemTakeInfo_String(tk, KEY, "", false)
  return s ~= "" and s:match("[|;]id=(%w+)") or nil
end
-- the time at which its set begins, and how many there were
local function begins(it)
  local m = load(it)
  if not m or not m.mem or not m.mem.ends then
    return
  end
  local ok = take_over(m)
  if m.gone then
    return
  end
  if ok then
    return m.pos + m.base_at(m.mem.ends[1]) / m.rate, m.mem.of
  end
  return m.pos + m.at(m.mem.ends[1]) / m.speed, m.mem.of
end
-- Which ones with the same id are the regions themselves, and which are copies? Two that come from
-- the same region and sound at the same time: one is a copy. The one that
-- kept its number and its track is the region itself. The other pieces of a split sound at another
-- time, so they are not copies. Several copies: the first one of each region is
-- one set, the second ones the next, in the order of the tracks. Writes kin into each: the same kin, the same set
local function kin_of(L)
  local sorted, sets = {}, {}
  for _, x in ipairs(L) do
    if x.id then
      local _, s = r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(x.it), KEY, "", false)
      x.me = s:match(";me=(%w+)")
      x.rank = (x.me == guid(x.it) and 0 or 1)
        + (s:match(";track=(%w+)") == guid(x.track, true) and 0 or 2)
      x.nr = r.GetMediaTrackInfo_Value(x.track, "IP_TRACKNUMBER")
      sorted[#sorted + 1] = x
    end
  end
  table.sort(sorted, function(p, q)
    if p.rank ~= q.rank then
      return p.rank < q.rank
    end
    if p.nr ~= q.nr then
      return p.nr < q.nr
    end
    if p.a ~= q.a then
      return p.a < q.a
    end
    return p.n < q.n
  end)
  for _, x in ipairs(sorted) do
    local n, twice = -1, nil
    repeat
      n = n + 1
      twice = false
      x.kin = x.id .. "/" .. n
      sets[x.kin] = sets[x.kin] or {}
      for _, y in ipairs(sets[x.kin]) do
        if
          x.me
          and y.me == x.me
          and min(x.b, y.b) - max(x.a, y.a) > min(x.b - x.a, y.b - y.a) / 2
        then
          twice = true
        end
      end
    until not twice
    table.insert(sets[x.kin], x)
  end
end
-- is one more of this set in the frozen part of a track? Only asked when one is missing
local function frozen_with(set)
  local id = set.kin:match("^%w+")
  for i = 0, r.CountTracks(0) - 1 do
    local t = r.GetTrack(0, i)
    if r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT") > 0 then
      local _, s = r.GetTrackStateChunk(t, "", false)
      local at = s:find("id=" .. id, 1, true) and s:find("<ITEM", 1, true)
      while at do
        local next_one = s:find("<ITEM", at + 5, true)
        local one = s:sub(at, (next_one or #s + 1) - 1)
        at = next_one
        if one:find("id=" .. id, 1, true) then
          local pos, len, me =
            tonumber(one:match("POSITION ([%d%.%-]+)")),
            tonumber(one:match("LENGTH ([%d%.]+)")),
            one:match(";me=(%w+)")
          -- one that sounds at another time, or comes from a region that is here, is only a copy
          if pos and len and pos < set.b and pos + len > set.a and not (me and set.from[me]) then
            return true
          end
        end
      end
    end
  end
  return false
end
local function close(x, y) -- do they sound together for long enough?
  local both = min(x.b, y.b) - max(x.a, y.a)
  return x.track ~= y.track and (both > 0.1 + 1e-9 or both >= min(x.b - x.a, y.b - y.a) / 2 - 1e-9)
end
local function region(it, n)
  local a = r.GetMediaItemInfo_Value(it, "D_POSITION")
  return {
    it = it,
    a = a,
    b = a + r.GetMediaItemInfo_Value(it, "D_LENGTH"),
    track = r.GetMediaItemTrack(it),
    n = n,
    id = id_of(it),
  }
end
function F.sets(items)
  local stamp = { r.EnumProjects(-1), r.GetProjectStateChangeCount(0) }
  local function add(it)
    if r.ValidatePtr2(0, it, "MediaItem*") then
      for _, v in ipairs({
        it,
        r.GetMediaItemInfo_Value(it, "D_POSITION"),
        r.GetMediaItemInfo_Value(it, "D_LENGTH"),
        r.GetActiveTake(it) or false,
      }) do
        stamp[#stamp + 1] = v
      end
    end
  end
  for _, it in ipairs(items or {}) do
    add(it)
  end
  if last_sets then
    for _, s in ipairs(last_sets.sets) do
      for _, it in ipairs(s.added) do
        add(it)
      end
    end
  end
  if last_sets and #last_sets.stamp == #stamp then
    local same = true
    for i, v in ipairs(stamp) do
      if last_sets.stamp[i] ~= v then
        same = false
        break
      end
    end
    if same then
      return last_sets.sets, last_sets.why
    end
  end
  local L, seen, why, ids = {}, {}, nil, {}
  local function take(it, chosen)
    local x = region(it, #L + 1)
    x.chosen = chosen
    x.word, x.take = word_of(it)
    L[#L + 1] = x
    return x
  end
  for _, it in ipairs(items or {}) do
    if not seen[it] and r.ValidatePtr2(0, it, "MediaItem*") then
      seen[it] = true
      local no = no_flex(it, r.GetActiveTake(it))
      if no then
        why = why or no
      else
        local x = take(it, true)
        if x.id then
          ids[x.id] = true
        end
      end
    end
  end
  if next(ids) then
    for i = 0, r.CountMediaItems(0) - 1 do
      local it = r.GetMediaItem(0, i)
      if not seen[it] then
        local id = id_of(it)
        if id and ids[id] and not no_flex(it, r.GetActiveTake(it)) then
          take(it, false)
        end
      end
    end
  end
  kin_of(L)
  for _, x in ipairs(L) do
    if x.id then
      x.from, x.of = begins(x.it)
    end
  end
  local up = {}
  for i = 1, #L do
    up[i] = i
  end
  local function top(i)
    while up[i] ~= i do
      up[i] = up[up[i]]
      i = up[i]
    end
    return i
  end
  local S = { table.unpack(L) }
  table.sort(S, function(p, q)
    if p.a ~= q.a then
      return p.a < q.a
    end
    return p.n < q.n
  end)
  local open = {} -- those that still sound where the next one begins
  for _, x in ipairs(S) do
    local still = { x }
    for _, y in ipairs(open) do
      if y.b > x.a then
        still[#still + 1] = y
        if
          close(x, y)
          and word(x.word, x.take, y.word, y.take) ~= false
          and (
            x.chosen and y.chosen
            or x.from and y.from and x.kin == y.kin and abs(x.from - y.from) < AWAY
          )
        then
          -- the first selected one leads
          local i, j = top(x.n), top(y.n)
          up[max(i, j)] = min(i, j)
        end
      end
    end
    open = still
  end
  local o, set = {}, {}
  -- the selected ones are first in L
  for i, x in ipairs(L) do
    local k = top(i)
    local z = set[k]
    if not z and x.chosen then
      z = { added = {}, frozen = false, a = x.a, b = x.b, from = {} }
      set[k] = z
      o[#o + 1] = z
    end
    if z then
      z[#z + 1] = x.it
      z.a, z.b = min(z.a, x.a), max(z.b, x.b)
      if not x.chosen then
        z.added[#z.added + 1] = x.it
      end
      if x.of and x.kin then
        z.kin = z.kin or x.kin
        if x.me then
          z.from[x.me] = true
        end
        z.of = max(z.of or 0, x.of)
      end
    end
  end
  for _, z in ipairs(o) do
    if z.kin and #z < z.of then
      z.frozen = frozen_with(z)
    end
  end
  stamp = { stamp[1], stamp[2] }
  for _, it in ipairs(items or {}) do
    add(it)
  end
  for _, s in ipairs(o) do
    for _, it in ipairs(s.added) do
      add(it)
    end
  end
  last_sets = { stamp = stamp, sets = o, why = why }
  return o, why
end
-- Microphones of one take, or players? Their regions look the same, so first the hits decide: what
-- several microphones hear of one player comes with always the same lag, to a
-- millisecond or so. Two players are together by 10 ms at one time and by -5 at the next, however
-- well they play. But the limbs of a drummer are not together either, and where the
-- kick microphone hears mostly the kick and the overhead mostly the cymbals, a kit looks like two
-- players. So when the hits say "apart", the sound is asked: whoever hears the same
-- sound must move together, because only then does it break the phase to move apart. Wrongly
-- together only means that they get one time map, wrongly apart breaks the phase, and
-- nobody sees why: so it must be clear, and one microphone that agrees with one other of the group
-- is enough (kick with overhead, overhead with snare)
-- how far apart the same hit may be in two regions, how much the lag may vary
local NEAR_HIT, SAME_LAG = 0.025, 0.003
-- 1 one take, -1 two players, 0 hard to say; and how many hits it knows it from
local function lag(A, B)
  if #A > #B then
    A, B = B, A
  end
  local d, k = {}, 1
  for _, h in ipairs(A) do
    while B[k + 1] and abs(B[k + 1].t - h.t) <= abs(B[k].t - h.t) do
      k = k + 1
    end
    if B[k] and abs(B[k].t - h.t) < NEAR_HIT then
      d[#d + 1] = h.t - B[k].t
    end
  end
  local n = #d
  if n < 12 then
    return 0, n
  end
  table.sort(d)
  local most, j = 0, 1
  for i = 1, n do
    while d[i] - d[j] > SAME_LAG do
      j = j + 1
    end
    most = max(most, i - j + 1)
  end
  -- so many have the usual lag. Of one take 38 % and more, of players 20 to 33 %: measured, see
  -- flex.md
  local share = most / n
  return share > 0.27 + 1.15 / sqrt(n) and 1 or share < 0.28 and -1 or 0, n
end
-- Do two regions hear the same sound? Then every wave of it is in both, with one lag, and the
-- phases of all frequencies agree on that lag: a peak in the correlation of the phases,
-- however soft the one is in the other. Both are listened to where both have loud hits. 1 yes, -1
-- no, 0 cannot be told: too short, silent, no file. It takes some hundredths of a second,
-- so pause() is called in between; it also makes the call that it is given, see F.parts. Asked for
-- once: how two recordings hear each other does not change
-- windows of 1 s, 5 to 20 of them; the lag of microphones, that of one far away in the room, where
-- the noise of the correlation is measured, so many times the noise. Measured, see flex.md
local HEAR = {
  rate = 8000,
  size = 8192,
  most = 20,
  least = 5,
  early = 8,
  low = 60,
  high = 3500,
  near = 0.025,
  room = 0.05,
  far = 0.45,
  clear = 7.5,
}
local bled, asked = {}, 0
local function power(h)
  return 10 ^ (weight(h) * 2.5)
end
local function name_of(q)
  local f = r.GetMediaSourceFileName(q.src, "")
  return (f ~= "" and f or tostring(q.src)) .. ":" .. short(q.size)
end
local function bleed(m, n, A, B, pause)
  local N, H = HEAR.size, HEAR
  local key = ("%s|%s|%.3f"):format(
    name_of(m),
    name_of(n),
    F.src(m, m.pos) / m.rate - F.src(n, m.pos) / n.rate
  )
  if bled[key] then
    return bled[key]
  end
  local a, b, long = max(m.pos, n.pos), min(m.pos + m.len, n.pos + n.len), N / H.rate
  local function within(L)
    local o = {}
    for _, h in ipairs(L) do
      if h.t >= a and h.t < b then
        o[#o + 1] = h
      end
    end
    return o
  end
  A, B = within(A), within(B)
  local places = {}
  if #A > 0 and #B > 0 then
    local function loud(L, t)
      local sum = 0
      for _, h in ipairs(L) do
        if h.t >= t and h.t < t + long - 0.1 then
          sum = sum + power(h)
        end
      end
      return sum
    end
    for t = max(a, min(A[1].t, B[1].t) - 0.05), b - long, long / 2 do
      places[#places + 1] = { t, loud(A, t) * loud(B, t) }
    end
    table.sort(places, function(p, q)
      if p[2] ~= q[2] then
        return p[2] > q[2]
      end
      return p[1] < q[1]
    end)
  end
  local k0, k1 = ceil(H.low * long), floor(H.high * long)
  local sum = {}
  for k = 1, N do
    sum[k] = 0
  end
  local soft = {} -- a soft window, for one channel and for two
  -- The spectrum of a piece. REAPER gives the highest sample of each eight thousandth of a second,
  -- then all the lowest ones; two channels alternate. Nothing has to be added up in Lua:
  -- of two halves one behind the other every second line of the spectrum is that of their sum, and
  -- two channels that alternate are one signal of twice the rate
  local function spectrum(q, t)
    local s0, s1 = F.src(q, t), F.src(q, t + long)
    if q.loop and q.size > 0 then
      local d = floor(s0 / q.size) * q.size
      s0, s1 = s0 - d, s1 - d
    end
    local ch = min(2, r.GetMediaSourceNumChannels(q.src))
    local size = N * ch * 2
    if s1 <= s0 or s0 < 0 or s1 > q.size then
      return
    end
    if not soft[ch] then
      local w = r.new_array(size)
      soft[ch] = w
      local o = {}
      for i = 0, size - 1 do
        o[i + 1] = 0.5 - 0.5 * math.cos(2 * math.pi * (i // ch % N + 0.5) / N)
      end
      w.copy(o)
    end
    local x = r.new_array(size)
    if
      (
          pause(function()
            return r.PCM_Source_GetPeaks(q.src, N / (s1 - s0), s0, ch, N, 0, x)
          end) or 0
        )
        & 0xFFFFF
      < N
    then
      return
    end
    x.multiply(soft[ch])
    x.fft_real(size, true)
    return x.table(1, 4 * k1 + 2)
  end
  local many = 0
  -- of the peak of a lag that microphones can have, over the rest
  local function height()
    local x = r.new_array(N)
    x.copy(sum)
    x.ifft_real(N, true)
    local o = x.table()
    local near, room, far, top, wide, all, count =
      floor(H.near * H.rate), floor(H.room * H.rate), floor(H.far * H.rate), 0, 0, 0, 0
    for i = -far, far do
      local v = abs(o[i % N + 1])
      if abs(i) <= near then
        top = max(top, v)
      elseif abs(i) <= room then
        wide = max(wide, v)
      else
        all = all + v * v
        count = count + 1
      end
    end
    -- the more lags are looked at, the more there is by chance
    return all > 0 and max(top / sqrt(all / count), wide / sqrt(all / count) - 4) or 0
  end
  local answer = 0
  for i, p in ipairs(places) do
    -- clear already
    if many == H.most or i > 2 * H.most then
      break
    elseif many == H.early then
      local h = height()
      if h < 5 or h > 14 then
        break
      end
    end
    local x, y = spectrum(m, p[1]), spectrum(n, p[1])
    if x and y then
      local some = false
      for i = k0, k1 do
        local k, q = 2 * i + 1, 4 * i + 1
        local a, b, c, d = x[q], x[q + 1], y[q], y[q + 1]
        local e, f = a * c + b * d, b * c - a * d
        local g = sqrt(e * e + f * f)
        if g > 1e-12 then
          sum[k], sum[k + 1] = sum[k] + e / g, sum[k + 1] + f / g
          some = true
        end
      end
      if some then
        many = many + 1
      end
    end
    pause()
  end
  -- the more there is to hear, the higher a real one stands out
  if many >= H.least then
    answer = height() >= H.clear + many * 0.1 and 1 or -1
  end
  if asked > 2000 then
    bled, asked = {}, 0
  end
  bled[key] = answer
  asked = asked + 1
  pause()
  return answer
end
-- Is this something that holds its notes, like a bass, keys or strings? A drum is hit and dies
-- away, in every microphone of a kit and whatever cymbals ring in it: 80 to 160 ms after
-- the hit most of it is gone between 150 and 1500 Hz. Asked for the loud hits that have room behind
-- them, and what counts is the quarter of them that dies away most: a kit where only
-- toms or crashes ring is none of these. true, false, or nil when there are too few hits to tell.
-- The second answer says more: this is surely no drum, somebody plays notes. A long 808 kick and
-- the microphone of a room behind a hard compressor ring on just as well. But what rings in
-- a room is noise and no tone, and an 808 plays the same note again and again. So a player needs
-- both, a tone in what rings and other notes from hit to hit
local HELD = {
  rate = 8000,
  low = 150,
  high = 1500,
  room = 0.165,
  least = 12,
  most = 48,
  limit = -5,
  own = 0.02,
}
local NOTES = {
  size = 2048,
  from = 320,
  to = 1280,
  lines = 8,
  half = 3,
  bend = 0.3,
  tone = 0.48,
  same = 0.7,
  others = 0.25,
}
-- sounds: the samples of each hit, in the band of HELD, looked at from 20 to 140 ms after it. A
-- tone is a few lines in the spectrum: the 8 strongest ones hold half of it even when the loud ones
-- are bent down (.3), or else a
-- dark room would look like one too. The quarter of the hits with the least tone counts: .51 and
-- more for a bass, keys and strings, .45 at the most for a bus of crushed toms, .35 for a
-- crushed room, kit or snare. Two hits are the same note when their lines agree. Up to 6 % of the
-- hits of an 808 are another note than the most frequent one, 42 % and more of all players
local function plays(sounds, pause)
  local size, n = NOTES.size, NOTES.to - NOTES.from
  local x, step, z = r.new_array(size), HELD.rate / size, {}
  local k1, k2 = floor(HELD.low / step), ceil(HELD.high / step)
  local soft, share, L = {}, {}, {}
  for i = 1, n do
    soft[i] = 0.5 - 0.5 * math.cos(2 * math.pi * i / (n + 1))
  end
  for i = 1, size do
    z[i] = 0
  end
  for h, y in ipairs(sounds) do
    for i = 1, n do
      z[i] = y[NOTES.from + i] * soft[i]
    end
    x.copy(z)
    x.fft_real(size, true)
    local t, a, sum = x.table(1, 2 * k2 + 2), {}, 1e-30
    for k = k1, k2 do
      local v = (t[2 * k + 1] ^ 2 + t[2 * k + 2] ^ 2) ^ NOTES.bend
      a[k] = v
      sum = sum + v
    end
    local line, lines, power = {}, 0, 1e-30
    for _ = 1, NOTES.lines do
      local top = k1
      for k = k1, k2 do
        if a[k] > a[top] then
          top = k
        end
      end
      for k = max(k1, top - NOTES.half), min(k2, top + NOTES.half) do
        local v = a[k]
        if v > 0 then
          line[k] = v
          lines = lines + v
          power = power + v * v
          a[k] = 0
        end
      end
    end
    for k, v in pairs(line) do
      line[k] = v / sqrt(power)
    end
    share[h] = lines / sum
    L[h] = line
    pause()
  end
  table.sort(share)
  if share[(#share + 3) // 4] < NOTES.tone then
    return false
  end
  local notes, most = {}, 0 -- one hit of each note, and how often it comes
  for _, line in ipairs(L) do
    local best, near = nil, NOTES.same
    for _, q in ipairs(notes) do
      local v = 0
      for k, w in pairs(line) do
        v = v + w * (q.line[k] or 0)
      end
      if v >= near then
        best, near = q, v
      end
    end
    if not best then
      best = { line = line, count = 0 }
      notes[#notes + 1] = best
    end
    best.count = best.count + 1
    most = max(most, best.count)
  end
  pause()
  return #L - most >= NOTES.others * #L
end
local rung, told = {}, 0
local function held(m, hits, pause)
  local L = {}
  for i, h in ipairs(hits) do
    if weight(h) > 0.5 then
      L[#L + 1] = h
    end
  end
  local O = {}
  for i, h in ipairs(L) do
    if not L[i + 1] or L[i + 1].t - h.t >= HELD.room then
      O[#O + 1] = h
    end
  end
  if #O < HELD.least then
    return
  end
  local key = ("%s|%d|%.4f|%.4f"):format(name_of(m), #O, F.src(m, O[1].t), F.src(m, O[#O].t))
  local known = rung[key]
  if known then
    return known.held, known.plays
  end
  local ch, warm = min(2, r.GetMediaSourceNumChannels(m.src)), 160
  local size = warm + 1280
  -- a steep one, twice the usual (12 dB for each octave)
  local function filter(kind, f)
    local w = 2 * math.pi * f / HELD.rate
    local c, a = math.cos(w), math.sin(w) / math.sqrt(2)
    local b = kind == "low" and (1 - c) / 2 or (1 + c) / 2
    return {
      b / (1 + a),
      (kind == "low" and 2 or -2) * b / (1 + a),
      b / (1 + a),
      -2 * c / (1 + a),
      (1 - a) / (1 + a),
    }
  end
  local steps = {
    filter("high", HELD.low),
    filter("high", HELD.low),
    filter("low", HELD.high),
    filter("low", HELD.high),
  }
  local x, V, P, top = r.new_array(size * ch * 2), {}, {}, 0
  for k = 0, min(#O, HELD.most) - 1 do
    local h = O[floor(k * #O / min(#O, HELD.most)) + 1]
    local s = F.src(m, h.t)
    if m.loop and m.size > 0 then
      s = s % m.size
    end
    if
      s > warm / HELD.rate
      and (
            pause(function()
              return r.PCM_Source_GetPeaks(m.src, HELD.rate, s - warm / HELD.rate, ch, size, 0, x)
            end) or 0
          )
          & 0xFFFFF
        >= size
    then
      local t, y = x.table(), {}
      for i = 1, size do
        local v = 0
        for c = 1, ch do
          local at = (i - 1) * ch + c
          v = v + t[at] + t[size * ch + at]
        end
        y[i] = v
      end
      for _, q in ipairs(steps) do
        local b0, b1, b2, a1, a2 = q[1], q[2], q[3], q[4], q[5]
        local x1, x2, y1, y2 = 0, 0, 0, 0
        for i = 1, size do
          local v = y[i]
          local o = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
          x1, x2, y1, y2 = v, x1, o, y1
          y[i] = o
        end
      end
      -- ms
      local function power(from, to)
        local e = 0
        for i = warm + from * 8 + 1, warm + to * 8 do
          e = e + y[i] * y[i]
        end
        return e / (to - from)
      end
      local e, f = power(0, 40), power(80, 160)
      if e > 1e-12 and f - f == 0 then
        P[#P + 1] = { e, f, y }
        top = max(top, e)
      end
    end
    pause()
  end
  -- the others are hits of another drum
  local S = {}
  for _, q in ipairs(P) do
    if q[1] > top * HELD.own then
      V[#V + 1] = 10 * math.log(max(q[2], 1e-15) / q[1], 10)
      S[#S + 1] = q[3]
    end
  end
  if #V < HELD.least then
    return
  end
  table.sort(V)
  local answer = { held = V[(#V + 3) // 4] > HELD.limit }
  answer.plays = answer.held and plays(S, pause)
  if told > 2000 then
    rung, told = {}, 0
  end
  rung[key] = answer
  told = told + 1
  return answer.held, answer.plays
end
-- so many recordings are compared at most: between two groups, in one question
local MOST = { two = 4, all = 100 }
local function sorted_out(set, lists, job) -- runs as a coroutine
  local n, L, sure = #set, {}, {}
  local function pause(call)
    if call then
      return coroutine.yield(call)
    end
    while r.time_precise() > job.till do
      coroutine.yield(false)
    end
  end
  for i, it in ipairs(set) do
    L[i] = region(it, i)
    L[i].word, L[i].take = word_of(it)
    L[i].group = r.GetMediaItemInfo_Value(it, "I_GROUPID")
    sure[i] = {}
  end
  kin_of(L)
  for i = 1, n do
    for j = i + 1, n do
      local x, y = L[i], L[j]
      -- how surely one, from how many hits, sound together, compared by hits, by sound
      local v = word(x.word, x.take, y.word, y.take)
      local s = { 0, 0, close(x, y) }
      if v ~= nil then
        s[1] = v and 3 or -3
      -- flexed apart: put together, the work of the hand on one of them would be lost
      elseif x.kin and y.kin then
        s[1] = x.kin == y.kin and 2 or -3
      elseif x.group ~= 0 and x.group == y.group then
        s[1] = 2
      end
      sure[i][j] = s
    end
  end
  local function certain(i, j)
    return sure[min(i, j)][max(i, j)]
  end
  local function hits(i, j)
    local s = certain(i, j)
    if s[1] == 0 and not s[4] and s[3] then
      s[1], s[2] = lag(lists[min(i, j)] or {}, lists[max(i, j)] or {})
      s[4] = true
      pause()
    end
    return s
  end
  local doc, at, done = nil, {}, 0
  local function member(i)
    if not doc then
      doc = F.read(set) or { members = {} }
      for _, m in ipairs(doc.members) do
        at[m.it] = m
      end
    end
    return at[set[i]]
  end
  local function player(i) -- surely no drum
    local x = L[i]
    if x.plays == nil then
      local m = member(i)
      x.plays = m and select(2, held(m, lists[i] or {}, pause)) or false
    end
    return x.plays
  end
  local function sound(i, j) -- 1 one hears the other, -1 not, 0 cannot be told
    local s = certain(i, j)
    if s[1] == -1 and not s[5] then
      i, j = min(i, j), max(i, j)
      local x, y = member(i), member(j)
      s[5] = true
      done = done + 1
      s[6] = x and y and done <= MOST.all and bleed(x, y, lists[i], lists[j], pause) or 0
      if s[6] > 0 then
        s[1] = 1
      end
    end
    return s[1] > 0 and 1 or s[6]
  end
  -- Puts together what belongs together. Each turn knows more, and until the last one only what is
  -- clearly one is put together. strict: nothing but the hits and the sound says that
  -- they are players. Or else, and that is what Flex does by itself, one of the two must be
  -- something that no drum is: held notes, and not always the same
  local function sort(P, strict)
    local known = {} -- pairs of groups that were compared already
    -- how surely two groups are one: nil = not, or not yet
    local function between(p, q, turn)
      local best, no, many, open = 0, false, 0, {}
      for _, i in ipairs(p) do
        for _, j in ipairs(q) do
          local s = (turn == 1 and certain or hits)(i, j)
          if s[1] == -3 then
            return nil
          end
          best = max(best, s[1])
          many = many + s[2]
          if s[1] == -1 then
            open[#open + 1] = { i, j, s[2] }
          end
        end
      end
      if best > 0 then
        return best * 1e6 + many
      elseif turn < 3 then
        return nil
      end
      table.sort(open, function(x, y)
        if x[3] ~= y[3] then
          return x[3] > y[3]
        end
        if x[1] ~= y[1] then
          return x[1] < y[1]
        end
        return x[2] < y[2]
      end)
      for k = 1, min(MOST.two, #open) do
        local i, j = open[k][1], open[k][2]
        if strict or player(i) or player(j) then
          local v = sound(i, j)
          if v > 0 then
            return 1e6
          end
          no = no or v < 0 or strict
        end
      end
      return not no and many or nil
    end
    for turn = 1, 3 do
      local again = true
      while again and #P > 1 do
        again = false
        local top, a, b = nil, nil, nil
        for i = 1, #P do
          pause()
          for j = i + 1, #P do
            local name = table.concat(P[i], ",") .. "|" .. table.concat(P[j], ",") .. "|" .. turn
            local v = known[name]
            if v == nil then
              v = between(P[i], P[j], turn) or false
              known[name] = v
              job.far = 1 - 1 / (1 + done / n)
            end
            if v and (not top or v > top) then
              top, a, b = v, i, j
            end
          end
        end
        if top then
          for _, i in ipairs(P[b]) do
            table.insert(P[a], i)
          end
          table.sort(P[a])
          table.remove(P, b)
          again = true
        end
      end
    end
    table.sort(P, function(p, q)
      return p[1] < q[1]
    end)
    return P
  end
  local function single(p)
    local o = {}
    for k, i in ipairs(p) do
      o[k] = { i }
    end
    return o
  end
  local function part(p)
    local z = { added = {}, frozen = false, whole = set }
    for _, i in ipairs(p) do
      z[#z + 1] = set[i]
      for _, it in ipairs(set.added) do
        if it == set[i] then
          z.added[#z.added + 1] = it
        end
      end
      if L[i].kin and L[i].kin == set.kin then
        z.frozen = set.frozen
      end
    end
    return z
  end
  local all = {}
  for i = 1, n do
    all[i] = i
  end
  local P, o = sort(single(all), false), {}
  for k, p in ipairs(P) do
    o[k] = #P == 1 and set or part(p)
    local q = sort(single(p), true)
    o[k].maybe = nil
    if #q > 1 then
      o[k].maybe = {}
      for l, g in ipairs(q) do
        o[k].maybe[l] = part(g)
      end
    end
  end
  return o
end
-- set: one of F.sets, lists: the hits of each of its regions, F.hits(doc, member, ...) in the order
-- of the set. Gives a list of sets, each like one of F.sets; {set} itself when all is
-- one take. First comes what is certain: what the user said, what was flexed together or apart, one
-- group of REAPER. Flex never tears a kit apart by itself. So it takes regions for
-- players only when one of them is surely no drum; where it only looks like it, they stay together,
-- and maybe says so: a list of the sets it could be, for F.apart, when the user wants it.
-- While nothing changed it is the very same list again.
-- To compare recordings takes time, a little for each pair whose hits are not together. With
-- seconds it works about that long and gives nil and how far it is (0 to 1) when that was
-- not enough: ask again with the same set and lists, it goes on where it was. Without seconds it stays until it knows
local asking
function F.parts(set, lists, seconds)
  local stamp = { set, r.GetProjectStateChangeCount(0) }
  for i, l in ipairs(lists) do
    stamp[#stamp + 1] = #l
    stamp[#stamp + 1] = l[1] and l[1].t or 0
    stamp[#stamp + 1] = l[#l] and l[#l].t or 0
  end
  if last_parts and #last_parts.stamp == #stamp then
    local same = true
    for i, v in ipairs(stamp) do
      if last_parts.stamp[i] ~= v then
        same = false
        break
      end
    end
    if same then
      return last_parts.parts
    end
  end
  local till = seconds and r.time_precise() + seconds or huge
  local job = asking
  if job and #job.stamp == #stamp then
    for i, v in ipairs(stamp) do
      if job.stamp[i] ~= v then
        job = nil
        break
      end
    end
  else
    job = nil
  end
  if not job then
    job = { stamp = stamp, far = 0 }
    job.co = coroutine.wrap(function()
      return true, sorted_out(set, lists, job)
    end)
  end
  -- REAPER fills no reaper.array for a call out of a coroutine
  asking = nil
  job.till = till
  local done, o = job.co()
  while type(done) == "function" do
    done, o = job.co(done())
  end
  if not done then
    asking = job
    return nil, job.far
  end
  last_parts = { stamp = stamp, parts = o }
  return o
end
-- what the ear found in the source of a member, as project times in the base; in a loop each hit as
-- often as it is heard
function F.hits(doc, m, hits)
  local o, a, b = {}, doc.edges[1], doc.edges[3]
  a, b =
    max(a, m.pos + min(0, doc.edges[1] - doc.pos)),
    min(b, m.pos + m.len + max(0, doc.edges[3] - doc.stop))
  if b <= a then
    return o
  end
  local s1, s2 = F.src(m, a), F.src(m, b)
  local n1, n2 = 0, 0
  if m.loop and m.size > 0 then
    n1, n2 = floor(s1 / m.size), floor(s2 / m.size)
  end
  for n = n1, n2 do
    for _, h in ipairs(hits) do
      local s = h.s + n * m.size
      if s >= s1 and s <= s2 then
        o[#o + 1] = { t = F.base(m, s), v = h.v, l = h.l }
      end
    end
  end
  return o
end

-- places for a row of points
-- --------------------------------------------------------------------------------------------
-- Points 1 to n between two fixed ones at 0 and at stop. The distance between i and i + 1 must be
-- from lo[i] to hi[i] (0: from the first fixed one). Gives the places x
-- with the smallest sum of weight * (x - wish)^2. From left to right: f(x) = the smallest sum so
-- far when point i stands at x. Its derivative rises in straight lines;
-- the corners below zero are the stack L, the ones above are R, each with a shift and a straight
-- line added to all, so that a step touches only what is near zero.
local function settle(n, stop, wish, weight, lo, hi)
  local x, last, fits = {}, 0, true
  for i = 1, n do
    local d = wish[i] - last
    if d < lo[i - 1] - 1e-10 or d > hi[i - 1] + 1e-10 then
      fits = false
      break
    end
    last = wish[i]
  end
  if fits then
    local d = stop - last
    fits = d >= lo[n] - 1e-10 and d <= hi[n] + 1e-10
  end
  if fits then
    for i = 1, n do
      x[i] = wish[i]
    end
    return x
  end
  -- corners, how many, shift, line p * x + q
  local LX, LD, l, ls, lp, lq = { lo[0] }, { 0 }, 1, 0, 0, 0
  local RX, RD, k, rs, rp, rq = { hi[0] }, { 0 }, 1, 0, 0, 0
  local best = {}
  for i = 1, n do
    local w, z = weight[i], wish[i]
    lp, lq = lp + w, lq + w * (ls - z)
    rp, rq = rp + w, rq + w * (rs - z)
    -- corners change sides until zero is between the two stacks
    while l > 0 do
      local a = LX[l]
      local d = LD[l] + lp * a + lq
      if d <= 0 then
        break
      end
      l = l - 1
      a = a + ls - rs
      k = k + 1
      RX[k] = a
      RD[k] = d - rp * a - rq
    end
    while k > 0 do
      local a = RX[k]
      local d = RD[k] + rp * a + rq
      if d >= 0 then
        break
      end
      k = k - 1
      a = a + rs - ls
      l = l + 1
      LX[l] = a
      LD[l] = d - lp * a - lq
    end
    local m
    if l == 0 then
      m = RX[k] + rs
    elseif k == 0 then
      m = LX[l] + ls
    else
      local x1, x2 = LX[l] + ls, RX[k] + rs
      local d1, d2 = LD[l] + lp * LX[l] + lq, RD[k] + rp * RX[k] + rq
      m = d2 - d1 > 1e-300 and x1 + (x2 - x1) * -d1 / (d2 - d1) or x1
    end
    best[i] = m
    if i < n then
      ls, rs = ls + lo[i], rs + hi[i]
      l = l + 1
      local a = m + lo[i] - ls
      LX[l] = a
      LD[l] = -lp * a - lq
      k = k + 1
      a = m + hi[i] - rs
      RX[k] = a
      RD[k] = -rp * a - rq
    end
  end
  local after = stop
  for i = n, 1, -1 do
    local v = max(after - hi[i], min(after - lo[i], best[i]))
    if abs(v - wish[i]) < 1e-10 then
      v = wish[i]
    end
    x[i] = v
    after = v
  end
  return x
end
-- all points of a plan, one group after the other: what stands already does not move any more, and
-- leaves room for the rest. late: this point comes last, with the wish at
local function serve(plan, late, at)
  local P, E = plan.row, plan.edges
  local n, x = #P, { [0] = E[2] }
  x[n + 1] = E[4]
  local rank, there = {}, {}
  for i = 1, n do
    local g = i == late and 5 or late and P[i].rank == PIN and 6 or P[i].rank
    rank[i] = g
    there[g] = true
  end
  local CL, CH = plan.low, plan.high -- sums of the limits up to each point
  local function wanted(i)
    local p = P[i]
    if i == late then
      return at
    end
    local o = p.main
    if not o then
      return p.wish
    end
    -- one outside of the region has no place of its own
    return p.t0 + ((o.rank == 1 or not o.i or o.i == late) and o.would or x[o.i] - o.t0)
  end
  for _, g in ipairs(TURNS) do
    local from = there[g] and 0 or n + 1
    while from <= n do
      local to, c, first, list = from + 1, 0, nil, nil
      while to <= n and not x[to] do
        if rank[to] == g then
          c = c + 1
          if c == 1 then
            first = to
          elseif c == 2 then
            list = { first, to }
          else
            list[c] = to
          end
        end
        to = to + 1
      end
      if c == 1 then -- one alone between two fixed ones, the usual case
        local a, b = CL[first] - CL[from], CL[to] - CL[first]
        local a2, b2 = CH[first] - CH[from], CH[to] - CH[first]
        x[first] = max(x[from] + a, x[to] - b2, min(x[from] + a2, x[to] - b, wanted(first)))
      elseif c > 1 then
        local wish, weight, lo, hi, start = {}, {}, {}, {}, x[from]
        local last = from
        for q, i in ipairs(list) do
          local p = P[i]
          wish[q], weight[q] = wanted(i) - start, 0.25 + p.w
          lo[q - 1], hi[q - 1] = CL[i] - CL[last], CH[i] - CH[last]
          last = i
        end
        lo[c], hi[c] = CL[to] - CL[last], CH[to] - CH[last]
        local got = settle(c, x[to] - start, wish, weight, lo, hi)
        for q, i in ipairs(list) do
          x[i] = got[q] == wish[q] and wanted(i) or start + got[q]
        end
      end
      from = to
    end
  end
  return x
end

-- the plan
-- --------------------------------------------------------------------------------------------------------------
-- The hits a plan is made of. What the ear found when the regions were flexed counts, as long as it
-- is asked for the same: the region of a set that is alone now hears only itself,
-- and hits beyond a cut edge are not heard at all. Second value: the hits and the edges of all that
-- was flexed together. Third: the same edges, when they are known
local function known(doc, hits)
  local k, a, b = doc.heard, doc.edges[1], doc.edges[3]
  local ends = { a, doc.pos, b, doc.stop }
  -- right at an edge it is none
  local function only(l)
    local o = {}
    for _, h in ipairs(l) do
      if h.t > ends[1] + TWIN and h.t < ends[3] - TWIN then
        o[#o + 1] = h
      end
    end
    return o
  end
  if not k or k.sense ~= doc.set.sense then
    return hits, { list = only(hits), ends = ends }
  end
  if doc.cut[1] then
    ends[1], ends[2] = k.ends[1], k.ends[2]
  end
  if doc.cut[2] then
    ends[3], ends[4] = k.ends[3], k.ends[4]
  end
  local o = {}
  for _, h in ipairs(hits) do
    if h.t < k.ends[1] - TWIN then
      o[#o + 1] = h
    end
  end
  for _, h in ipairs(k.list) do
    o[#o + 1] = h
  end
  for _, h in ipairs(hits) do
    if h.t > k.ends[3] + TWIN then
      o[#o + 1] = h
    end
  end
  return o, { list = only(o), ends = ends }, ends
end
-- hits and the places set by hand, in order, none twice, all between a and b
local function points_of(doc, hits, a, b)
  local P, H, placed, taken = {}, hits, {}, {}
  local sorted, last = true, -huge
  for i = 1, #hits do
    local t = hits[i].t
    if t < last then
      sorted = false
      break
    end
    last = t
  end
  if not sorted then
    H = { table.unpack(hits) }
    table.sort(H, function(p, q)
      if p.t ~= q.t then
        return p.t < q.t
      end
      return weight(p) > weight(q)
    end)
  end
  -- which hit does each entry mean? the nearest pairs first
  if #doc.hand > 0 then
    local couples = {}
    for n, e in ipairs(doc.hand) do
      local t = doc.pos + e.t
      local lo, hi = 1, #H + 1
      while lo < hi do
        local m = (lo + hi) // 2
        if H[m].t < t - HAND then
          lo = m + 1
        else
          hi = m
        end
      end
      while H[lo] and H[lo].t <= t + HAND do
        couples[#couples + 1] = { abs(H[lo].t - t), n, lo }
        lo = lo + 1
      end
    end
    table.sort(couples, function(p, q)
      if p[1] ~= q[1] then
        return p[1] < q[1]
      end
      if p[2] ~= q[2] then
        return p[2] < q[2]
      end
      return p[3] < q[3]
    end)
    local hit = {}
    for _, q in ipairs(couples) do
      if not hit[q[2]] and not taken[q[3]] then
        hit[q[2]] = q[3]
        taken[q[3]] = true
      end
    end
    for n, e in ipairs(doc.hand) do
      if not e.gone and (e.to or e.own) then
        placed[#placed + 1] = {
          doc.pos + e.t,
          hit[n] and H[hit[n]].v or 1,
          hit[n] and weight(H[hit[n]]) or 1,
          e,
          not hit[n],
          n,
        }
      elseif hit[n] and not e.gone then
        taken[hit[n]] = nil
      end
    end
    table.sort(placed, function(p, q)
      if p[1] ~= q[1] then
        return p[1] < q[1]
      end
      return p[6] < q[6]
    end)
  end
  local n, l = 0, nil
  local function put(t, v, w, e, own)
    if t <= a or t >= b then
      return
    end
    -- as it is remembered: a finer difference must not decide today and be gone tomorrow
    v, w = floor(max(0, min(1, v)) * 1000 + 0.5) / 1000, floor(w * 1000 + 0.5) / 1000
    -- of two at one place the one set by hand counts, or the louder one
    if l and t - l.t0 < TWIN then
      if l.e or not e and w <= l.w then
        return
      end
    else
      n = n + 1
    end
    l = {
      t0 = t,
      t1 = t,
      v = v,
      w = w,
      e = e,
      own = own,
      q = false,
      grid = t,
      off = 0,
      left = 0,
      how = "free",
      rank = 2,
      wish = t,
      would = 0,
      with = false,
      key = 0,
    }
    P[n] = l
  end
  local q = 1
  for i = 1, #H do
    local h = H[i]
    while placed[q] and placed[q][1] <= h.t do
      put(table.unpack(placed[q], 1, 5))
      q = q + 1
    end
    if not taken[i] then
      put(h.t, h.v or 1, weight(h), nil, false)
    end
  end
  for i = q, #placed do
    put(table.unpack(placed[i], 1, 5))
  end
  return P
end
-- Where the points P go when the edges are E: a row of points and of the pins of the document that
-- lie between the edges, with its limits. A pin holds its place like the edge
-- it once was: for the hits that were in the region then. The hand pushes it away, and so does a
-- hit that came to light behind it and wants to its line. part1, part2: that edge is no hit, up to
-- there it is only a part of a piece
local STILL = { pins = {}, gap = GAP }
local function rows(doc, P, E, part1, part2)
  local Q, k = {}, 1
  -- does this hit want to where the pin is, from the other side?
  local function past(p, t1, side)
    if not p or p.rank == PIN then
      return false
    end
    local way = p.main and p.main.would or p.wish - p.t0
    return way * side < -1e-6 and (p.t0 + way - t1) * side < doc.gap
  end
  local function pins(t, p)
    while doc.pins[k] and doc.pins[k][1] < t do
      local t0, t1, side = table.unpack(doc.pins[k])
      k = k + 1
      local beyond = p
      local l = Q[#Q]
      if side < 0 then
        beyond = l
      end
      if
        t0 > (l and l.t0 + TWIN or E[1] + CLOSE)
        and t0 < t - (t == E[3] and CLOSE or TWIN)
        and not past(beyond, t1, side)
      then
        Q[#Q + 1] = { t0 = t0, wish = t1, rank = PIN, w = 1 }
      end
    end
  end
  for _, p in ipairs(P) do
    pins(p.t0, p)
    Q[#Q + 1] = p
  end
  pins(E[3])
  -- the limits of the pieces, added up. As it is, nothing breaks them: two hits that are closer
  -- already may stay so, they only may not come closer
  local low, high, l0, n, gap = { [0] = 0 }, { [0] = 0 }, E[1], #Q, doc.gap
  local lo, hi = 0, 0
  for i = 1, n + 1 do
    local t = i <= n and Q[i].t0 or E[3]
    local d = t - l0
    l0 = t
    local part = i == 1 and part1 or i > n and part2
    lo = lo + ((part or d * SQUEEZE > gap) and d * SQUEEZE or d < gap and d or gap)
    hi = hi + d * PULL
    low[i], high[i] = lo, hi
    if i <= n then
      Q[i].i = i
    end
  end
  -- only when an edge has the sound of another place there can be too little room
  local size = E[4] - E[2]
  if low[n + 1] > size then
    local f = size / low[n + 1]
    for i = 1, n + 1 do
      low[i] = low[i] * f
    end
  end
  if high[n + 1] < size then
    local f = size / high[n + 1]
    for i = 1, n + 1 do
      high[i] = high[i] * f
    end
  end
  return { row = Q, edges = E, low = low, high = high, knots = { [0] = E[1] }, places = {
    [0] = E[2],
  } }
end
-- The row at the places x: from here on the plan bends time. An attack is never stretched: from a
-- little before each hit until a little behind it the sound runs as it is, only the
-- rest of the piece gets longer or shorter. REAPER stretches each region by itself, and at a
-- stretched attack two microphones of one take come out up to 6 ms apart.
-- In a short piece, or in one that is stretched far, there is less room for it, or the rest would have to do too much
local function lay(plan, x, doc)
  local Q, K, L, E = plan.row, plan.knots, plan.places, plan.edges
  -- in quarters: so they stay on the same place of the sound when the tempo changes
  local behind = doc.behind or 0
  local QN, TIME = clock()
  local function put(t0, t1)
    K[#K + 1], L[#L + 1] = t0, t1
  end
  -- the one before, is it a hit, the piece up to it: 0 stretched up to the hit, 1 not at all, 2
  -- only until a little before it
  local l0, l1, u0, u1, from, free =
    E[1], E[2], behind > 0 and QN(0, E[1]), behind > 0 and QN(0, E[2]), false, 1
  for i = 1, #Q + 1 do
    local p = Q[i]
    local t0, t1 = p and p.t0 or E[3], p and x[i] or E[4]
    local hit = p and p.rank ~= PIN
    local d0, d1, a, b = t0 - l0, t1 - l1, 0, 0
    local q0, q1
    if behind > 0 then
      q0 = p and p.q or QN(0, t0)
      q1 = abs(t1 - t0) < 1e-12 and q0 or QN(0, t1)
    end
    -- all in quarters: a tempo change afterwards must not give another answer
    if behind > 0 and d0 > 1e-4 and d1 > 1e-4 and abs(d1 - d0) > 1e-7 then
      local size = q0 - u0
      local far = (q1 - u1) / size
      local limit = far < 1 and far * 0.6 or far / 0.75 -- so far the rest may be stretched
      local room = size * (far - limit) / (1 - limit)
      b = from and min(room, behind) or 0
      if b < behind * 0.1 then
        b = 0
      end
      -- Behind a piece of more than twice its length REAPER plays the attack twice, about 12 ms too
      -- early the first time. With 10 ms at its own speed before it, it does not
      local rest = (far * size - b) / (size - b)
      -- an odd number: nothing should lie right on it
      if hit and rest > 1.913 then
        a = min(room, behind * LEAD)
        b = min(b, room - a)
      end
    end
    local on = b > 0 and 2 or abs(d1 - d0) <= 1e-7 and 1 or 0
    local b0, b1 = l0, l1
    if b > 0 then
      b0, b1 = TIME(0, u0 + b), TIME(0, u1 + b)
    end
    -- No marker at an attack that runs through as it is: REAPER would fade there. In seconds, not
    -- in quarters: beside a tempo change the same quarters are not the same time
    local through = free * on >= 2
      and abs(b1 - l1 - (b0 - l0)) <= 1e-7
      and abs(l1 - L[#L] - (l0 - K[#K])) <= 1e-7
    if i > 1 and not through then
      put(l0, l1)
    end
    -- both on their beats, or a hit right at a tempo change would get another answer once the tempo
    -- changes
    if b > 0 then
      put(b0, b1)
    end
    if a > 0 then
      put(TIME(0, q0 - a), TIME(0, q1 - a))
    end
    if p then
      p.put = x[i]
    end
    l0, l1, u0, u1, from, free = t0, t1, q0, q1, hit, a > 0 and 2 or abs(d1 - d0) <= 1e-7 and 1 or 0
  end
  put(E[3], E[4])
end
-- the feel
-- --------------------------------------------------------------------------------------------------------------
-- A drummer who lays back plays 2 and 4 a little behind the others, always: that is no mistake. So
-- 2 and 4 are looked at together: how far are they beside what is played around
-- them? Not beside the line: a take that is late as a whole or drifts away has no feel by that. It
-- counts when it is always the same side, however loose the take is. Every other
-- step of the bar can have its habit too, but there are many, and one of them is always beside the
-- others by chance or by a wrong grid: so there it must be very clear.
-- Only the one that took a line counts, the others go with it
-- a grid fits up to this, see F.fit. The panel says "no grid" above it
local FAR = 0.6
-- quarters around a 2 or 4, ms, hits, so many of them on one side, times the chance, quarters to
-- each side in a long take, ms
local FEEL = {
  around = 2,
  least = 8,
  many = 12,
  side = 0.75,
  sure = 3.5,
  near = 64,
  most = 40,
  -- tight: ms, half of all hits are closer than this to the usual place of their step, so one step
  -- beside the others can only be meant
  single = { many = 16, side = 0.9, sure = 7, most = 25, tight = 4 },
}
local function middle(l)
  table.sort(l)
  local n = #l
  return n == 0 and 0 or (l[(n + 1) // 2] + l[n // 2 + 1]) / 2
end
-- is this place in the bar a 2 or a 4? In 12/8 and 6/8 a beat has three eighths. In quarters
local function backbeat(q, len)
  local beat = len == 4 and 1 or len == 2 and 1 or (len == 6 or len == 3) and 1.5 or nil
  if not beat or len == 3 and floor(select(3, bar(bar_at(0)))) == 1 then
    return false
  end
  local n = q / beat
  local k = floor(n + 0.5)
  return abs(n - k) < 1e-3 and k % 2 == 1
end
local last_habits = {}
-- all: points with step and off, in order. Gives {level = the usual place of all steps at a point
-- in ms, both = {ms, n, at(q)} or nil, steps = {[step] = {ms, n}}}, all beside the level.
-- The same one for the same points: it is asked for while the hand drags
local function habits(all)
  local L, sum = {}, 0
  for _, p in ipairs(all) do
    if not p.second and not p.own and not p.main then
      L[#L + 1] = p
      sum = (sum * 31 + p.t0 * 1e5 + p.step + p.off_line) % 1e9
    end
  end
  if last_habits.sum == sum and last_habits.n == #L then
    return last_habits.answer
  end
  local X, off, m, a, b = {}, {}, nil, nil, nil
  for i, p in ipairs(L) do
    local q = p.q or r.TimeMap2_timeToQN(0, p.grid)
    local line = r.TimeMap2_timeToQN(0, p.grid)
    if not a or line < a - 1e-4 or line >= b - 1e-4 then
      m = bar_at(p.grid + 1e-6)
      a, b = bar(m)
    end
    -- what is played around a 2 or 4 is measured on eighths or triplets: the sixteenths between are
    -- often swung
    local place = line - a
    X[i] = {
      q = q,
      off = p.off_line,
      step = p.step,
      back = backbeat(place, b - a),
      firm = abs(place * 2 - floor(place * 2 + 0.5)) < 1e-3
        or abs(place * 3 - floor(place * 3 + 0.5)) < 1e-3,
    }
    off[i] = p.off_line
  end
  local common = middle({ table.unpack(off) })
  local long = #X > 0 and X[#X].q - X[1].q > 2 * FEEL.near
  local function near(q, size, of) -- the median of those around, and how many
    local lo, hi = 1, #X + 1
    while lo < hi do
      local k = (lo + hi) // 2
      if X[k].q < q - size - 1e-4 then
        lo = k + 1
      else
        hi = k
      end
    end
    local o = {}
    while X[lo] and X[lo].q <= q + size + 1e-4 do
      local v = of(X[lo])
      if v then
        o[#o + 1] = v
      end
      lo = lo + 1
    end
    return middle(o), #o
  end
  -- in a long take the median of all steps is asked for once in each bar or so
  local levels = {}
  local function level(q)
    if not long then
      return common
    end
    local k = floor((q - X[1].q) / 4 + 0.5)
    local v = levels[k]
    if not v then
      v = near(X[1].q + k * 4, FEEL.near, function(x)
        return x.off
      end)
      levels[k] = v
    end
    return v
  end
  -- so many of these lie on the side of their median, that many times the chance
  local function look(l)
    local m = middle({ table.unpack(l) })
    local side, rest = 0, {}
    for i, v in ipairs(l) do
      if v * m > 0 then
        side = side + 1
      end
      rest[i] = abs(v - m)
    end
    return m, side / max(1, #l), abs(m) * sqrt(#l) / (1.25 * max(1, 1.48 * middle(rest)))
  end
  local l, by = {}, {}
  for _, x in ipairs(X) do
    if x.back then
      local v, n = near(x.q, FEEL.around, function(y)
        return y.firm and not y.back and y.off
      end)
      if n >= 3 then
        x.beside = x.off - v
        l[#l + 1] = x.beside
      end
    else
      local o = by[x.step] or {}
      by[x.step] = o
      o[#o + 1] = x
    end
  end
  local answer = { level = level, steps = {} }
  local m, side, sure = look(l)
  if
    #l >= FEEL.many
    and abs(m) >= FEEL.least
    and abs(m) <= FEEL.most
    and side >= FEEL.side
    and sure > FEEL.sure
  then
    local memo = {}
    answer.both = {
      ms = m,
      n = #l,
      at = function(q)
        if not long then
          return m
        end
        local k = floor((q - X[1].q) / 4 + 0.5)
        local v = memo[k]
        if not v then
          local n
          v, n = near(X[1].q + k * 4, FEEL.near, function(x)
            return x.beside
          end)
          if n < FEEL.least or v * m <= 0 then
            v = m
          end
          memo[k] = v
        end
        return v
      end,
    }
    for _, x in ipairs(X) do
      if x.back then
        answer.steps[x.step] =
          { ms = m, both = true, n = (answer.steps[x.step] or { n = 0 }).n + 1 }
      end
    end
  end
  local rest, one = {}, FEEL.single
  for _, X in pairs(by) do
    local l = {}
    for i, x in ipairs(X) do
      l[i] = x.off
    end
    local m = middle({ table.unpack(l) })
    for _, v in ipairs(l) do
      rest[#rest + 1] = abs(v - m)
    end
  end
  if middle(rest) <= one.tight then
    for s, X in pairs(by) do
      local l = {}
      for _, x in ipairs(X) do
        local v, n = near(x.q, 2 * FEEL.around, function(y)
          return not y.back and y.step ~= x.step and y.off
        end)
        if n >= 4 then
          l[#l + 1] = x.off - v
        end
      end
      local m, side, sure = look(l)
      if
        #l >= one.many
        and abs(m) >= FEEL.least
        and abs(m) <= one.most
        and side >= one.side
        and sure > one.sure
      then
        answer.steps[s] = { ms = m, n = #l }
      end
    end
  end
  last_habits = { sum = sum, n = #L, answer = answer }
  return answer
end
-- gives a function from a point to its usual offset in ms
local function feel_of(all)
  local h = habits(all)
  return function(p)
    local q = r.TimeMap2_timeToQN(0, p.t0)
    local s = h.steps[p.step]
    return h.level(q) + (s and (s.both and h.both.at(q) or s.ms) or 0)
  end
end
-- Is there a feel that is worth keeping? {steps = {{step (1 = the beginning of the bar), ms, n},
-- ...}, ms = the largest} or nil. Only when the grid fits: beside the wrong grid
-- everything looks like feel
local last_feel = {}
function F.feel(doc, plan)
  -- the same hits on the same grid
  local fit = F.fit(doc, plan)
  if last_feel.fit == fit then
    return last_feel.answer
  end
  local answer
  if fit.n >= 24 and fit.fit and fit.fit <= FAR and not fit.better then
    local steps, most = {}, 0
    for s, q in pairs(habits(plan.all).steps) do
      steps[#steps + 1] = { step = s + 1, ms = q.ms, n = q.n }
      if abs(q.ms) > abs(most) then
        most = q.ms
      end
    end
    if #steps > 0 then
      table.sort(steps, function(x, y)
        return x.step < y.step
      end)
      answer = { steps = steps, ms = most }
    end
  end
  last_feel = { fit = fit, answer = answer }
  return answer
end
function F.plan(doc, hits, moving) -- moving: a point is about to be placed by hand
  local set = doc.set
  local lead = doc.order[1]
  local placed = moving or false
  for _, e in ipairs(doc.hand) do
    if e.to and not e.gone then
      placed = true
    end
  end
  local quant = set.on and set.quantize
  -- else the base sounds, also at the edges
  local moves = set.on and (set.quantize or placed)
  local E = moves and { table.unpack(doc.edges) } or { doc.pos, doc.pos, doc.stop, doc.stop }
  local cut1, cut2 = moves and doc.cut[1], moves and doc.cut[2]
  local use, heard, whole = known(doc, hits)
  if not cut1 and not cut2 then
    whole = nil
  end
  -- when the hits were heard it was as small as now
  if whole then
    local more = false
    for i, t in ipairs(whole) do
      more = more or abs(t - E[i]) > NEAR
    end
    if not more then
      whole = nil
    end
  end
  local all
  if whole then
    all = points_of(doc, use, whole[1] + TWIN, whole[3] - TWIN)
  else
    all = points_of(doc, use, E[1] + (cut1 and CLOSE or TWIN), E[3] - (cut2 and CLOSE or TWIN))
  end
  -- a thousandth more: so exactly are the hits remembered
  local near, strength, leave = nearest(set), (set.strength or 100) / 100, (set.leave or 0) + 0.001
  -- who has the line now. They come in order, so it is one line after the other
  local o, line = nil, nil
  for i = 1, #all do
    local p = all[i]
    local g, id, q = near(p.t0)
    p.q = q
    local off = (p.t0 - g) * 1000
    p.grid, p.goal, p.step, p.off, p.off_line = g, g, id % 65536, off, off
    if id ~= line then
      o, line = p, id
    elseif
      p.w > o.w or p.w == o.w and (p.v > o.v or p.v == o.v and abs(p.off) < abs(o.off) - 0.001)
    then
      o.main = p
      o = p
    else
      p.main = o
    end
  end
  -- the one that took the line in the end
  for i = #all, 1, -1 do
    local p = all[i]
    while p.main and p.main.main do
      p.main = p.main.main
    end
  end
  local usual
  if quant and set.feel then
    usual = feel_of(all)
    for _, p in ipairs(all) do
      if not p.main then
        local v = usual(p)
        p.goal = p.grid + v / 1000
        p.off = p.off - v
      end
    end
    for _, p in ipairs(all) do
      if p.main then
        p.goal = p.grid + p.main.goal - p.main.grid
        p.off = (p.t0 - p.goal) * 1000
      end
    end
  end
  for _, p in ipairs(all) do
    -- the way it goes when nobody is in its way
    p.would = quant and abs(p.off) > leave and (p.goal - p.t0) * strength or 0
    if set.on and p.e and p.e.to then
      p.how, p.rank, p.wish = "hand", 1, doc.pos + p.e.to
    elseif not quant then
      p.how, p.rank, p.wish = "free", 2, p.t0
    elseif p.main then
      p.how, p.rank, p.wish = "with", 4, p.t0
    elseif abs(p.off) <= leave then
      p.how, p.rank, p.wish = "near", 2, p.t0
    else
      p.how, p.rank, p.wish = "quantise", 3, p.t0 + p.would
    end
  end
  -- second: beside a louder hit that has the line
  for _, p in ipairs(all) do
    p.second = p.main ~= nil
    if p.rank ~= 4 then
      p.main = nil
    end
  end
  -- A part of something that was flexed as a whole. As long as the whole plan still has this sound
  -- at the cut edges, it is a part of that plan, whatever pushes from
  -- beyond the cut. Or else the edges hold, and the points between them are planned alone; those
  -- beyond still take their lines
  local function between(e, part1, part2)
    local o = {}
    for _, p in ipairs(all) do
      p.i = nil
      if p.t0 > e[1] + (part1 and CLOSE or TWIN) and p.t0 < e[3] - (part2 and CLOSE or TWIN) then
        o[#o + 1] = p
      end
    end
    return o
  end
  local P, there, part = all, nil, nil
  if whole then
    -- what was flexed at first, or its part that was flexed last
    local from = { { whole, false, false } }
    from[#from + 1] = doc.part
    from[#from + 1] = doc.last
    for i, w in ipairs(from) do
      local a = rows(doc, between(table.unpack(w)), table.unpack(w))
      lay(a, serve(a), doc)
      if abs(F.back(a, E[2]) - E[1]) < NEAR and abs(F.back(a, E[4]) - E[3]) < NEAR then
        there = a
        part = i > 1 and w or nil
        for _, p in ipairs(a.row) do
          p.t1 = p.put
        end
        break
      end
    end
    P = between(E, cut1, cut2)
  end
  local plan = rows(moves and doc or STILL, P, E, cut1, cut2)
  if there then -- exactly the piece of it between the edges
    local K, L = plan.knots, plan.places
    for i = 0, #there.knots do
      local a, b = there.knots[i], there.places[i]
      if a > E[1] + CLOSE and a < E[3] - CLOSE and b > E[2] + CLOSE and b < E[4] - CLOSE then
        K[#K + 1], L[#L + 1] = a, b
      end
    end
    K[#K + 1], L[#L + 1] = E[3], E[4]
    for _, p in ipairs(plan.row) do
      p.put = p.t1
    end
  else
    lay(plan, serve(plan), moves and doc or STILL)
  end
  -- must be remembered, or the same plan could not be made again
  plan.part = part
  local n, before, after, moved, counted = #P, 0, 0, 0, 0
  plan.points, plan.all, plan.bent, plan.hits, plan.heard, plan.from, plan.to =
    P, all, moves, use, heard, { [0] = E[1] }, { [0] = E[2] }
  local from, to, curved, pos, rate, off =
    plan.from, plan.to, #lead.base > 0, lead.pos, lead.rate, lead.off
  for i, p in ipairs(P) do
    p.n = i
  end
  for i, p in ipairs(P) do
    local t0, t1 = p.t0, p.put
    local line, goal = p.grid, p.goal
    if p.rank == 1 then
      local id
      line, id = near(t1)
      goal = line
      if usual then
        goal = line + usual({ step = id % 65536, t0 = t1 }) / 1000
      end
    end
    p.t1, p.left, p.left_line, p.with, p.key =
      t1,
      (t1 - goal) * 1000,
      (t1 - line) * 1000,
      p.main and p.main.n or false,
      floor((curved and F.src(lead, t0) or (t0 - pos) * rate + off) * 10000 + 0.5)
    if not p.second or p.rank == 1 then
      counted, before, after = counted + 1, before + abs(p.off), after + abs(p.left)
    end
    if abs(t1 - t0) > SAME then
      moved = moved + 1
    end
    from[i], to[i] = t0, t1
  end
  from[n + 1], to[n + 1] = E[3], E[4]
  n = max(1, counted)
  plan.stats = { n = #P, before = before / n, after = after / n, moved = moved }
  return plan
end
-- does the grid fit?
-- ----------------------------------------------------------------------------------------------------
-- How far the hits lie from the lines, measured by how far they would lie if they had nothing to do
-- with them: 0 = all right on it, 1 = like chance. A finer grid comes nearer
-- to everything, but by chance as well, so it gains nothing. Of the places as played, whatever is quantised.
-- Most takes lie some milliseconds early or late as a whole: the way through the computer, or a
-- player who pushes. That is no question of the grid, so it is taken out first. shift says
-- how much it is (in ms, late is more than 0), when it is worth to be moved back and the same from
-- the beginning to the end.
-- Another grid is told only when it is clearly better: half of the number, and the hits must really
-- lie nearer to it. For a take that is merely loose no other one does. loose: far
-- from the lines, but no chance either. It was played to this grid, and some of its hits are nearer to a wrong line
local TRY = { "1/4", "1/8", "1/16", "1/32", "1/4T", "1/8T", "1/16T" }
local FEW = 8 -- with fewer hits everything could be chance
-- a softer hit so near to a louder one belongs to it and says nothing about the grid. Not p.second:
-- that is what the present grid makes of it, and beside 1/4 most sixteenths are second
local FLAM = 0.035
-- in ms. More than that is no shift but another place in the bar
local SHIFT = { least = 8, most = 50 }
local last_fit = {}
-- {n, fit, better = {grid, swing, fit} or nil, shift = ms or nil, loose = true or nil}, fit = nil
-- when there are too few hits. Quick enough to ask after each plan
function F.fit(doc, plan)
  local set, X, sum = doc.set, {}, 0
  local every, count = max(1, #plan.points // 400 + 1), 0
  local m, a, b
  local function under(p, q, before)
    return q and not q.own and abs(q.t0 - p.t0) < FLAM and (q.w > p.w or q.w == p.w and before)
  end
  for i, p in ipairs(plan.points) do
    if
      not p.own
      and not under(p, plan.points[i - 1], true)
      and not under(p, plan.points[i + 1], false)
    then
      count = count + 1
      -- the place in its bar in quarters, the length of the bar, how much it counts, quarters in a
      -- millisecond
      if (count - 1) % every == 0 then
        local q = r.TimeMap2_timeToQN(0, p.t0)
        if not a or q < a or q >= b then
          m = bar_at(p.t0)
          a, b = bar(m)
        end
        X[#X + 1] = { q - a, b - a, 0.25 + p.w, (r.TimeMap2_timeToQN(0, p.t0 + 0.01) - q) / 10 }
        sum = (sum * 31 + (q - a) * 1e5 + (b - a) + p.w) % 1e9
      end
    end
  end
  if
    last_fit.sum == sum
    and last_fit.n == count
    and last_fit.grid == set.grid
    and last_fit.swing == set.swing
  then
    return last_fit.answer
  end
  local pace = 0
  for _, x in ipairs(X) do
    pace = pace + x[4] / #X
  end
  -- how far the hit is from its line, in quarters, when the whole take is moved back by so many ms
  local function beside(x, step, late, shift)
    local y, len = x[1] - shift * x[4], x[2]
    local j = y // step
    local p = j % 2 == 1 and j * step + late or j * step
    if p > y then
      j = j - 1
      p = j % 2 == 1 and j * step + late or j * step
    end
    local n = (j + 1) % 2 == 1 and (j + 1) * step + late or (j + 1) * step
    if y < len and n > len then
      n = len
    end
    return y - p < n - y and y - p or y - n
  end
  -- the number, the mean distance in quarters, and the shift. X: all of them or a part, quick: only about
  local function look(grid, swing, X, quick)
    local all = 0
    for _, x in ipairs(X) do
      all = all + x[3]
    end
    local function far(step, late, shift)
      local d = 0
      for _, x in ipairs(X) do
        d = d + abs(beside(x, step, late, shift)) * x[3]
      end
      return d / all
    end
    local step, late = lines_of({ grid = grid, swing = swing })
    local best, d = 0, far(step, late, 0)
    -- where do the hits gather, on a circle of one step? From there the median. With swing half of
    -- the lines lie later, so there it is only about right
    local u, v = 0, 0
    for _, x in ipairs(X) do
      local w = 2 * math.pi * x[1] / step
      u = u + math.cos(w) * x[3]
      v = v + math.sin(w) * x[3]
    end
    local most = min(SHIFT.most, 0.4 * step / pace)
    for _, start in ipairs({ math.atan(v, u) / 2 / math.pi * step / pace - late / 2 / pace, 0 }) do
      local s = start
      for _ = 1, quick and 0 or 2 do
        local l = {}
        for i, x in ipairs(X) do
          l[i] = beside(x, step, late, s) / x[4]
        end
        s = s + middle(l)
      end
      if abs(s) <= most then
        local e = far(step, late, s)
        if e < d then
          best, d = s, e
        end
      end
    end
    return d * 4 * step / (step * step + late * late), d, best, step, late
  end
  local answer = { n = count }
  if count >= FEW then
    local fit, dist, shift, step, late = look(set.grid, set.swing, X)
    answer.fit = fit
    -- enough to look for the swing
    local few = {}
    for i = 1, #X, #X // 100 + 1 do
      few[#few + 1] = X[i]
    end
    local limit = min(0.4, 1 - 2.4 / sqrt(#X))
    local best
    if fit > 0.3 then
      for _, g in ipairs(TRY) do
        local f1, s1 = look(g, 50, few, true), 50
        if F.can_swing(g) then
          for s = 52, 74, 2 do
            local f2 = look(g, s, few, true)
            if f2 < f1 then
              f1, s1 = f2, s
            end
          end
        end
        -- the others are far from it
        local f, d, swing = 9, 9, 50
        if f1 <= 1.5 * min(limit, 0.5 * fit) + 0.05 then
          f, d = look(g, 50, X)
        end
        if f < 9 and s1 > 50 then
          local d1
          f1, d1 = look(g, s1, X)
          if d1 <= 0.7 * d then
            for s = max(50, s1 - 1), min(75, s1 + 1), 2 do
              local f2, d2 = look(g, s, X)
              if f2 < f1 then
                f1, d1, s1 = f2, d2, s
              end
            end
          end
          if d1 <= 0.6 * d then
            f, d, swing = f1, d1, s1
            -- that is a triplet, and it is in the list
            if s1 >= 64 and s1 <= 69 then
              local f3, d3 = look(g .. "T", 50, X)
              if f3 <= 0.3 and d3 <= d1 * 1.2 then
                f, d, swing = 9, 9, 50
              end
            end
          end
        end
        if
          f <= limit
          and f <= 0.5 * fit
          and (d <= 0.6 * dist or fit > 0.75)
          and (not best or f < best.fit)
        then
          best = { grid = g, swing = swing, fit = f }
        end
      end
    end
    answer.better = best
    -- one shift, whenever one listens: in each quarter of the take most of it is there
    local l = {}
    for i, x in ipairs(X) do
      l[i] = beside(x, step, late, shift) / x[4] + shift
    end
    local usual, rest = middle({ table.unpack(l) }), {}
    for i, v in ipairs(l) do
      rest[i] = abs(v - usual)
    end
    local sure = abs(usual) > 5 * 1.25 * max(1, 1.48 * middle(rest)) / sqrt(#l)
    for k = 0, 3 do
      local part = middle({ table.unpack(l, #l * k // 4 + 1, #l * (k + 1) // 4) })
      sure = sure and part * usual > 0 and abs(part) > 0.5 * abs(usual)
    end
    -- do they gather anywhere? By chance this number is above 12 once in more than a hundred
    -- thousand takes
    if fit > FAR and not best then
      local u, v = 0, 0
      for _, x in ipairs(X) do
        local w = 2 * math.pi * beside(x, step, 0, 0) / step
        u = u + math.cos(w)
        v = v + math.sin(w)
      end
      answer.loose = (u * u + v * v) / #X > 12 or nil
    end
    if sure and abs(usual) >= SHIFT.least and (fit <= FAR or answer.loose) then
      answer.shift = usual
    end
  end
  last_fit = { sum = sum, n = count, grid = set.grid, swing = set.swing, answer = answer }
  return answer
end

-- from the row a to the row b (0 to n), outside at 1:1
local function through(a, b, n, t)
  if t <= a[0] then
    return b[0] + t - a[0]
  elseif t >= a[n] then
    return b[n] + t - a[n]
  end
  local lo, hi = 0, n - 1
  while lo < hi do
    local m = (lo + hi + 1) // 2
    if a[m] <= t then
      lo = m
    else
      hi = m - 1
    end
  end
  if t == a[lo] then
    return b[lo]
  end
  return b[lo] + (t - a[lo]) * (b[lo + 1] - b[lo]) / (a[lo + 1] - a[lo])
end
function F.forth(plan, t0)
  return through(plan.knots, plan.places, #plan.knots, t0)
end
function F.back(plan, t1)
  return through(plan.places, plan.knots, #plan.knots, t1)
end
function F.ratio(plan, i)
  return (plan.to[i + 1] - plan.to[i]) / (plan.from[i + 1] - plan.from[i])
end

-- Would the attack at the end of piece i be heard twice (see lay)? Only in regions that have
-- another speed or got another tempo later: the whole stretching counts, that of the speed too
function F.twice(doc, plan, i)
  if doc.set.sound ~= "precise" and doc.set.sound ~= "tonal" then
    return false
  end
  local k, slow = F.ratio(plan, i), doc.lead.rate
  for _, m in ipairs(doc.members) do
    slow = min(slow, m.rate)
  end
  return k / slow > 2.1 and (doc.behind == 0 or k < 1.9)
end

-- by hand
-- ---------------------------------------------------------------------------------------------------------------
local function drop(doc, e)
  for i, x in ipairs(doc.hand) do
    if x == e then
      table.remove(doc.hand, i)
      return true
    end
  end
  return false
end
-- the entry of a point, a new one when there is none
local function entry(doc, p)
  local e = p.e
  if not e then
    e = { t = p.t0 - doc.pos }
    doc.hand[#doc.hand + 1] = e
    p.e = e
  end
  return e
end
-- puts a point at t1, or as near as its neighbours let it: they stay where they are. Gives the place it got
function F.move(doc, plan, i, t1)
  local p = plan.points[i]
  if not p then
    return false
  end
  -- the first one that is placed: from now on the edges count as they are, see F.read
  if not plan.bent then
    plan = F.plan(doc, plan.hits, true)
    for n, q in ipairs(plan.points) do
      if q.t0 == p.t0 then
        i, p = n, q
      end
    end
    if plan.points[i] ~= p then
      return false
    end
  end
  local at = serve(plan, p.i, t1)[p.i]
  local e = entry(doc, p)
  e.to = at - doc.pos
  e.gone = nil
  return at
end
-- forgets where the hand put it. A place that was added by hand stays a point, like a hit
function F.free(doc, plan, i)
  local p = plan.points[i]
  if not p or not p.e or not p.e.to then
    return false
  end
  p.e.to = nil
  if not p.e.own or not p.own then
    drop(doc, p.e)
  end
  return true
end
-- a new point there. false when there is one already or an edge
function F.add(doc, plan, t1)
  local t0 = F.back(plan, t1)
  for i = 0, #plan.points + 1 do
    if abs(plan.from[i] - t0) < GAP or abs(plan.to[i] - t1) < GAP then
      return false
    end
  end
  if t1 < plan.edges[2] or t1 > plan.edges[4] then
    return false
  end
  for _, e in ipairs(doc.hand) do
    -- a hit was taken away here: it comes back
    if e.gone and abs(doc.pos + e.t - t0) < HAND then
      for _, h in ipairs(plan.hits) do
        if abs(h.t - doc.pos - e.t) < HAND then
          drop(doc, e)
          return true
        end
      end
      drop(doc, e)
      break
    end
  end
  doc.hand[#doc.hand + 1] = { t = t0 - doc.pos, to = t1 - doc.pos, own = true }
  return true
end
-- takes a point away: a hit is not looked at any more, a place added by hand is gone
function F.remove(doc, plan, i)
  local p = plan.points[i]
  if not p then
    return false
  end
  if p.own then
    return drop(doc, p.e)
  end
  local e = entry(doc, p)
  e.gone, e.to, e.own = true, nil, nil
  return true
end

-- writing
-- ---------------------------------------------------------------------------------------------------------------
-- The markers a member needs: its base sent through the plan. Also beyond its own edges it gets
-- those of the whole set, as far as its file goes: when it is pulled out,
-- what comes to light is in phase already. Second value: true when the base is all it needs
local function result(m, plan)
  local from, to, n = plan.knots, plan.places, #plan.knots
  local a, b, size = m.pos, m.pos + m.len, m.len * m.rate
  local first, final = -huge, huge
  if not m.loop then
    first, final = F.base(m, 0) + CLOSE, F.base(m, m.size) - CLOSE
  end
  -- the point has not moved
  local function still(i)
    return abs(to[i] - from[i]) <= 1e-7
  end
  -- nothing happens between i and i + 1
  local function plain(i)
    return i < 0 or i >= n or still(i) and still(i + 1)
  end
  local own = {} -- {place in the region, place in the base}
  local function put(t1, t0)
    own[#own + 1] = { (t1 - m.pos) * m.rate, (t0 - m.pos) * m.rate }
  end
  -- At its own speed a piece between two hits that stay is exact without a marker. At another speed
  -- REAPER plays up to 1 % beside the line between two markers: there every hit needs one
  local quiet, all = true, abs(m.rate - 1) > 1e-9 or m.scale ~= 1
  for i = 0, n do
    local inside = to[i] > a and to[i] < b
    if inside or (to[i] < a or to[i] > b) and from[i] > first and from[i] < final then
      local counts = not (still(i) and plain(i - 1) and plain(i))
      if counts then
        quiet = false
      end
      -- the edges of the set always: REAPER bends all regions of it alike then
      if counts or i == 0 or i == n or all and inside then
        put(to[i], from[i])
      end
    end
  end
  local a0, b0 = F.back(plan, a), F.back(plan, b)
  if quiet and abs(a0 - a) <= 1e-7 and abs(b0 - b) <= 1e-7 then
    return scaled(m.base, m.scale), true
  end
  put(a, a0)
  put(b, b0)
  local s0, s1 = min(a0, from[0]), max(b0, from[n])
  for _, q in ipairs(m.base) do -- the bends that were there before
    local t0 = m.pos + q[1] / m.rate
    if t0 > s0 and t0 < s1 then
      own[#own + 1] = { (F.forth(plan, t0) - m.pos) * m.rate, q[1], true }
    end
  end
  table.sort(own, function(p, q)
    if p[1] ~= q[1] then
      return p[1] < q[1]
    end
    return p[2] < q[2]
  end)
  local list = {}
  -- a marker of the base right on a point or an edge is the same marker
  for _, q in ipairs(own) do
    local l = list[#list]
    if l and (q[1] - l[1] < 5e-6 or q[2] - l[2] < 5e-6) then
      if l[3] and not q[3] then
        list[#list] = q
      end
    else
      list[#list + 1] = q
    end
  end
  local ours = {}
  for i, q in ipairs(list) do
    ours[i] = {
      q[1],
      source_at(m.base, m.off, q[2]),
      list[i + 1] and slope_of(m.base, q[2], list[i + 1][2]) or 0,
    }
  end
  -- markers further out, heard only when somebody pulls the edge out again, stay as they are, as long as they fit
  local now, o = {}, {}
  for i, q in ipairs(m.now) do
    now[i] = { q[1] / m.scale, q[2], q[3] }
  end
  local function fits(p, q)
    local d, s = q[1] - p[1], q[2] - p[2]
    return d > 1e-4 and s > 0 and d / s <= PULL and d / s >= SQUEEZE
  end
  local head, l, tail = {}, ours[1], ours[#ours][1]
  for i = #now, 1, -1 do
    local q = now[i]
    if q[1] < l[1] - 1e-4 and fits(q, l) then
      head[#head + 1] = { q[1], q[2], slope_of(now, q[1], l[1]) }
      l = q
    end
  end
  for i = #head, 1, -1 do
    o[#o + 1] = head[i]
  end
  for _, q in ipairs(ours) do
    o[#o + 1] = q
  end
  for _, q in ipairs(now) do
    l = o[#o]
    if q[1] > tail + 1e-4 and fits(l, q) then
      l[3] = slope_of(now, l[1], q[1])
      o[#o + 1] = { q[1], q[2], 0 }
    end
  end
  -- an edge that changes nothing, because a marker outside does its work
  for _, at in ipairs({ 0, size }) do
    for i = 2, #o - 1 do
      local p, q, s = o[i - 1], o[i], o[i + 1]
      if
        abs(q[1] - at) < 1e-9
        and p[3] == 0
        and q[3] == 0
        and abs((q[1] - p[1]) * (s[2] - p[2]) - (q[2] - p[2]) * (s[1] - p[1]))
          < 1e-7 * (s[1] - p[1])
      then
        table.remove(o, i)
        break
      end
    end
  end
  for _, q in ipairs(o) do
    q[1] = q[1] * m.scale
  end
  return o, false
end
function F.blocked(doc) -- why nothing can be written, or nil
  local many = #doc.members > 1
  if doc.frozen then
    return "A track that was flexed together with this one is frozen. Unfreeze it first."
  end
  if on(1135) and on(40576) then
    return "Regions are locked in REAPER's lock settings."
  end
  if on(1135) and on(41854) then
    return "Stretch markers are locked in REAPER's lock settings."
  end
  for _, m in ipairs(doc.members) do
    if
      not r.ValidatePtr2(0, m.it, "MediaItem*") or not r.ValidatePtr2(0, m.tk, "MediaItem_Take*")
    then
      return "The region is not there any more."
    end
    -- first: REAPER locks the regions of a frozen track
    if r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(m.it), "I_FREEZECOUNT") > 0 then
      return many and "One of these tracks is frozen. Unfreeze it first."
        or "This track is frozen. Unfreeze it first."
    end
    if m.added and floor(r.GetMediaItemInfo_Value(m.it, "C_LOCK")) & 1 == 1 then
      return "A region that was flexed together with this one is locked. Unlock it first."
    end
    if floor(r.GetMediaItemInfo_Value(m.it, "C_LOCK")) & 1 == 1 then
      return many and "One of these regions is locked. Unlock it first."
        or "This region is locked. Unlock it first."
    end
    local q = info(m.it, m.tk)
    if
      abs(q.pos - m.pos) > SAME
      or abs(q.len - m.len) > SAME
      or abs(q.rate - m.speed) > 1e-9
      or abs(q.start - m.start) > SAME
      or not same_map(m.now, (markers(m.tk, m.len * m.speed)))
    then
      return "The region has changed meanwhile. Try again."
    end
  end
end
-- The take gets these markers. Without any, the start in the source counts again (off), and a tempo
-- change that REAPER put into the markers becomes the speed of the
-- take (g: how much of the source goes by per place)
local function put_markers(m, list, off, g)
  for _, q in ipairs(list) do
    if abs(q[1]) < 1e-12 then
      q[1] = 0
    end
  end
  if m.broken or not same_map(list, m.now) then
    m.broken = false
    r.DeleteTakeStretchMarkers(m.tk, 0, r.GetTakeNumStretchMarkers(m.tk))
    for _, q in ipairs(list) do
      r.SetTakeStretchMarker(m.tk, -1, q[1], q[2])
    end
    for i, q in ipairs(list) do
      if q[3] ~= 0 then
        r.SetTakeStretchMarkerSlope(m.tk, i - 1, q[3])
      end
    end
    m.now = copy(list)
  end
  if #list == 0 then
    local d = off - m.start
    if m.loop and m.size > 0 then
      d = around(d, m.size)
    end
    if abs(d) > SAME then
      -- in a loop REAPER writes the place in the first round
      m.start = off
      if m.loop and m.size > 0 then
        m.start = off % m.size
      end
      r.SetMediaItemTakeInfo_Value(m.tk, "D_STARTOFFS", m.start)
    end
    if g ~= 1 then
      m.speed = m.speed * g
      r.SetMediaItemTakeInfo_Value(m.tk, "D_PLAYRATE", m.speed)
    end
  end
end
-- all that can be told are held, and at least one can. nil: nobody can tell yet
local function rings(doc, heard)
  local any
  for _, m in ipairs(doc.members) do
    local v = held(m, heard.list, function(f)
      return f and f()
    end)
    if v == false then
      return 0
    elseif v then
      any = 1
    end
  end
  return any
end
local function put_fade(m, v)
  if not m.chosen and abs(v - m.fade) > 1e-9 then
    r.SetMediaItemTakeInfo_Value(m.tk, "F_STRETCHFADESIZE", v)
    m.fade = r.GetMediaItemTakeInfo_Value(m.tk, "F_STRETCHFADESIZE")
  end
end
local function put_flags(m, v)
  if v ~= m.flags then
    r.SetMediaItemTakeInfo_Value(m.tk, "I_STRETCHFLAGS", v)
    m.flags = v
  end
end
-- a sound that is there stays, until another one is chosen for all
local function flags_of(doc, m)
  local sound = doc.set.sound
  if m.play and (SOUND[m.play & 7] == sound or sound == doc.sound) then
    return m.flags & ~7 | m.play & 7
  end
  return m.flags & ~7 | (BITS[sound] or 0)
end
-- the regions sound like this plan already. false after a change, or when a quantised region was
-- moved on the time line
function F.same(doc, plan)
  for _, m in ipairs(doc.members) do
    if not same_sound(result(m, plan), m.now, m) then
      return false
    end
  end
  return true
end
-- What Flex knows about a region, as text in its take. id: the same one for all of a set, heard:
-- {list = hits, ends = where they were looked for}
local function remember(doc, m, id, heard, part)
  local function p(t)
    return (t - m.pos) * m.rate
  end
  local function h(t)
    return p(t + doc.pos)
  end
  local e, pins, size = {}, {}, m.len * m.speed
  for k, t in ipairs(doc.edges) do
    e[k] = short(p(t))
  end
  for k, q in ipairs(doc.pins) do
    pins[k] = { p(q[1]), p(q[2]), q[3] }
  end
  -- further, for when it is pulled out
  local beats = beats_under(
    m,
    min(0, m.now[1] and m.now[1][1] or 0) - 60,
    max(size, m.now[1] and m.now[#m.now][1] or 0) + 60
  )
  local text = table.concat(
    {
      "1",
      set_text(doc.set),
      hand_text(doc.hand, h),
      map_text(m.base, num),
      map_text(m.now, short),
      table.concat(e, ":"),
      ("off=%s;scale=%s;gap=%s;flags=%d;pos=%s;len=%s;start=%s;behind=%s;me=%s;track=%s;mode=%d;play=%d;id=%s;cut=%d;of=%d;ends=%s%s"):format(
        num(m.off),
        num(m.scale),
        num(doc.gap),
        m.before,
        num(m.pos),
        num(size),
        num(m.start),
        num(doc.behind),
        guid(m.it),
        guid(r.GetMediaItemTrack(m.it), true),
        m.flags,
        m.play or m.flags,
        id,
        (doc.cut[1] and 1 or 0) + (doc.cut[2] and 2 or 0),
        #doc.members,
        table.concat(
          {
            short(p(heard.ends[1])),
            short(p(heard.ends[2])),
            short(p(heard.ends[3])),
            short(p(heard.ends[4])),
          },
          ":"
        ),
        (doc.ring and ";ring=" .. doc.ring or "")
          .. (m.chosen and ";fade=-1" or abs(m.fade - m.plain) > 1e-9 and ";fade=" .. num(m.plain) or "")
          .. (
            part
              and (";part=%s:%s:%s:%s:%d"):format(
                short(p(part[1][1])),
                short(p(part[1][2])),
                short(p(part[1][3])),
                short(p(part[1][4])),
                (part[2] and 1 or 0) + (part[3] and 2 or 0)
              )
            or ""
          )
      ),
      map_text(beats, short),
      map_text(pins, short),
      m.first and num(m.first.off) .. ";" .. num(m.first.g) .. ";" .. map_text(m.first.map, num)
        or "",
      hits_text(heard.list, p),
    },
    "|"
  )
  r.GetSetMediaItemTakeInfo_String(m.tk, KEY, text, true)
  m.text = text
  m.mem = parse(text)
end
-- true; false when there is nothing to do; false and a sentence when it is not possible. The caller
-- makes the undo step: U.change(name, function() return (F.write(doc, plan)) end, 4)
function F.write(doc, plan)
  local why = F.blocked(doc)
  if why then
    return false, why
  end
  local lists, quiet, new = {}, {}, state_text(doc) ~= doc.asked
  for i, m in ipairs(doc.members) do
    lists[i], quiet[i] = result(m, plan)
    if not same_sound(lists[i], m.now, m) then
      new = true
    end
  end
  if not new then
    return false
  end
  -- they do already what is wanted
  for i, m in ipairs(doc.members) do
    if not quiet[i] and same_sound(lists[i], m.now, m, true) then
      lists[i] = m.now
    end
  end
  local id = r.genGuid(""):gsub("%W", "") -- by this the regions of a set are known later
  local heard, idle = plan.heard, true
  for i in ipairs(doc.members) do
    idle = idle and quiet[i]
  end
  if not idle and doc.ring == nil then
    doc.ring = rings(doc, heard)
  end
  for i, m in ipairs(doc.members) do
    put_fade(m, not idle and doc.ring == 1 and HOLD or m.plain)
    put_markers(m, lists[i], m.off, 1 / m.scale)
    local flags = flags_of(doc, m)
    -- Nothing of ours is in there: markers of its own are played as without Flex, unless somebody
    -- chose the sound just now
    put_flags(
      m,
      not (idle and doc.set.sound == doc.sound) and flags or m.bent and m.before or m.flags
    )
    m.play = flags
    m.bent = not quiet[i]
    if #lists[i] == 0 then
      if m.first and m.scale ~= 1 then
        moved(m.first, 1 / m.scale, 0)
      end
      m.scale = 1
    end
    remember(doc, m, id, heard, plan.part)
    r.UpdateItemInProject(m.it)
  end
  doc.foreign, doc.mixed, doc.asked, doc.id, doc.sound =
    false, false, state_text(doc), id, doc.set.sound
  last_sets, last_parts = nil, nil
  doc.heard = { list = heard.list, sense = doc.set.sense, ends = heard.ends }
  doc.part = plan.part
  return true
end
-- Two regions of one track that sound one after the other without a pause: moved alone, one of them
-- would leave a gap or a broken crossfade. Second value: they overlap
function F.beside(x, y)
  local track = r.GetMediaItemTrack(x)
  if x == y or track ~= r.GetMediaItemTrack(y) then
    return false
  end
  local mode = r.GetMediaTrackInfo_Value(track, "I_FREEMODE")
  if
    mode ~= 0
    and not (
      mode == 2
      and r.GetMediaItemInfo_Value(x, "I_FIXEDLANE") == r.GetMediaItemInfo_Value(y, "I_FIXEDLANE")
    )
  then
    return false
  end
  local a, p = r.GetMediaItemInfo_Value(x, "D_POSITION"), r.GetMediaItemInfo_Value(y, "D_POSITION")
  local both = min(
    a + r.GetMediaItemInfo_Value(x, "D_LENGTH"),
    p + r.GetMediaItemInfo_Value(y, "D_LENGTH")
  ) - max(a, p)
  return both > -NEAR, both > NEAR
end
-- Moves all these regions together so many ms earlier (less than 0: later), so that a take that
-- lies beside the grid as a whole lies on it: F.shift(items, F.fit(doc, plan).shift). Nothing else
-- changes. True, or false and why. Automation goes along or stays, as chosen in REAPER. Read them
-- again afterwards, and one undo step around all of it
function F.shift(items, ms)
  local doc, why = F.read(items)
  if not doc then
    return false, why
  end
  why = F.blocked(doc)
  if why then
    return false, why
  end
  if on(1135) and on(40579) then
    return false, "Moving regions is locked in REAPER's lock settings."
  end
  local d, mine, many = -(ms or 0) / 1000, {}, #doc.members > 1
  if abs(d) < SAME then
    return false, "There is nothing to move."
  end
  for _, m in ipairs(doc.members) do
    mine[m.it] = true
  end
  for _, m in ipairs(doc.members) do
    if m.pos + d < 0 then
      return false,
        many and "One of the regions would begin before the start of the project."
          or "The region would begin before the start of the project."
    end
    local track = r.GetMediaItemTrack(m.it)
    local mode = r.GetMediaTrackInfo_Value(track, "I_FREEMODE")
    local a, b = m.pos, m.pos + m.len
    for i = 0, r.CountTrackMediaItems(track) - 1 do
      local x = r.GetTrackMediaItem(track, i)
      if
        not mine[x]
        and r.GetActiveTake(x)
        and (
          mode == 0
          or mode == 2
            and r.GetMediaItemInfo_Value(x, "I_FIXEDLANE") == r.GetMediaItemInfo_Value(
              m.it,
              "I_FIXEDLANE"
            )
        )
      then
        local p = r.GetMediaItemInfo_Value(x, "D_POSITION")
        local q = p + r.GetMediaItemInfo_Value(x, "D_LENGTH")
        local how = no_flex(x, r.GetActiveTake(x)) and "Move them by hand."
          or "Select both, then they move together."
        local touch, over = F.beside(m.it, x)
        if over then
          return false, "It is crossfaded with the region next to it. " .. how
        end
        if touch then
          return false,
            "It touches the region next to it, and one of them alone would leave a gap or an overlap. "
              .. how
        end
        if min(b, q) - max(a, p) + (p < a and -d or d) > SAME then
          return false, "It would lie over the region next to it. " .. how
        end
      end
    end
  end
  -- REAPER's own nudge takes the automation along when it should. It moves what is selected and,
  -- with these switched on, also the others of its group and all regions behind it
  local chosen, ripple, group = {}, on(40311) and 40311 or on(40310) and 40310, on(1156)
  r.PreventUIRefresh(1)
  for i = 0, r.CountMediaItems(0) - 1 do
    local x = r.GetMediaItem(0, i)
    if r.IsMediaItemSelected(x) then
      chosen[#chosen + 1] = x
    end
  end
  if ripple then
    r.Main_OnCommand(40309, 0)
  end
  if group then
    r.Main_OnCommand(1156, 0)
  end
  r.SelectAllMediaItems(0, false)
  for _, m in ipairs(doc.members) do
    r.SetMediaItemSelected(m.it, true)
  end
  r.ApplyNudge(0, 0, 0, 1, abs(d), d < 0, 0)
  r.SelectAllMediaItems(0, false)
  for _, x in ipairs(chosen) do
    r.SetMediaItemSelected(x, true)
  end
  if group then
    r.Main_OnCommand(1156, 0)
  end
  if ripple then
    r.Main_OnCommand(ripple, 0)
  end
  for _, m in ipairs(doc.members) do
    if abs(r.GetMediaItemInfo_Value(m.it, "D_POSITION") - m.pos - d) > 1e-10 then
      r.SetMediaItemInfo_Value(m.it, "D_POSITION", m.pos + d)
    end
  end
  r.PreventUIRefresh(-1)
  r.UpdateArrange()
  last_sets, last_parts = nil, nil
  return true
end
-- As it was before Flex ever touched it, whatever was done to the markers since. Only where none of
-- the markers of Flex was left when somebody changed them, the region
-- stays as he made it: there is nothing of Flex to remove any more. false when Flex was never here
function F.clear(doc)
  local any = false
  for _, m in ipairs(doc.members) do
    if m.text ~= "" then
      any = true
    end
  end
  if not any then
    return false
  end
  local why = F.blocked(doc)
  if why then
    return false, why
  end
  for _, m in ipairs(doc.members) do
    if m.text ~= "" then
      local f = original(m.base, m.off, m.scale, m.first)
      put_markers(m, f.map, f.off, f.g)
      put_flags(m, m.before)
      put_fade(m, m.plain)
      m.plain, m.chosen = m.fade, false
      r.GetSetMediaItemTakeInfo_String(m.tk, KEY, "", true)
      m.text, m.mem, m.first, m.base, m.off, m.scale, m.rate =
        "", nil, nil, copy(f.map), f.off, 1, m.speed
      m.bent, m.play = false, m.flags & 7 ~= 0 and m.flags or nil
      r.UpdateItemInProject(m.it)
    end
  end
  doc.set, doc.hand, doc.pins, doc.heard, doc.last, doc.part, doc.id, doc.ring =
    F.defaults(), {}, {}, nil, nil, nil, nil, nil
  last_sets, last_parts = nil, nil
  doc.gap = GAP
  doc.foreign, doc.mixed, doc.edges, doc.cut =
    false, false, { doc.pos, doc.pos, doc.stop, doc.stop }, { false, false }
  doc.set.sound = sound_of(doc.order)
  doc.sound = doc.set.sound
  doc.asked = state_text(doc)
  return true
end
-- The word of the user, stronger than what the hits say, and kept when Flex is removed. Both true,
-- or false and why. One undo step around it, with the write that follows
-- groups: a list of lists of regions (or of single regions): each is a player of his own, nobody
-- else belongs to him. Regions that were flexed as one before sound the same
-- afterwards. But each group has its own memory then: its own base, settings and edges, and of what
-- the hand did the parts at its own hits (lists: the hits of each group, as F.hits
-- gives them; without them all of it stays). F.same says false when the plan of a group alone is
-- another one than that of all: write it in the same undo step
function F.apart(groups, lists)
  local docs = {}
  for i, g in ipairs(groups) do
    local d = F.read(type(g) == "table" and g or { g })
    if d then
      local why = F.blocked(d)
      if why then
        return false, why
      end
      docs[#docs + 1] = { d, lists and lists[i] }
    end
  end
  -- where the sets begin and end now: an edge that was only an edge of the others is no edge of the
  -- group
  local whole = {}
  for _, x in ipairs(docs) do
    for _, m in ipairs(x[1].members) do
      if m.mem and m.mem.id then
        local w = whole[m.mem.id] or { m.pos, m.pos + m.len }
        whole[m.mem.id] = { min(w[1], m.pos), max(w[2], m.pos + m.len) }
      end
    end
  end
  for _, x in ipairs(docs) do
    local doc, hits, own = x[1], x[2], nil
    for _, m in ipairs(doc.order) do
      own = own or m.mem and m.mem.id
    end
    if own then
      local w, e = whole[own], doc.edges
      if abs(doc.pos - w[1]) > SAME then
        e[1], e[2], doc.cut[1] = doc.pos, doc.pos, false
      end
      if abs(doc.stop - w[2]) > SAME then
        e[3], e[4], doc.cut[2] = doc.stop, doc.stop, false
      end
      if hits then
        local l = {}
        for _, h in ipairs(doc.hand) do
          local mine = h.own
          for _, q in ipairs(hits) do
            mine = mine or abs(q.t - doc.pos - h.t) < HAND
          end
          if mine then
            l[#l + 1] = h
          end
        end
        doc.hand = l
      end
      local id = r.genGuid(""):gsub("%W", "")
      for _, m in ipairs(doc.members) do
        if m.mem then
          remember(doc, m, id, { list = {}, ends = { e[1], e[2], e[3], e[4] } })
        end
      end
    end
    local name = guid(doc.lead.it)
    for _, m in ipairs(doc.members) do
      r.GetSetMediaItemInfo_String(m.it, WORD, "apart=" .. name, true)
    end
  end
  last_sets, last_parts = nil, nil
  return #docs > 0
end
-- all of them are one take: they get one time map from now on
function F.together(items)
  local doc, why = F.read(items)
  if not doc then
    return false, why
  end
  why = F.blocked(doc)
  if why then
    return false, why
  end
  local name = guid(doc.lead.it)
  for _, m in ipairs(doc.members) do
    r.GetSetMediaItemInfo_String(m.it, WORD, "with=" .. name, true)
  end
  last_sets, last_parts = nil, nil
  return true
end
-- for the tests
F.test = {
  forget = function()
    bled, rung = {}, {}
  end,
  held = held,
  bleed = bleed,
  lag = lag,
  settle = settle,
  source_at = source_at,
  place_of = place_of,
  slope_of = slope_of,
}
return F
