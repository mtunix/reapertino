-- The engine of Flex Pitch: which note goes where, and the curve that takes the sound there. No window here (reapertino_panel_pitch.lua), and nothing about how a
-- region is written (reapertino_pitch_region.lua); what was sung comes from reapertino_pitch_ear.lua. docs/development/pitch.md has the rules and the words.
--
-- A note is taken apart into three layers: its centre (one number), the drift (how the centre wanders: scoops, sagging ends) and the vibrato (what swings around it).
-- Each of them is changed alone and the others stay as they were sung. So nothing is ever replaced by a drawn line, and a note nobody changed gets a correction of
-- exactly 0. Times are seconds in the source, pitches are MIDI numbers with a fraction (69 = A4 = 440 Hz), corrections are semitones.
local E = {}
local floor, ceil, max, min, abs, huge = math.floor, math.ceil, math.max, math.min, math.abs, math.huge
local LEGATO = .045                              -- notes with a smaller gap between them are sung in one breath: the correction glides from one to the other
local GLIDE = .070                               -- so far into each note such a glide may reach
local SOFT = .05                               -- seconds a correction takes at least to change between two notes that touch
local SWING = .20                                -- the window that tells drift from vibrato, about one swing of a slow vibrato
local TINY = 1e-4                                -- a hundredth of a cent: nothing
E.RANGE = {tune = {-50, 50}, correct = {0, 100}, steady = {0, 100}, gain = {-24, 12}, form = {-12, 12}, vib = {0, 3}, tilt = {-3, 3}}

-- scales ----------------------------------------------------------------------------------------------------------------
E.SCALES = {{"chromatic", "All Notes", {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11}}, {"major", "Major", {0, 2, 4, 5, 7, 9, 11}}, {"minor", "Minor", {0, 2, 3, 5, 7, 8, 10}},
  {"harmonic", "Harmonic Minor", {0, 2, 3, 5, 7, 8, 11}}, {"dorian", "Dorian", {0, 2, 3, 5, 7, 9, 10}}, {"mixolydian", "Mixolydian", {0, 2, 4, 5, 7, 9, 10}},
  {"pentamajor", "Major Pentatonic", {0, 2, 4, 7, 9}}, {"pentaminor", "Minor Pentatonic", {0, 3, 5, 7, 10}}, {"blues", "Minor Blues", {0, 3, 5, 6, 7, 10}}}
local STEPS = {}; for _, s in ipairs(E.SCALES) do local o = {}; for _, k in ipairs(s[3]) do o[k] = true end STEPS[s[1]] = o end
E.NAMES = {[0] = "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"}
function E.name(p, cents)                        -- "C3", as Logic counts (60 = C3); with cents "C3 +12"
  local n = floor(p + .5); local s = E.NAMES[n % 12] .. (n // 12 - 2); if not cents then return s end
  local c = floor((p - n) * 100 + .5); return c == 0 and s or ("%s %+d"):format(s, c)
end
function E.in_scale(set, n) local s = STEPS[set.scale] or STEPS.chromatic; return s[(n - (set.root or 0)) % 12] == true end
function E.nearest(set, p)                       -- the note of the scale that is nearest; exactly between two the lower one, so it does not depend on rounding
  local n = floor(p + .5); if E.in_scale(set, n) then return n end
  for d = 1, 12 do local a, b = n - d, n + d; local x, y = E.in_scale(set, a), E.in_scale(set, b)
    if x and y then return p - a <= b - p and a or b elseif x or y then
      -- the other side may still be nearer by the fraction of p
      local c = x and a or b; local o = x and n + d + 1 or n - d - 1; if E.in_scale(set, o) and abs(o - p) < abs(c - p) then return o end return c end end
  return n
end
function E.step(set, p, by)                      -- the next note of the scale above or below, for the arrow keys. From beside the notes first to the next one in that direction
  local n = by > 0 and floor(p + 1e-6) + 1 or ceil(p - 1e-6) - 1; for _ = 1, 12 do if E.in_scale(set, n) then return n end n = n + (by > 0 and 1 or -1) end return n
end

-- settings: on (false: it sounds as recorded, everything stays known), correct (how far all notes that nobody placed by hand go to their note), steady (how much of
-- the drift is taken out of them), root 0..11 and scale, tune (in cents: the whole line was sung that much beside the pitch. A C 44 cents sharp of a singer who is always 39 flat was
-- meant as a C#. The notes still go to the pitch of the project, this only tells which note was meant)
function E.defaults() return {on = true, correct = 0, steady = 0, tune = 0, root = 0, scale = "chromatic"} end

-- notes -----------------------------------------------------------------------------------------------------------------
-- {a, b, p = the centre as sung, to = where the hand put it, t0, t1 = how much the beginning and the end are bent, vib = factor of the vibrato, gain = dB, form = semitones of the
-- formants, own = its edges were made by hand}. What nobody changed is nil
local EDITS = {"to", "t0", "t1", "vib", "gain", "form"}
function E.touched(n) for _, k in ipairs(EDITS) do if n[k] then return true end end return false end
function E.goal(set, n) if n.to then return n.to end if set.correct <= 0 then return n.p end return n.p + (E.nearest(set, n.p - (set.tune or 0) / 100) - n.p) * set.correct / 100 end          -- where its centre is going
function E.meant(set, n) return E.nearest(set, n.p - (set.tune or 0) / 100) end          -- the note that was sung
-- where the hand put a note, which note is that? With a tuning a place between the sung pitch and the note that was meant still means that one: a note left as sung does not become another
local function still(set, n) if (set.tune or 0) ~= 0 then local m = E.meant(set, n); if abs(n.to - m) <= abs(n.p - m) + .15 then return m end end end
local function aim(set, n) return still(set, n) or E.nearest(set, n.to) end
function E.named(set, n) if set.on and n.to then return still(set, n) or floor(n.to + .5) end if set.on and set.correct > 0 then return E.meant(set, n) end return floor(n.p - (set.tune or 0) / 100 + .5) end          -- the name it has everywhere
function E.target(set, n) return n.to and aim(set, n) or E.meant(set, n) end          -- the perfect note for it
function E.beside(set, n, now) if now and set.on and n.to then return n.to - aim(set, n) end return (now and set.on and E.goal(set, n) or n.p) - E.meant(set, n) end          -- how far it is from that, in semitones; now: after the correction
local function clean(n) for _, k in ipairs(EDITS) do local v = n[k]; if v and (k == "vib" and abs(v - 1) < 1e-6 or k ~= "vib" and k ~= "to" and abs(v) < 1e-6) then n[k] = nil end end return n end
local function held(k, v) local q = E.RANGE[k]; return max(q[1], min(q[2], v)) end
function E.copy(notes) local o = {}; for i, n in ipairs(notes) do local c = {}; for k, v in pairs(n) do if k ~= "body" then c[k] = v end end o[i] = c end return o end

local function frames(tr, a, b)                  -- the frames of a time, at least one
  local i, j = ceil((a - tr.t0) / tr.dt - 1e-6) + 1, floor((b - tr.t0) / tr.dt + 1e-6) + 1; i = max(1, min(tr.n, i)); return i, max(i, min(tr.n, j))
end
local function smooth(x, n, w)                   -- the mean of w frames to each side, twice; beyond the ends the line goes on as it came: a scoop stays a scoop
  if w < 1 or n < 3 then return x end w = min(w, (n - 1) // 2)
  for _ = 1, 2 do
    local s, o = {[0] = 0}, {}; local a, b = 2 * x[1], 2 * x[n]
    local function at(i) if i < 1 then return a - x[2 - i] elseif i > n then return b - x[2 * n - i] end return x[i] end
    local sum = 0; for i = 1 - w, 1 + w do sum = sum + at(i) end o[1] = sum / (2 * w + 1)
    for i = 2, n do sum = sum + at(i + w) - at(i - w - 1); o[i] = sum / (2 * w + 1) end x = o
  end
  return x
end
-- the layers of a note, kept with it as long as its edges stay
local function body(tr, n)
  local q = n.body; if q and q.tr == tr and q.a == n.a and q.b == n.b then return q end
  local i, j = frames(tr, n.a, n.b); local m, x = j - i + 1, {}; local last
  for k = 1, m do local p = tr.p[i + k - 1]; if p and abs(p - n.p) > 7 then p = nil end x[k] = p or false; if p then last = last or k end end
  if not last then for k = 1, m do x[k] = n.p end else          -- holes: a straight line between what is known
    for k = 1, last - 1 do x[k] = x[last] end
    local k = last; while k <= m do if x[k] then last = k; k = k + 1 else local e = k; while e <= m and not x[e] do e = e + 1 end
      local u, v = x[last], e <= m and x[e] or x[last]; for z = k, e - 1 do x[z] = u + (v - u) * (z - last) / (e - last) end k = e end end end
  local slow = smooth(x, m, floor(SWING / 2 / tr.dt + .5)); local vib = {}; for k = 1, m do vib[k] = x[k] - slow[k] end
  q = {tr = tr, a = n.a, b = n.b, i = i, j = j, m = m, heard = x, slow = slow, swing = vib}; n.body = q; return q
end
E.body = body
local function ease(x) x = max(0, min(1, x)); return x * x * (3 - 2 * x) end

-- the correction of all notes, frame by frame: {t0, dt, n, shift, gain, form = {[frame] = value}, first, last}. Frames without a value belong to no note. to be drawn and to be written
function E.curve(tr, notes, set)
  local out = {t0 = tr.t0, dt = tr.dt, n = tr.n, shift = {}, gain = {}, form = {}, owner = {}}; if not set.on then return out end
  local S, G, O, W = out.shift, out.gain, out.form, out.owner; local reach = max(1, floor(GLIDE / tr.dt + .5)); local parts = {}
  for x, n in ipairs(notes) do
    local q = body(tr, n); local m = q.m; local by, keep, vib = E.goal(set, n) - n.p, 1 - set.steady / 100, n.vib or 1
    local before, after = notes[x - 1], notes[x + 1]; before = before and n.a - before.b < LEGATO and before; after = after and after.a - n.b < LEGATO and after
    local z = min(reach, max(1, floor(m * .4))); local c = {}
    for k = 1, m do
      local u = m > 1 and (k - 1) / (m - 1) or .5
      -- where a glide leads to a neighbour the drift is the glide itself: it stays as it was sung
      local w = 1; if before then w = min(w, ease((k - 1) / z)) end if after then w = min(w, ease((m - k) / z)) end
      local v = by; if keep < 1 then v = v - (q.slow[k] - n.p) * (1 - keep) * w end if vib ~= 1 then v = v + q.swing[k] * (vib - 1) * w end
      if n.t0 then v = v + n.t0 * (1 - ease(u * 2)) end if n.t1 then v = v + n.t1 * ease(u * 2 - 1) end
      c[k] = v
    end
    parts[x] = {q = q, c = c, z = z, after = after, by = by}
    for k = 1, m do local i = q.i + k - 1; S[i], G[i], O[i], W[i] = c[k], n.gain or 0, n.form or 0, x end
  end
  -- From one note into the next: the correction changes once and softly, just while the voice glides. So a glide of 5 semitones that shall be one of 4 stays a glide of the same
  -- shape, and what the voice does shortly before and after it stays as it was sung
  for x, A in ipairs(parts) do local B = A.after and parts[x + 1]; if B then
    local n, o = notes[x], notes[x + 1]; local i0, i1 = A.q.j - A.z + 1, B.q.i + B.z - 1; local ca, cb = A.c[A.q.m], B.c[1]
    if abs(ca - cb) > TINY or i1 - i0 > A.z + B.z then
      local far = o.p - n.p; local from, to
      if abs(far) > .4 then                      -- the glide: around the place where the voice is half way
        local edge, half, best = (A.q.j + B.q.i) / 2, nil, nil; local function way(i) local h = tr.p[i]; return h and (h - n.p) / far end
        for i = i0, i1 - 1 do local a, b = way(i), way(i + 1); if a and b and a < .5 and b >= .5 then local d = abs(i - edge); if not best or d < best then half, best = i, d end end end
        if half then from, to = half, half + 1; while from > i0 and (way(from) or 0) > .1 do from = from - 1 end while to < i1 and (way(to) or 1) < .9 do to = to + 1 end end
      end
      if not from then from, to = A.q.j, B.q.i end
      local least = SOFT / tr.dt; if to - from < least then local c = (from + to) / 2; from, to = c - least / 2, c + least / 2 end          -- a voice never jumps
      if from < i0 then to, from = min(i1, max(to, i0 + least)), i0 end if to > i1 then from, to = max(i0, min(from, i1 - least)), i1 end
      for i = i0, i1 do
        local v = ease((i - from) / max(1, to - from)); local a, b = i <= A.q.j and A.c[i - A.q.i + 1] or ca, i >= B.q.i and B.c[i - B.q.i + 1] or cb
        S[i] = a + (b - a) * v; if not W[i] then W[i], G[i], O[i] = x, n.gain or 0, n.form or 0 end
      end
    end
  end end
  for i, v in pairs(S) do if abs(v) < TINY then S[i] = 0 end end
  return out
end
function E.idle(notes, set)                      -- would nothing change the sound?
  if not set.on then return true end
  for _, n in ipairs(notes) do if abs(E.goal(set, n) - n.p) > TINY or n.t0 or n.t1 or n.vib or n.gain or n.form then return false end end
  return set.steady <= 0
end

-- a row of values as few points as possible, at most tol beside it: {{x, v}, ...}, x = i. Frames without a value end a piece
function E.points(v, from, to, tol)
  local keep, stack = {[from] = true, [to] = true}, {{from, to}}
  while #stack > 0 do
    local s = table.remove(stack); local a, b = s[1], s[2]; local va, vb, best, d = v[a], v[b], nil, tol
    for i = a + 1, b - 1 do local e = abs(v[i] - (va + (vb - va) * (i - a) / (b - a))); if e > d then best, d = i, e end end
    if best then keep[best] = true; stack[#stack + 1] = {a, best}; stack[#stack + 1] = {best, b} end
  end
  local o = {}; for i = from, to do if keep[i] then o[#o + 1] = {i, v[i]} end end return o
end

-- what the hand does. Each works on a list of notes that belongs to the caller and says whether something changed ---------------------------------
function E.put(n, p) p = max(0, min(127, p)); if n.to and abs(n.to - p) < 1e-9 then return false end n.to = p; return true end
function E.perfect(set, n) return E.put(n, E.target(set, n)) end
function E.as_sung(n) return E.put(n, n.p) end   -- stays there, whatever the slider does
function E.change(n, k, v) local was = n[k]; n[k] = held(k == "t0" and "tilt" or k == "t1" and "tilt" or k, v); clean(n); return n[k] ~= was end
function E.reset(n) local was = E.touched(n); for _, k in ipairs(EDITS) do n[k] = nil end return was end
function E.at(notes, t)                          -- the number of the note at a time
  local lo, hi = 0, #notes; while lo < hi do local m = (lo + hi + 1) // 2; if notes[m].a <= t then lo = m else hi = m - 1 end end
  return lo > 0 and t < notes[lo].b and lo or nil
end
local SHORT = .03
-- measure(a, b) gives the centre of a piece, E.measure of the ear
function E.split(notes, i, t, measure)
  local n = notes[i]; if not n or t < n.a + SHORT or t > n.b - SHORT then return false end
  local o = {}; for k, v in pairs(n) do if k ~= "body" then o[k] = v end end
  local was = n.p; o.a, n.b, n.own, o.own, n.body = t, t, true, true, nil; n.p, o.p = measure(n.a, n.b) or was, measure(o.a, o.b) or was
  if n.to then local by = n.to - was; n.to, o.to = n.p + by, o.p + by end          -- it sounds as before the cut
  o.t0, n.t1 = nil, nil; table.insert(notes, i + 1, o); return true
end
function E.join(notes, i, measure)               -- a note with the next one. The settings of the longer one count
  local n, o = notes[i], notes[i + 1]; if not n or not o or o.a - n.b > .25 then return false end
  local long = n.b - n.a >= o.b - o.a and n or o; local by = long.to and long.to - long.p; local m = {a = n.a, b = o.b, own = true, vib = long.vib, gain = long.gain, form = long.form}
  m.p = measure(m.a, m.b) or long.p; m.to = by and m.p + by; notes[i] = m; table.remove(notes, i + 1); return true
end

-- Notes that the ear finds later (more of the file came to light, or a newer ear) are put beside those that are known already: what the hand did is never lost
function E.merge(known, new)
  local o, k = {}, 1; for i, n in ipairs(known) do o[i] = n end
  for _, n in ipairs(new) do
    while known[k] and known[k].b <= n.a + 1e-6 do k = k + 1 end
    if not known[k] or known[k].a >= n.b - 1e-6 then o[#o + 1] = {a = n.a, b = n.b, p = n.p} end
  end
  table.sort(o, function(x, y) return x.a < y.a end); return o
end

-- what the whole line tells ---------------------------------------------------------------------------------------------
local KRUMHANSL = {major = {6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88}, minor = {6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17}}
-- the tuning of the singer against 440 Hz in cents (nil: it cannot be told), and the key the notes fit best: {root, scale, sure = 0..1}
function E.listen(notes)
  local x, y, w, c = 0, 0, 0, {}; for k = 0, 11 do c[k] = 0 end
  for _, n in ipairs(notes) do local d = min(1, n.b - n.a); local f = 2 * math.pi * n.p; x, y, w = x + d * math.cos(f), y + d * math.sin(f), w + d end
  local clear = w > 0 and math.sqrt(x * x + y * y) / w or 0; local tune = clear > .5 and #notes >= 8 and math.atan(y, x) / (2 * math.pi) * 100 or nil
  for _, n in ipairs(notes) do local k = floor(n.p - (tune or 0) / 100 + .5) % 12; c[k] = c[k] + min(1, n.b - n.a) end
  if #notes < 12 then return tune, nil end
  local mean = w / 12; for k = 0, 11 do mean = mean + (c[k] - mean) / (k + 1) end
  local best, next_one; for scale, q in pairs(KRUMHANSL) do local m = 0; for i = 1, 12 do m = m + q[i] / 12 end
    for root = 0, 11 do local a, b, s = 0, 0, 0; for k = 0, 11 do local u, v = c[(root + k) % 12] - mean, q[k + 1] - m; a, b, s = a + u * u, b + v * v, s + u * v end
      local f = a > 0 and s / math.sqrt(a * b) or 0; local e = {root = root, scale = scale, fit = f}
      if not best or f > best.fit then best, next_one = e, best elseif not next_one or f > next_one.fit then next_one = e end end end
  -- the notes that lie outside of it count as well: a key that leaves out what was sung for long is no key
  local out = 0; for k = 0, 11 do if not E.in_scale(best, k) then out = out + c[k] end end
  best.out, best.sure = out / max(w, 1e-9), max(0, min(1, best.fit)) * (1 - min(1, 4 * out / max(w, 1e-9))); return tune, best
end
function E.off(set, notes, now)                  -- how far the notes are from their notes on average, in cents; now: after the correction
  local s, w = 0, 0; for _, n in ipairs(notes) do local d = min(1, n.b - n.a); s, w = s + d * abs(E.beside(set, n, now)), w + d end
  return w > 0 and 100 * s / w or 0
end

-- the text in the take ---------------------------------------------------------------------------------------------------------------------------------------
-- 1|on=yes;correct=50;...|a:b:p:to:t0:t1:vib:gain:form:own,...   times in 10 millionths of a second since the end of the one before, pitches in 10 thousandths
local ORDER = {"on", "correct", "steady", "tune", "root", "scale"}
local function int(v) return ("%d"):format(floor(v + .5)) end
function E.text(set, notes)
  local s, o, last = {}, {}, 0; for i, k in ipairs(ORDER) do local v = set[k]; s[i] = k .. "=" .. (v == true and "yes" or v == false and "no" or type(v) == "number" and ("%.10g"):format(v) or v) end
  for i, n in ipairs(notes) do
    local a, b = floor(n.a * 1e7 + .5), floor(n.b * 1e7 + .5); local q = {int(a - last), int(b - a), int(n.p * 1e4)}; last = b
    for _, k in ipairs(EDITS) do q[#q + 1] = n[k] and int(n[k] * 1e4) or "" end q[#q + 1] = n.own and "1" or ""
    o[i] = (table.concat(q, ":"):gsub(":+$", ""))
  end
  return "1|" .. table.concat(s, ";") .. "|" .. table.concat(o, ",")
end
function E.parse(text)                           -- settings and notes; nil when there is nothing, second value true when it is from a newer version
  local v, s, l = (text or ""):match("^(%d+)|([^|]*)|([^|]*)"); if not v then return nil end if v ~= "1" then return nil, true end
  local set, notes, last = E.defaults(), {}, 0
  for k, x in s:gmatch("([%w_]+)=([^;]*)") do local d = set[k]
    if type(d) == "boolean" then set[k] = x == "yes" elseif type(d) == "number" then set[k] = tonumber(x) or d elseif d then set[k] = x end end
  set.correct, set.steady, set.root = held("correct", set.correct), held("steady", set.steady), floor(set.root) % 12; set.tune = held("tune", set.tune); if not STEPS[set.scale] then set.scale = "chromatic" end
  for one in l:gmatch("[^,]+") do
    local q = {}; for x in (one .. ":"):gmatch("([^:]*):") do q[#q + 1] = tonumber(x) or false end
    if not (q[1] and q[2] and q[3]) then return nil end
    local a = last + q[1]; last = a + q[2]; local n = {a = a / 1e7, b = last / 1e7, p = q[3] / 1e4}
    for i, k in ipairs(EDITS) do n[k] = q[3 + i] and q[3 + i] / 1e4 or nil end n.own = q[10] and true or nil; notes[#notes + 1] = n
  end
  return {set = set, notes = notes}
end
return E
