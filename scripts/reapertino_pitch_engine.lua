-- The engine of Flex Pitch: which note goes where, and the curve that takes the sound there. No window here (reapertino_panel_pitch.lua), and nothing about how a
-- region is written (reapertino_pitch_region.lua); what was sung comes from reapertino_pitch_ear.lua. docs/development/pitch.md has the rules and the words.
--
-- A note is taken apart into three layers: its centre (one number), the drift (how the centre wanders: scoops, sagging ends) and what swings around it: a vibrato, or a mere waver.
-- Each of them is changed alone and the others stay as they were sung. So nothing is ever replaced by a drawn line, and a note nobody changed gets a correction of
-- exactly 0. Times are seconds in the source, pitches are MIDI numbers with a fraction (69 = A4 = 440 Hz), corrections are semitones.
local E = {}
local floor, ceil, max, min, abs, huge = math.floor, math.ceil, math.max, math.min, math.abs, math.huge
local LEGATO = .045                              -- notes with a smaller gap between them are sung in one breath: the correction glides from one to the other
local GLIDE = .130                              -- so far into each note such a glide may reach
local SOFT = .05                                 -- seconds a correction takes at least to change between two notes that touch
local FAR = .3                                   -- what lies so much further from the centre than the middle of the note does is a scoop or a fall
local SETTLE = .02                               -- so long after a glide a change of drift or vibrato takes to begin, and so long before one to end
local SWING = .20                                -- the window that tells drift from vibrato, about one swing of a slow vibrato
local ALIKE = {len = 1.7, far = 2.2, least = 4}  -- a vibrato: so many half swings in a row, each at most so many times as long and as far as the one before it
local BACK = .3                                  -- so long before the glide into a note that stays as it was sung the effect may begin to find its way back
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
-- formants, steady = percent, instead of what the settings say for all, own = its edges were made by hand}. What nobody changed is nil
local EDITS = {"to", "t0", "t1", "vib", "gain", "form", "steady"}
function E.touched(n) for _, k in ipairs(EDITS) do if n[k] then return true end end return false end
function E.steady(set, n) return n.steady or set.steady end
function E.goal(set, n) if n.to then return n.to end if set.correct <= 0 then return n.p end return n.p + (E.nearest(set, n.p - (set.tune or 0) / 100) - n.p) * set.correct / 100 end          -- where its centre is going
function E.meant(set, n) return E.nearest(set, n.p - (set.tune or 0) / 100) end          -- the note that was sung
-- where the hand put a note, which note is that? With a tuning a place between the sung pitch and the note that was meant still means that one: a note left as sung does not become another
local function still(set, n) if (set.tune or 0) ~= 0 then local m = E.meant(set, n); if abs(n.to - m) <= abs(n.p - m) + .15 then return m end end end
local function aim(set, n) return still(set, n) or E.nearest(set, n.to) end
function E.named(set, n) if set.on and n.to then return still(set, n) or floor(n.to + .5) end if set.on and set.correct > 0 then return E.meant(set, n) end return floor(n.p - (set.tune or 0) / 100 + .5) end          -- the name it has everywhere
function E.target(set, n) return n.to and aim(set, n) or E.meant(set, n) end          -- the perfect note for it
function E.beside(set, n, now) if now and set.on and n.to then return n.to - aim(set, n) end return (now and set.on and E.goal(set, n) or n.p) - E.meant(set, n) end          -- how far it is from that, in semitones; now: after the correction
local function clean(n) for _, k in ipairs(EDITS) do local v = n[k]; if v and (k == "vib" and abs(v - 1) < 1e-6 or k ~= "vib" and k ~= "to" and k ~= "steady" and abs(v) < 1e-6) then n[k] = nil end end return n end
local function held(k, v) local q = E.RANGE[k]; return max(q[1], min(q[2], v)) end
function E.copy(notes) local o = {}; for i, n in ipairs(notes) do local c = {}; for k, v in pairs(n) do if k ~= "body" then c[k] = v end end o[i] = c end return o end

local function frames(tr, a, b)                  -- the frames of a time, at least one
  local i, j = ceil((a - tr.t0) / tr.dt - 1e-6) + 1, floor((b - tr.t0) / tr.dt + 1e-6) + 1; i = max(1, min(tr.n, i)); return i, max(i, min(tr.n, j))
end
local function smooth(x, n, w, p, q)             -- the mean of w frames to each side, twice. Beyond the ends a vibrato goes on swinging (p, q: frames of one swing there, or nil), else the line
  if w < 1 or n < 3 then return x end w = min(w, (n - 1) // 2)          -- goes on as it came: a scoop stays a scoop
  for _ = 1, 2 do
    local s, o = {[0] = 0}, {}; local a, b = 2 * x[1], 2 * x[n]; local c, d = p and x[1] - x[1 + p], q and x[n] - x[n - q]
    local function at(i) if i < 1 then return p and x[i + p] + c or a - x[2 - i] elseif i > n then return q and x[i - q] + d or b - x[2 * n - i] end return x[i] end
    local sum = 0; for i = 1 - w, 1 + w do sum = sum + at(i) end o[1] = sum / (2 * w + 1)
    for i = 2, n do sum = sum + at(i + w) - at(i - w - 1); o[i] = sum / (2 * w + 1) end x = o
  end
  return x
end
-- does a vibrato go on up to this end of the note (from: its last frame, step: into the note)? How many frames one swing takes, nil: no
local function swings(x, slow, n, from, step, w)
  local last, first, count, top = nil, nil, 0, 0
  for k = w, min(n - 1, 5 * w) do local i = from + k * step; local v = x[i] - slow[i]; top = max(top, abs(v))
    if v * (x[i - step] - slow[i - step]) < 0 and (not last or k - last > w * .35) then if last and k - last > w * 1.5 then break end last = k; first = first or k; count = count + 1 end end
  if count < 3 or top < .1 then return end local p = floor(2 * (last - first) / (count - 1) + .5)
  if p > w and p < n and abs(x[from] - x[from + p * step]) < .7 * top then return p end
end
-- Which of the frames u to v swing as a vibrato: several half swings in a row that are alike, 3 to 11 in a second. What swings only once or twice is no vibrato: a voice that goes too far
-- and comes back, or that wavers. The borders lie where the swing passes 0, so there is no step between the two
local function vibrato(x, u, v, dt)
  local on, half = {}, {}; local from, side, zero, top = u, 0, u, 0
  for k = u, v do local y = x[k]
    if k > u and y * x[k - 1] <= 0 then zero = k end
    if abs(y) > .03 and (y > 0 and 1 or -1) ~= side then if side ~= 0 then half[#half + 1] = {from, zero - 1, top}; from = zero end side, top = y > 0 and 1 or -1, 0 end
    top = max(top, abs(y))
  end
  half[#half + 1] = {from, v, top}; local n = #half; local lo, hi = .045 / dt, .165 / dt
  local function long(h) return h[2] - h[1] + 1 end
  local function whole(i) local h = half[i]; return h and h[3] > .05 and long(h) >= lo and long(h) <= hi end
  local function alike(a, b, cut) local f, l = b[3] / a[3], long(b) / long(a); return l < ALIKE.len and f < ALIKE.far and (cut or l > 1 / ALIKE.len and f > 1 / ALIKE.far) end
  local i = 1; while i <= n do
    if not whole(i) then i = i + 1 else
      local z = i; while whole(z + 1) and alike(half[z], half[z + 1]) do z = z + 1 end
      -- the note may begin and end in the middle of a swing
      if z - i + 1 >= ALIKE.least then local a, b = i, z; if a == 2 and alike(half[2], half[1], true) then a = 1 end if b == n - 1 and alike(half[b], half[n], true) then b = n end
        for k = half[a][1], half[b][2] do on[k] = true end end
      i = z + 1
    end
  end
  return on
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
  q = {tr = tr, a = n.a, b = n.b, i = i, j = j, m = m, heard = x}; n.body = q; return q
end
E.body = body
local function ease(x) x = max(0, min(1, x)); return x * x * (3 - 2 * x) end

-- drift and vibrato of its frames u to v: what lies before and behind them belongs to a glide, which is neither. A scoop and a fall are drift alone
local function layers(tr, n, q, u, v)
  if q.slow and q.u == u and q.v == v then return end
  local x, m = q.heard, v - u + 1; local top, a, z = 0, u, v; for k = u + m // 4, v - m // 4 do top = max(top, abs(x[k] - n.p)) end top = top + FAR
  while a < u + m // 4 and abs(x[a] - n.p) > top do a = a + 1 end while z > v - m // 4 and abs(x[z] - n.p) > top do z = z - 1 end
  local y = {}; m = z - a + 1; for k = 1, m do y[k] = x[a + k - 1] end
  local w = floor(SWING / 2 / tr.dt + .5); local slow = smooth(y, m, w)
  if m > 3 * w then local s, e = swings(y, slow, m, 1, 1, w), swings(y, slow, m, m, -1, w); if s or e then slow = smooth(y, m, w, s, e) end end
  local near = y; if a > u or z < v then near = {}; for k = u, v do near[k - u + 1] = x[k] end near = smooth(near, v - u + 1, 3) end          -- the little trembling of a voice is not drift, there as well
  q.slow, q.swing, q.u, q.v = {}, {}, u, v; local soft = SETTLE / tr.dt
  for k = u, v do
    local s, w = slow[k - a + 1], 1; if a > u then w = ease((k - a) / soft) end if z < v then w = min(w, ease((z - k) / soft)) end
    if w < 1 then local f = near[k - u + 1]; s = s and f + (s - f) * w or f end q.slow[k], q.swing[k] = s, (x[k] - s) * w
  end
  q.vibrato = vibrato(q.swing, u, v, tr.dt)
end
-- where the voice goes from note n (its body: A) to the next one: first and last frame, with fractions. The way counts from a tenth of it on up to nine tenths
local function glide(tr, n, A, o, B)
  local reach = max(1, floor(GLIDE / tr.dt + .5)); local function room(q) return min(reach, max(1, floor(q.m * .4))) end
  local far, i0, i1 = o.p - n.p, A.j - room(A) + 1, B.i + room(B) - 1; local from, to
  if abs(far) > .4 then                          -- around the place where the voice is half way
    local p, half, best = tr.p, nil, nil; local edge = (A.j + B.i) / 2; local function way(i) local h = p[i]; return h and (h - n.p) / far end
    local a = way(i0); for i = i0, i1 - 1 do local b = way(i + 1); if a and b and a < .5 and b >= .5 then local d = abs(i - edge); if not best or d < best then half, best = i, d end end a = b end
    if half then from, to = half, half + 1; while from > i0 and (way(from) or 0) > .1 do from = from - 1 end while to < i1 and (way(to) or 1) < .9 do to = to + 1 end end
  end
  if not from then from, to = A.j, B.i end
  local least = SOFT / tr.dt; if to - from < least then local c = (from + to) / 2; from, to = c - least / 2, c + least / 2 end          -- a voice never jumps
  if from < i0 then to, from = min(i1, max(to, i0 + least)), i0 end if to > i1 then from, to = max(i0, min(from, i1 - least)), i1 end return from, to
end

-- the correction of all notes, frame by frame: {t0, dt, n, shift, gain, form = {[frame] = value}, first, last}. Frames without a value belong to no note. to be drawn and to be written
function E.curve(tr, notes, set)
  local out = {t0 = tr.t0, dt = tr.dt, n = tr.n, shift = {}, gain = {}, form = {}, owner = {}, back = {}}; if not set.on then return out end
  local S, G, O, W = out.shift, out.gain, out.form, out.owner; local soft = SETTLE / tr.dt; local from, to = {}, {}
  local function calm(i, j) for k = i, j do local v = S[k]; if v and v ~= 0 and abs(v) < TINY then S[k] = 0 end end end          -- nothing is exactly nothing: there the effect lets the sound pass
  for x, n in ipairs(notes) do local o = notes[x + 1]; if o and o.a - n.b < LEGATO then from[x], to[x] = glide(tr, n, body(tr, n), o, body(tr, o)) end end
  for x, n in ipairs(notes) do
    local q = body(tr, n); local m, i0 = q.m, q.i - 1; local by, vib, gain, form = E.goal(set, n) - n.p, n.vib or 1, n.gain or 0, n.form or 0; local keep = 1 - E.steady(set, n) / 100; if abs(by) < TINY then by = 0 end
    for i = q.i, q.j do S[i], G[i], O[i], W[i] = by, gain, form, x end
    if keep < 1 or vib ~= 1 then                 -- in a glide both stay as they were sung
      local u, v = to[x - 1] and max(1, ceil(to[x - 1]) - i0) or 1, from[x] and min(m, floor(from[x]) - i0) or m
      if v - u > 2 then layers(tr, n, q, u, v); for k = u, v do
        local w = 1; if to[x - 1] then w = ease((k - u) / soft) end if from[x] then w = min(w, ease((v - k) / soft)) end
        S[i0 + k] = by + ((q.slow[k] - n.p) * (keep - 1) + q.swing[k] * ((q.vibrato[k] and 1 or keep) * vib - 1)) * w
      end end
    end
    if n.t0 or n.t1 then for k = 1, m do local u = m > 1 and (k - 1) / (m - 1) or .5; S[i0 + k] = S[i0 + k] + (n.t0 or 0) * (1 - ease(u * 2)) + (n.t1 or 0) * ease(u * 2 - 1) end end
    if keep < 1 or vib ~= 1 or n.t0 or n.t1 then calm(q.i, q.j) end
  end
  -- From one note into the next: the correction changes once and softly, just while the voice glides. So a glide of 5 semitones that shall be one of 4 stays a glide of the same
  -- shape, and what the voice does shortly before and after it stays as it was sung
  for x, a in pairs(from) do
    local z, n = to[x], notes[x]; local j, i = n.body.j, notes[x + 1].body.i; local ca, cb = S[j], S[i]; if j == i then ca = S[j - 1] or cb end
    for k = j + 1, i - 1 do S[k], W[k], G[k], O[k] = ca, x, n.gain or 0, n.form or 0 end
    if abs(ca - cb) > TINY or n.t1 or notes[x + 1].t0 then for k = ceil(a), floor(z) do
      local l, r = k < i and S[k] or ca, k >= i and S[k] or cb; S[k] = l + (r - l) * ease((k - a) / max(1, z - a)) end
    end
    for k = i, floor(a) do S[k] = ca end for k = ceil(z), j do S[k] = cb end          -- a glide that lies all on one side of the border
    calm(min(floor(a), j), max(ceil(z), i))
  end
  -- Where a changed note goes over into one that stays as it was: {first frame, the frame where the way to 0 begins, the one where it ends}. Before that way the shift stands still
  for x, a in pairs(from) do local n, o = notes[x], notes[x + 1]; local z, first = ceil(to[x]), max(n.body.i, ceil(to[x - 1] or 1))
    if E.steady(set, o) <= 0 and not (o.vib or o.t0 or o.t1 or o.form) and abs(E.goal(set, o) - o.p) < TINY then
      if abs(S[max(n.body.i, floor(a))] or 0) < TINY then z = floor(a); while z > first and (S[z - 1] or 0) == 0 do z = z - 1 end a = z - soft end          -- only its vibrato or its end were changed
      local k = max(n.body.i, ceil(a)); local v, low = S[k], max(first, ceil(a - BACK / tr.dt)); while k > low and S[k - 1] and abs(S[k - 1] - v) < .5 do k = k - 1 end
      if z > k + 1 and z > first and (S[z - 1] or 0) ~= 0 then out.back[#out.back + 1] = {k, max(k, a), z} end
    end
  end
  return out
end
function E.busy(set, n) return set.on and (abs(E.goal(set, n) - n.p) > TINY or n.t0 or n.t1 or n.vib or n.gain or n.form or E.steady(set, n) > 0) and true or false end          -- is the sound of this note changed?
function E.idle(notes, set) for _, n in ipairs(notes) do if E.busy(set, n) then return false end end return true end

-- a row of values as few points as possible, at most tol beside it: {{x, v}, ...}, x = i. What stands still is met exactly. Each line goes as far as one can that starts where the last
-- one ended and passes all values in between: the slopes that do so get fewer with each value, until none is left
function E.points(v, from, to, tol)
  local o, i, a = {{from, v[from]}}, from, v[from]
  while i < to do
    local z = i; while z < to and v[z + 1] == a do z = z + 1 end
    if z - i < 3 and z < to then
      local lo, hi = -huge, huge; local last, at = i + 1, v[i + 1]
      for j = i + 1, to do
        local x, k = v[j], j - i; lo, hi = max(lo, (x - tol - a) / k), min(hi, (x + tol - a) / k); if lo > hi then break end
        local s = (x - a) / k; local still = j == to or v[j + 1] == x and v[j + 2] == x and v[j + 3] == x
        if s < lo then s = lo elseif s > hi then s = hi end if still and a + s * k ~= x then if abs(a + s * k - x) > 1e-9 then break end end
        last, at = j, still and x or a + s * k; if still then break end
      end
      z, a = last, at
    end
    i = z; o[#o + 1] = {i, a}
  end
  return o
end

-- what the hand does. Each works on a list of notes that belongs to the caller and says whether something changed ---------------------------------
function E.put(n, p) p = max(0, min(127, p)); if n.to and abs(n.to - p) < 1e-9 then return false end n.to = p; return true end
function E.perfect(set, n) return E.put(n, E.target(set, n)) end
function E.as_sung(n) local was = n.steady; n.steady = 0; return E.put(n, n.p) or was ~= 0 end          -- stays there, whatever the sliders do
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
  local long = n.b - n.a >= o.b - o.a and n or o; local by = long.to and long.to - long.p; local m = {a = n.a, b = o.b, own = true, vib = long.vib, gain = long.gain, form = long.form, steady = long.steady}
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
-- how often a melody sings each step of its key (D. Temperley, A Probabilistic Model of Melody Perception, figure 1: counted in thousands of folk songs)
local STEP = {major = {.184, .001, .155, .003, .191, .109, .005, .214, .001, .078, .004, .055}, minor = {.192, .005, .149, .179, .002, .144, .002, .201, .038, .012, .053, .022}}
-- the tuning of the singer against 440 Hz in cents (nil: it cannot be told), and the key the notes fit best: {root, scale, sure = 0..1}
function E.listen(notes)
  local x, y, w, u, c = 0, 0, 0, 0, {}; for k = 0, 11 do c[k] = 0 end
  for _, n in ipairs(notes) do local d = min(1, n.b - n.a); local f = 2 * math.pi * n.p; x, y, w, u = x + d * math.cos(f), y + d * math.sin(f), w + d, u + d * d end
  -- notes of a sure singer tell it at once. The more there are the less alike they need to be: notes that lie anywhere pass the second test three times in a hundred
  local clear, count = w > 0 and math.sqrt(x * x + y * y) / w or 0, u > 0 and w * w / u or 0
  local tune = #notes >= 8 and (clear > .5 or clear * clear * count > 3.5) and math.atan(y, x) / (2 * math.pi) * 100 or nil
  local half = {{}, {}}; local seen = 0; for k = 0, 11 do half[1][k], half[2][k] = 0, 0 end
  for _, n in ipairs(notes) do local k, d = floor(n.p - (tune or 0) / 100 + .5) % 12, min(1, n.b - n.a); seen = seen + d; c[k] = c[k] + d; local h = half[seen <= w / 2 and 1 or 2]; h[k] = h[k] + d end
  if #notes < 12 then return tune, nil end
  local all, top, best, one, two = {}, -huge, nil, -huge, -huge; local by = .4 * count / max(w, 1e-9)
  for scale, q in pairs(STEP) do for root = 0, 11 do
    local f, g = 0, 0; for k = 0, 11 do local v = by * math.log(q[k + 1] + .01); f, g = f + half[1][(root + k) % 12] * v, g + half[2][(root + k) % 12] * v end
    local e = {root = root, scale = scale, fit = f + g}; all[#all + 1] = e; if f + g > top then top, best = f + g, e end one, two = max(one, f), max(two, g) end end
  -- how likely it is, against all others. A minor key has the notes of the major one three above it: those two are not against each other
  local function family(e) return (e.root + (e.scale == "minor" and 3 or 0)) % 12 end
  local same, sum = 0, 0; for _, e in ipairs(all) do local v = math.exp(e.fit - top); sum = sum + v; if family(e) == family(best) then same = same + v end end
  -- a key that leaves out what was sung for long is no key, and where each half has another one there is not one for all
  local out = 0; for k = 0, 11 do if not E.in_scale(best, k) then out = out + c[k] end end best.out = out / max(w, 1e-9)
  best.sure = same / sum * (1 - min(1, 5 * best.out)) * min(1, math.exp(1.5 - (one + two - top))); return tune, best
end
function E.off(set, notes, now)                  -- how far the notes are from their notes on average, in cents; now: after the correction
  local s, w = 0, 0; for _, n in ipairs(notes) do local d = min(1, n.b - n.a); s, w = s + d * abs(E.beside(set, n, now)), w + d end
  return w > 0 and 100 * s / w or 0
end

-- the text in the take ---------------------------------------------------------------------------------------------------------------------------------------
-- 1|on=yes;correct=50;...|a:b:p:to:t0:t1:vib:gain:form:own:steady,...   times in 10 millionths of a second since the end of the one before, pitches in 10 thousandths
local ORDER = {"on", "correct", "steady", "tune", "root", "scale"}
local function int(v) return ("%d"):format(floor(v + .5)) end
function E.text(set, notes)
  local s, o, last = {}, {}, 0; for i, k in ipairs(ORDER) do local v = set[k]; s[i] = k .. "=" .. (v == true and "yes" or v == false and "no" or type(v) == "number" and ("%.10g"):format(v) or v) end
  for i, n in ipairs(notes) do
    local a, b = floor(n.a * 1e7 + .5), floor(n.b * 1e7 + .5); local q = {int(a - last), int(b - a), int(n.p * 1e4)}; last = b
    for k = 1, 6 do local v = n[EDITS[k]]; q[#q + 1] = v and int(v * 1e4) or "" end q[#q + 1] = n.own and "1" or ""; q[#q + 1] = n.steady and int(n.steady * 1e4) or ""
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
    for i = 1, 6 do n[EDITS[i]] = q[3 + i] and q[3 + i] / 1e4 or nil end n.own = q[10] and true or nil; n.steady = q[11] and held("steady", q[11] / 1e4) or nil; notes[#notes + 1] = n
  end
  return {set = set, notes = notes}
end
return E
