-- The ear of Flex Pitch: hears a single voice (sung, spoken or played) and tells its pitch, how loud it is, and which notes it has. It knows only sources (files), no regions, no window.
--
-- How it listens: every 5 ms it asks how like itself the sound is after a short time, the lag. A tone is like itself after each of its periods, a hiss never. That is the autocorrelation of a
-- windowed frame, divided by the one of the window (Boersma 1993), made with REAPER's fast Fourier transform at a rate of about 12 kHz. Three lengths of frames are used: a short one (32 ms)
-- that follows vibrato and fast runs, for all that is above 92 Hz, and longer ones (50 and 80 ms) for the low notes, whose waves are too long for it.
-- Each frame gives several candidates, and "nothing is sung here" is one of them. The best path through all of them (Viterbi) decides: a jump costs, and so does each change between sung and not sung.
-- So a frame that is wrong by an octave for itself is put right by those around it.
--
-- Then the notes: vibrato is taken out of the pitch first (the middle between its turning points), and what is left is divided into steps, where each new step has to be worth its price.
--
-- All that a frame depends on lies within a few seconds around it. So the ear can listen to a part of a long file, in small steps, and comes to the same result as for the whole.
local r = reaper
local E = {}
local floor, ceil, max, min, abs, log, exp, huge, pi = math.floor, math.ceil, math.max, math.min, math.abs, math.log, math.exp, math.huge, math.pi
local DB = 10 / log(10)
local OCT = 12 / log(2)

local DT = .005                        -- seconds from one frame to the next
local BLOCK = 1024                     -- frames that are heard and remembered together, about 5 s
local WARM = 60                        -- frames around a block that are heard too, so that the path through it does not depend on where it is cut
local SEEN = 6                         -- the partials are looked at in each sixth frame only
local CHUNK = 32768                    -- samples that are brought to the lower rate at once, a quarter at each end is thrown away. REAPER's transform takes no more
local ODD = 64                         -- a file of floating point numbers can hold broken samples: no number at all, infinite, or absurdly large. What is beyond this counts as silence

-- the three frames: seconds, the lowest and the highest pitch in Hz, how many times finer than the samples the lags are, and above what frequency less and less counts (there a voice is mostly breath)
local LOWEST, HIGHEST = 38, 1650
local SHORT = {sec = .032, lo = 92, hi = HIGHEST, fine = 4, dark = 2500}
local MIDDLE = {sec = .050, lo = 58, hi = 104, fine = 2, dark = 2000}
local LONG = {sec = .080, lo = LOWEST, hi = 72, fine = 1, dark = 1500}

-- what the path costs, in the measure of the likeness (0 to 1 per frame)
local NONE = .5                        -- "nothing is sung" is as good as a likeness of this
local OCTAVE = .02                     -- so much better is a pitch an octave higher: after two periods a tone is as like itself as after one
local JUMP = .045                      -- for each semitone from one frame to the next (above 0.3)
local TURN = .2                        -- for each change between sung and not sung
local HISS = .03                       -- for each dB by which the lows are more than 4 dB quieter than all together: an s over a tone that still rings
local ENOUGH = .97                     -- a frame that is so sure needs no longer one

-- memory ----------------------------------------------------------------------------------------------------------------
-- What was heard, by file and section, so that a second look at a region costs nothing. Six bytes for each frame. Of the last ones also the finished track and its notes.
-- The least used go when it gets too much
local heard, used, KEEP, MOST, READY = {}, 0, 60, 4000000, 400000
E.heard = heard
local function touch(m) used = used + 1; m.used = used end
local function clean()
  while true do
    local n, all, ready, old, last = 0, 0, 0, nil, nil
    for k, m in pairs(heard) do
      n = n + 1; all = all + m.count; if not old or m.used < heard[old].used then old = k end
      if m.last then ready = ready + m.last.track.n; if not last or m.used < last.used then last = m end end
    end
    if last and ready > READY and last.used ~= used then last.last = nil
    elseif n > 1 and (n > KEEP or all > MOST) then heard[old] = nil
    else return end
  end
end
function E.forget() for k in pairs(heard) do heard[k] = nil end end

local function there(source) return source and r.ValidatePtr2(0, source, "PCM_source*") end
-- REAPER's peaks. A file that has none yet, or only those of what it was before, gets them here, a little with each call: that also makes REAPER read a changed file anew
local peaked, many = {}, 0             -- which sources were asked, false while their peaks are being made
local function name_here(source, len, ch) return ("%s %s %.9f %d"):format(tostring(source), r.GetMediaSourceFileName(source, ""), len, ch) end
local function peaks_there(source, name, seconds)
  local done = peaked[name]
  if done == nil then if many > 500 then peaked, many = {}, 0 end done = r.PCM_Source_BuildPeaks(source, 0) == 0; many = many + 1 end
  if not done then
    local stop = r.time_precise() + seconds
    repeat done = r.PCM_Source_BuildPeaks(source, 1) == 0 until done or r.time_precise() > stop
    if done then r.PCM_Source_BuildPeaks(source, 2) end
  end
  peaked[name] = done; return done
end
-- a name for the sound of a source: its file, how long it is, which part of it, and a sum over a second of its samples (a file may be rendered again with the same length)
local function name_of(source, len, sr, ch)
  local o, s = {}, source
  while s do
    local ok, from, len, back = r.PCM_Source_GetSectionInfo(s)
    if ok then o[#o + 1] = ("section %.9f %.9f %s"):format(from, len, back) end
    local up = r.GetMediaSourceParent(s); if not up then break end s = up
  end
  local file = r.GetMediaSourceFileName(s, ""); o[#o + 1] = file ~= "" and file or tostring(source); o[#o + 1] = ("%.9f %d %d"):format(len, sr, ch)
  local sum, buf = 0, r.new_array(512 * ch * 2)
  for i = 0, 7 do
    local got = r.PCM_Source_GetPeaks(source, 4000, len * i / 8, ch, 512, 0, buf) & 0xFFFFF
    if got > 0 then for _, v in ipairs(buf.table(1, got * ch)) do sum = (sum * 31 + (v > -ODD and v < ODD and floor(v * 1e6) or 7)) & 0xFFFFFFFFFFFF end end
  end
  o[#o + 1] = tostring(sum)
  return table.concat(o, "\n")
end

-- reading ---------------------------------------------------------------------------------------------------------------
-- REAPER fills no reaper.array for a call out of a coroutine, and the listening is one. So it gives such a call to Job:step, which makes it and goes on
local function peaks(q, rate, at, ch, n)
  return (coroutine.yield(function() return r.PCM_Source_GetPeaks(q.source, rate, at, ch, n, 0, q.raw) end) or 0) & 0xFFFFF
end
-- n samples from sample `at` on (it may lie before the file or beyond its end) to the beginning of q.A: one channel, or pairs. More channels are added up to two
local function read(q, at, n)
  local ch, raw, w, a = q.ch, q.raw, q.w, q.A; a.clear()
  local skip = max(0, -at); at = at + skip; n = min(n - skip, q.samples - at); if n <= 0 then return 0 end
  local got = min(n, peaks(q, q.sr, at / q.sr, ch, n)); if got == 0 then return 0 end
  if ch > 2 then
    for b = 0, got - 1, 4096 do
      local k = min(4096, got - b); local t, o = raw.table(b * ch + 1, k * ch), {}
      for i = 0, k - 1 do
        local x, y, p = 0, 0, i * ch
        for c = 1, ch, 2 do x = x + t[p + c]; if c < ch then y = y + t[p + c + 1] end end
        o[2 * i + 1], o[2 * i + 2] = x, y
      end
      a.copy(o, 1, 2 * k, (skip + b) * 2 + 1)
    end
  else a.copy(raw, 1, got * w, skip * w + 1) end
  return got
end
-- the loudest sample (as dB) of a second of the source, without its middle: a recording may lie beside zero
local function loudest(q, sec)
  local v = q.loud[sec]; if v then return v end
  v = 0
  if sec >= 0 and sec < q.len then
    local ch = min(q.ch, 64); local n = 500
    local got = peaks(q, 500, sec, ch, n)
    if got > 0 then
      local t = q.raw.table(1, n * ch * 2)
      for c = 1, ch do
        local hi, lo = -huge, huge
        for i = 0, got - 1 do local a, b = t[i * ch + c], t[(n + i) * ch + c]; if a > hi and a < ODD then hi = a end if b < lo and b > -ODD then lo = b end end
        v = max(v, (hi - lo) / 2)
      end
    end
  end
  v = 2 * DB * log(max(v, 3e-5)); q.loud[sec] = v; return v
end
-- the loudest of the seconds around a time, without steps
local function around(q, t)
  t = t - .5; local k = floor(t); local p = q.pair
  if p.k ~= k then
    local a, b = -huge, -huge
    for i = k - 3, k + 4 do local v = loudest(q, i); if i < k + 4 and v > a then a = v end if i > k - 3 and v > b then b = v end end
    p.k, p.a, p.b = k, a, b
  end
  return p.a + (p.b - p.a) * (t - k)
end

-- a lower rate -----------------------------------------------------------------------------------------------------------
local function hump(x) return x <= 0 and 0 or x >= 1 and 1 or .5 - .5 * math.cos(pi * x) end
-- what is needed of the spectrum of a chunk: all from 15 Hz to nearly half the lower rate, softly cut. Pairs of numbers, for the first part of the spectrum
local function shape(q)
  local n = CHUNK // q.D; local bin = q.sr / CHUNK; local t = {}; local w = q.w
  for k = 0, n // 2 - 1 do
    local f = k * bin; local v = hump((f - 15) / 25) * hump((q.fs * .5 - f) / (q.fs * .07)) / CHUNK / (w == 1 and 2 or 1)
    t[2 * k + 1], t[2 * k + 2] = v, v
  end
  if w == 2 then for k = 1, n // 2 - 1 do local a, b = 2 * k + 1, 2 * (n - k) + 1; t[b], t[b + 1] = t[a], t[a] end t[n + 1], t[n + 2] = 0, 0 end
  return r.new_array(t)
end
-- and of the spectrum of the squares, for the loudness: only what is slower than about 40 Hz, else the waves of a bass would be in it
local function soft(q)
  local n = CHUNK // q.E; local bin = q.sr / CHUNK; local t = {}
  for k = 0, n // 2 - 1 do
    local f = k * bin; local v = exp(-2 * (pi * .0055 * f) ^ 2) / CHUNK / (q.w == 1 and 2 or 1); t[2 * k + 1], t[2 * k + 2] = v, v
  end
  if q.w == 2 then for k = 1, n // 2 - 1 do local a, b = 2 * k + 1, 2 * (n - k) + 1; t[b], t[b + 1] = t[a], t[a] end t[n + 1], t[n + 2] = 0, 0 end
  return r.new_array(t)
end
-- q.low: the sound from second `from` on at the lower rate, q.env: its loudness, both long enough for `sec` seconds. Both are made at
-- once: a transform of many samples, of which only the lower part is turned back. Gives the time of their first sample
local function lower(q, from, sec, rest)
  local w, D, a, b = q.w, q.D, q.A, q.B
  local place = floor(from * q.sr / 1024) * 1024; local use = CHUNK // 2; local side = CHUNK // 4
  local n, ne = CHUNK // D, CHUNK // q.E; local env, count = {}, 0
  local function squares()               -- their spectrum, of two channels with the negative frequencies behind the positive ones
    b.copy(a, 1, CHUNK * w, 1); b.multiply(b)
    if w == 1 then b.fft_real(CHUNK, true); return b[1] < 40 * CHUNK end
    b.fft(CHUNK, true); local good = b[1] + b[2] < 40 * CHUNK; b.copy(b, (CHUNK - ne // 2) * 2 + 1, ne, ne + 1); return good
  end
  for c = 0, ceil(((from + sec) * q.sr - place) / use) - 1 do
    local got = read(q, place + c * use - side, CHUNK); rest()
    if got == 0 then
      q.low.clear(0, c * use // D + 1, use // D); for i = 1, use // q.E do env[count + i] = 0 end count = count + use // q.E
    else
      if not squares() then              -- a sum that cannot be right: broken samples
        for p = 1, CHUNK * w, 4096 do local t = a.table(p, 4096); for i = 1, 4096 do local v = t[i]; if not (v > -ODD and v < ODD) then a[p + i - 1] = 0 end end rest() end
        squares()
      end
      b.multiply(q.soft); if w == 1 then b[2] = 0; b.ifft_real(ne, true) else b.ifft(ne, true) end
      local t = b.table(ne * w // 4 + 1, ne * w // 2)
      rest(); if w == 1 then a.fft_real(CHUNK, true) else a.fft(CHUNK, true) end
      local x, y = a[1] / got, a[2] / got; local zero = w == 1 and x * x / 4 or (x * x + y * y) / 2          -- a recording may lie beside zero, that is no loudness
      for i = 1, #t, w do count = count + 1; env[count] = max(0, (w == 1 and t[i] or (t[i] + t[i + 1]) / 2) - zero) end
      rest()
      if w == 1 then a.multiply(q.shape); a[1], a[2] = 0, 0; a.ifft_real(n, true); q.low.copy(a, n // 4 + 1, n // 2, c * use // D + 1)
      else
        a.copy(a, (CHUNK - n // 2) * 2 + 1, n, n + 1); a.multiply(q.shape); a.ifft(n, true)
        local t, o = a.table(n // 2 + 1, n), {}; local both, one = 0, 0
        for i = 1, n, 2 do local x, y = t[i], t[i + 1]; one = one + x * x + y * y; x = x + y; both = both + x * x; o[(i + 1) // 2] = x * .5 end
        if both < .1 * one then for i = 1, n, 2 do o[(i + 1) // 2] = t[i] end end                   -- one side cancels the other one out
        q.low.copy(o, 1, n // 2, c * use // D + 1)
      end
    end
    rest()
  end
  q.env = env
  return place / q.sr
end

-- the frames --------------------------------------------------------------------------------------------------------------
-- How like itself the sound is after a time (the lag): 1 at each multiple of its period. Of a windowed frame, divided by what the window alone would give (Boersma 1993)
local function frame(q, d)
  -- W: samples of a frame, N: with the silence behind it that a transform needs, M: after it was made finer
  local fs = q.fs; local v = {}
  local W = floor(d.sec * fs / 2) * 2; local last = ceil(fs / d.lo) + 2; local N = 256; while N < W + last * .9 do N = N * 2 end
  v.W, v.N, v.M = W, N, N * d.fine; v.f = r.new_array(v.M)
  local t = {}; for i = 1, W do t[i] = .5 - .5 * math.cos(2 * pi * (i - .5) / W) end
  v.win = r.new_array(t)
  v.plus = r.new_array(N); for i = 1, N, 2 do v.plus[i], v.plus[i + 1] = 1, -1 end         -- (x + iy)(1 - i) = x + y + i(y - x)
  t = {}; for k = 0, N // 2 - 1 do local f = k * fs / N; t[2 * k + 1], t[2 * k + 2] = 1 / (1 + (f / d.dark) ^ 4), 0 end
  v.keep = r.new_array(t); v.keep[1] = 1
  v.from = max(2, floor(fs * d.fine / d.hi) - 2); v.count = last * d.fine - v.from; v.rate = fs * d.fine; v.far = .009 * v.rate
  function v.self(f)                   -- f: the frame, N numbers. Becomes its likeness with itself
    f.fft_real(N, true); f.multiply(f); f.convolve(v.plus, 1, N, 1); f.multiply(v.keep, 1, N, 1); f[2] = 0
    if d.fine > 1 then f.clear(0, N + 1, v.M - N) end
    f.ifft_real(v.M, true)
  end
  local f = v.f; f.clear(); f.copy(v.win, 1, W, 1); v.self(f)
  local top = f[1]; t = f.table(v.from + 1, v.count); for i = 1, #t do t[i] = top / t[i] end v.norm = r.new_array(t); v.top = top
  if d == SHORT then v.keep[1], v.keep[3], v.keep[5] = 0, 0, fs / N * 2 > 45 and 1 or 0 end         -- what rumbles below 50 Hz is not for the short one
  return v
end
-- the candidates of one frame, around sample c of q.low: adds {lag in seconds, how alike} to the list, gives the power of the frame, and how much of it is bright: that of the differences from one
-- sample to the next, which an m, n, l or v takes away far more than loudness
local function look(q, v, c, list)
  local f, W = v.f, v.W; f.clear(0, W + 1, v.N - W)
  f.copy(q.low, c - W // 2 + 1, W, 1); f.multiply(v.win, 1, W, 1); v.self(f)
  local top = f[1]; if not (top > 1e-12) then return 0, 0 end
  local bright = top - f[2]
  f.copy(f, v.from + 1, v.count, 1); f.multiply(v.norm, 1, v.count, 1)
  local t = f.table(1, v.count); local need = .3 * top
  local x, y = t[1], t[2]
  for i = 3, #t do
    local z = t[i]
    if y > need and y > x and y >= z then
      local d = x - 2 * y + z; local s = (x - z) / (2 * d); local lag, like = v.from + i - 2 + s, (y - (x - z) * s / 4) / top
      -- a hiss is like itself after a wave or two, but no longer after eight milliseconds. So a high tone has to be like itself there too
      if lag < v.far / 3 then
        local far = v.far // lag * lag - v.from + 1; local k = floor(far); local w = max(t[k] or 0, t[k + 1] or 0, t[k + 2] or 0, t[k - 1] or 0) / top; like = min(like, w + .3)
      end
      list[#list + 1] = {lag / v.rate, like}
    end
    x, y = y, z
  end
  return top / v.top, bright / v.top
end

-- Two notes and more at once have a common period too, that of a much lower tone which nobody plays: C, E and G are its 4th, 5th and 6th partial, a fifth its 2nd and 3rd.
-- But then hardly anything is at its 1st, 7th, 11th and 13th. Gives their share of the first 16 partials of the pitch f, and that of the 1st alone
-- Gives their share of the first 16 partials of the pitch f, and that of the 1st alone. Then what a room does: the last note still rings under the new one, and both together
-- have such a common period as well. If nearly all is at the multiples of two numbers, and each of them has far more than the rest, these are the two notes: gives them and the share of each.
-- (With 2 it takes more: a voice with weak odd partials looks nearly like that)
local HOLLOW = .0008
local TWO = {}; for b = 4, 9 do for a = 2, b - 1 do if b % a > 0 and not (a == 4 and b == 6 or a == 6 and (b == 8 or b == 9)) then TWO[#TWO + 1] = {a, b} end end end
local function partials(q, v, c, f)
  local g, W, N = v.f, v.W, v.N; g.clear(0, W + 1, N - W); g.copy(q.low, c - W // 2 + 1, W, 1); g.multiply(v.win, 1, W, 1); g.fft_real(N, true)
  local all, rare, first, loud, sum = 1e-20, 0, 0, {}, 1e-20
  for k = 1, 20 do
    local x = k * f * N / q.fs; if x > N / 2 - 3 then break end
    local most = 0; for i = floor(x), floor(x) + 1 do local a, b = g[2 * i + 1], g[2 * i + 2]; a = a * a + b * b; if a > most then most = a end end
    if k < 17 then all = all + most; if k == 1 then first = most end if k == 1 or k == 7 or k == 11 or k == 13 then rare = rare + most end end
    if k * f < 4100 then loud[k] = most; sum = sum + most end
  end
  local least, two, one, other = .025, nil, 0, 0
  for _, t in ipairs(#loud > 8 and TWO or {}) do
    local a, b, both = 0, 0, 0
    for k = t[1], #loud, t[1] do a = a + loud[k] end for k = t[2], #loud, t[2] do b = b + loud[k] end for k = t[1] * t[2], #loud, t[1] * t[2] do both = both + loud[k] end
    local rest = 1 - (a + b - both) / sum; if rest < least and min(a, b) - both > (t[1] == 2 and 6 or 3) * rest * sum then least, two, one, other = rest, t, a / sum, b / sum end
  end
  return rare / all, first / all, two, one, other
end

-- the path ----------------------------------------------------------------------------------------------------------------
local PITCH = 640                      -- steps of a semitone in the memory
-- the best way through the candidates of the frames first to last: the number of the one in each
local function path(cands, first, last, rest)
  local back = {}; local old, olds       -- the candidates of the frame before, and what the best path to each is worth
  for j = first, last do
    local l = cands[j]; local now, from = {}, {}
    for i = 1, #l do
      local h = l[i]; local p = h.p; local best, at = old and -huge or 0, 1
      if old then
        for k = 1, #old do
          local g = old[k].p; local v = olds[k]
          if g and p then local d = abs(g - p); if d > .3 then v = v - JUMP * (d - .3) end elseif g or p then v = v - TURN end
          if v > best then best, at = v, k end
        end
      end
      now[i] = best + h.v; from[i] = at
    end
    old, olds = l, now; back[j] = from
    if j % 16 == 0 then rest() end
  end
  local best, at = -huge, 1; for i = 1, #olds do if olds[i] > best then best, at = olds[i], i end end
  local way = {}; for j = last, first, -1 do way[j] = at; at = back[j][at] end
  return way
end
-- hears the frames a to b - 1. rest(): called often, comes back when there is time again
local function hear(q, a, b, rest)
  local first, last = max(0, a - WARM), min(q.frames - 1, b - 1 + WARM)
  local side = .06; local start = lower(q, first * DT - side, (last - first) * DT + 2 * side + .01, rest)
  local env, erate = q.env, q.sr / q.E
  local cands, loud, clear = {}, {}, {}          -- of each frame: the candidates, how loud it is, how loud what is bright in it
  for j = first, last do
    local t = j * DT; local c = floor((t - start) * q.fs + .5); local list = {}
    local x = (t - start) * erate; local k = floor(x); local u, v = env[k + 1] or 0, env[k + 2] or 0; local e = u + (v - u) * (x - k)
    local dB = DB * log(e + 1e-10); loud[j] = dB
    local under = around(q, t) - 3 - dB; local hiss = 0                    -- how far below the loudest around
    clear[j] = -120
    if under < 50 and dB > -85 then
      local low, bright = look(q, q.short, c, list); clear[j] = DB * log(max(bright, 1e-12)); hiss = max(0, -4 - DB * log(low / e + 1e-10)) * HISS
      local function sure() for i = 1, #list do if list[i][2] >= ENOUGH then return true end end end
      if not sure() then look(q, q.middle, c, list); if not sure() then look(q, q.long, c, list) end end
    end
    -- the best ones, no two of the same pitch
    local l = {}
    for i = 1, #list do
      local f, s = 1 / list[i][1], list[i][2]; if s > 1 then s = 1 / s end s = s - hiss
      if f > LOWEST and f < HIGHEST and s > .25 then
        local p = 69 + OCT * log(f / 440); local place = #l + 1
        for k = 1, #l do local h = l[k]; if abs(h.p - p) < .5 then place = h.s < s and k; break end end
        if place then l[place] = {p = p, s = s, v = s + OCTAVE * (p - 60) / 12} end
      end
    end
    if #l > 7 then table.sort(l, function(a, b) return a.v > b.v end); for i = #l, 8, -1 do l[i] = nil end end
    l[#l + 1] = {p = false, s = 0, v = NONE + .8 * max(0, (under - 28) / 20)}
    cands[j] = l
    if j % 8 == 0 then rest() end
  end
  local way = path(cands, first, last, rest)
  -- where two notes at once were taken for a third one, that does not count any more, and the path is looked for once again
  local seen = {}
  local function pitch_at(j) return cands[j][way[j]].p end
  local function judged(j) local p = pitch_at(j); if not p then return 1, 0 end return partials(q, q.long, floor((j * DT - start) * q.fs + .5), 440 * 2 ^ ((p - 69) / 12)) end
  local asked = {}
  for round = 1, 3 do
    local again = false
    for j = first + -first % SEEN, last, SEEN do
      local p = pitch_at(j)
      if asked[j] ~= p then
        asked[j] = p; local few, one, two, x, y = judged(j); if round == 1 then seen[j] = {few < HOLLOW and 1 or 0, floor(one * 200), floor(max(0, cands[j][way[j]].s) * 255 + .5)} end
        if few < HOLLOW or two then
          again = true
          for i = max(first, j - SEEN + 1), min(last, j + SEEN - 1) do
            local l, s = cands[i], nil
            for _, h in ipairs(l) do if h.p and abs(h.p - p) < .6 then s = h.s; if not h.out then h.out = true; h.v = h.v - .4 end end end
            if two and s then
              for k = 1, 2 do
                local m, w = p + OCT * log(two[k]), s * (k == 1 and x or y)
                for _, h in ipairs(l) do if h.p and abs(h.p - m) < .5 and not h.out then if w > h.s then h.v = h.v + w - h.s; h.s = w end end end
              end
            end
          end
        end
        rest()
      end
    end
    if not again then break end
    way = path(cands, first, last, rest)
  end
  -- 6 bytes a frame: pitch (0: none), how sure, how loud, how bright. For each sixth also what the partials say
  local o, more = {}, {}
  for j = a, b - 1 do
    local h = cands[j][way[j]]
    o[#o + 1] = ("<I2BI2B"):pack(h.p and floor(h.p * PITCH + .5) or 0, floor(max(0, h.s) * 255 + .5), floor(max(0, loud[j] + 200) * 200 + .5), floor(min(255, (clear[j] + 120) * 2) + .5))
    if j % SEEN == 0 then local v = seen[j]; more[#more + 1] = string.char(v[1] + (v[1] == 1 and judged(j) < HOLLOW and 2 or 0), v[2], v[3]); rest() end
  end
  return {frames = table.concat(o), seen = table.concat(more)}
end

-- notes -------------------------------------------------------------------------------------------------------------------
-- The middle of the pitch of the frames a to b: where it swings like a vibrato (3.7 to 10 Hz, up to 2.2 semitones up and down) the middle between the turning points, else the pitch itself.
-- Frames without a pitch give false. Also the swings that were taken for a vibrato: {from frame, to frame, how far}
local function middle(p, a, b, rest)
  local m, turns, swings = {}, {}, {}; rest = rest or function() end
  for i = a, b do
    local v = p[i]
    if v then local x, y = i > a and p[i - 1], i < b and p[i + 1]; if x and y and abs(x - v) < 1 and abs(y - v) < 1 then v = (x + 2 * v + y) / 4 end end
    m[i] = v
  end
  local i = a
  while i <= b do
    if not m[i] then i = i + 1 else
      -- the turning points of this stretch; what turns back less than 0.12 semitones does not count. A gap of up to 30 ms does not end it
      local hi, lo, up = i, i, nil; local first = #turns + 1; local gap = 0
      turns[first] = i
      while i <= b and gap <= 6 do
        local v = m[i]
        if v then
          gap = 0
          if v > m[hi] then hi = i end if v < m[lo] then lo = i end
          if up ~= false and v < m[hi] - .12 then if up == nil and lo < hi or up then if hi > turns[first] then turns[#turns + 1] = hi end end up = false; lo = i
          elseif up ~= true and v > m[lo] + .12 then if up == nil and hi < lo or up == false then if lo > turns[first] then turns[#turns + 1] = lo end end up = true; hi = i end
          if up == true and v >= m[hi] then hi = i elseif up == false and v <= m[lo] then lo = i end
        else gap = gap + 1 end
        i = i + 1; if i % 1024 == 0 then rest() end
      end
      turns[#turns + 1] = 0            -- 0: the stretch ends
    end
  end
  -- chains of swings that are alike
  local k = 1; local q = {}
  local function fits(j)               -- the swing from turn j to the next
    local x, y = turns[j], turns[j + 1]; if not x or not y or x == 0 or y == 0 then return end
    local far, len = abs(m[x] - m[y]), y - x
    if far < .15 or far > 4.4 or len < 9 or len > 28 then return end
    return far, len
  end
  while k < #turns do
    local far, len = fits(k)
    if not far then k = k + 1 else
      local z = k + 1
      while true do
        local f, l = fits(z); if not f or f > far * 2.2 or f < far / 2.2 or l > len * 1.9 or l < len / 1.9 then break end
        far, len, z = f, l, z + 1
      end
      if z - k >= 3 then
        -- short notes up and down stay long at their pitch and change quickly, a vibrato moves all the time
        local still, all = 0, 0
        for j = k, z - 1 do
          local x, y = turns[j], turns[j + 1]; local c, h = (m[x] + m[y]) / 2, abs(m[x] - m[y]) / 2
          for i = x, y - 1 do if m[i] then all = all + 1; if abs(m[i] - c) > .6 * h then still = still + 1 end end end
        end
        if still < .76 * all then
          -- the last swing may be the way to the next note, the first one that from the note before: then the pitch does not come back from it
          local function stays(j, step)
            local x, y = turns[j], turns[j + step]; local len = abs(x - turns[j - step]); local far = abs(m[x] - m[turns[j - step]])
            if y and y ~= 0 and x ~= 0 then return abs(m[y] - m[x]) < .45 * far or abs(y - x) > 2 * len end
            local n = 0; for i = x, step > 0 and min(b, x + 2 * len) or max(a, x - 2 * len), step do if m[i] and abs(m[i] - m[x]) < .3 * far then n = n + 1 end end
            return n > 1.2 * len
          end
          local x, y = k, z; if stays(z, 1) then y = z - 1 end if stays(k, -1) then x = k + 1 end
          q[#q + 1] = {x, y}
        end
      elseif z - k == 2 then             -- one swing up and down only: the end of a note whose vibrato has just begun, when it goes around the pitch that was held before it
        local x, y, w = turns[k], turns[k + 1], turns[z]; local c, one, two = (m[x] + 2 * m[y] + m[w]) / 4, y - x, w - y
        local e = x - one * 3 // 4; local on = one >= 12 and two >= 12 and max(one, two) < 1.5 * min(one, two) and e - 14 >= a
        for i = e, on and e - 14 or e, -1 do if not m[i] or abs(m[i] - c) > .3 then on = false; break end end
        if on then q[#q + 1] = {k, z} end
      end
      k = max(z - 1, k + 1)
    end
  end
  local o = {}; for i = a, b do o[i] = m[i] end
  for _, c in ipairs(q) do
    local at = {}
    for j = c[1], c[2] do
      local x = m[turns[j]]
      at[j] = j == c[1] and (x + m[turns[j + 1]]) / 2 or j == c[2] and (x + m[turns[j - 1]]) / 2 or (m[turns[j - 1]] + 2 * x + m[turns[j + 1]]) / 4
    end
    at[c[1]] = at[c[1] + 1]; at[c[2]] = at[c[2] - 1]
    for j = c[1], c[2] - 1 do
      local x, y = turns[j], turns[j + 1]; swings[#swings + 1] = {x, y, abs(m[x] - m[y]) / 2}
      for i = x, y do if m[i] then o[i] = at[j] + (at[j + 1] - at[j]) * (i - x) / (y - x) end end
    end
    -- the half swing at both ends
    local function out(j, step, len, h)
      local x = turns[j]; for i = x + step, x + step * len, step do if i < a or i > b or not m[i] or abs(m[i] - at[j]) > h * 1.15 then return end o[i] = at[j] end
    end
    out(c[1], -1, turns[c[1] + 1] - turns[c[1]], abs(m[turns[c[1]]] - m[turns[c[1] + 1]]) / 2); out(c[2], 1, turns[c[2]] - turns[c[2] - 1], abs(m[turns[c[2]]] - m[turns[c[2] - 1]]) / 2)
  end
  return o, swings
end

-- the centre of the frames a to b of a middle line: the median of them, those in the middle of the note counting more, then the mean of what lies around it
local function centre(m, e, a, b)
  local len = b - a + 1; local t, w, all = {}, {}, 0; local top = -huge
  for i = a, b do if m[i] and e[i] > top then top = e[i] end end
  for i = a, b do
    if m[i] then
      local x = min(i - a + 1, b - i + 1) / len; local g = min(1, .15 + 4 * x) * max(.05, min(1, 1 + (e[i] - top + 6) / 18)); t[#t + 1] = i; w[i] = g; all = all + g
    end
  end
  if #t == 0 then return end
  table.sort(t, function(x, y) if m[x] == m[y] then return x < y end return m[x] < m[y] end)         -- equal ones in order too, else the sum below ends in other digits each time
  local s, c = 0, m[t[1]]; for _, i in ipairs(t) do s = s + w[i]; if s >= all / 2 then c = m[i] break end end
  for _ = 1, 2 do local x, y = 0, 0; for _, i in ipairs(t) do local d = abs(m[i] - c); if d < .5 then local g = w[i] * (1 - 2 * d); x = x + g * m[i]; y = y + g end end if y > 0 then c = x / y end end
  return c
end

-- What a note is like: p its centre, d0 and d1 how far from it the pitch lies at its beginning and its end (semitones, vibrato taken out),
-- vib how far the vibrato goes up and down from the middle (semitones, 0: none), rate its swings in Hz. Nil where there is no pitch
function E.measure(track, s0, s1)
  local a, b = max(1, floor((s0 - track.t0) / DT + .5) + 1), min(track.n, floor((s1 - track.t0) / DT + .5))
  while a <= b and not track.p[a] do a = a + 1 end while b >= a and not track.p[b] do b = b - 1 end
  if a > b then return nil end
  local m, swings = middle(track.p, a, b); local c = centre(m, track.e, a, b)
  local part = max(1, min(12, floor((b - a + 1) * .15)))
  local function mean(x, y) local s, n = 0, 0; for i = x, y do if m[i] then s = s + m[i]; n = n + 1 end end return n > 0 and s / n - c or 0 end
  local vib, t = 0, 0; for _, s in ipairs(swings) do vib = vib + s[3] * (s[2] - s[1]); t = t + s[2] - s[1] end
  return {p = c, d0 = mean(a, a + part - 1), d1 = mean(b - part + 1, b), vib = t > 0 and vib / t or 0, rate = t > 0 and #swings / (2 * t * DT) or 0}
end

local SPLIT = 11                       -- frames without a pitch that always part two notes
local GAP, DIP = 5, 7                  -- so many do when it also gets quieter by so many dB: a consonant. And a rise by so many dB is a new attack
local DULL, CLEAR = 9, 7               -- the brightness falls and comes back by so many dB in a voiced consonant. In a new attack it rises by at least so many
local CHANGE = 5.5                     -- what a new note costs, against 10 ms at a wrong pitch, which cost up to 1.5
local QUICK, CREEP = 9, 25              -- frames from note to note that are a leap, and of the longest scoop or fall
local LEAST = 12                       -- frames of the shortest note
-- the notes of a track
local function notes_of(track, rest)
  local p, e, c, h, n = track.p, track.e, track.c, track.h, track.n; local o = {}
  -- stretches with a pitch; what is shorter than 30 ms is none
  local runs = {}; local i = 1
  while i <= n do
    if p[i] then local a = i; while i < n and p[i + 1] do i = i + 1 end if i - a >= 5 then runs[#runs + 1] = {a, i} end end
    i = i + 1; if #runs % 16 == 0 or i % 1024 == 0 then rest() end
  end
  local function most(a, b) local v = -huge; for k = max(1, a), min(n, b) do if e[k] > v then v = e[k] end end return v end
  local function least(a, b) local v = huge; for k = max(1, a), min(n, b) do if e[k] < v then v = e[k] end end return v end
  -- how bright it is within w frames before and behind k, the lesser of both
  local function bright(k, w, before)
    local x, y = -huge, -huge; for i = max(1, k - w), k do if h[i] > x then x = h[i] end end for i = k, min(n, k + w) do if h[i] > y then y = h[i] end end
    return before and y or min(x, y)
  end
  -- over a small gap the note goes on, unless the sound gets quiet there as in a consonant
  local joined = {}
  for _, x in ipairs(runs) do
    local y = joined[#joined]
    if y then
      local gap = x[1] - y[2] - 1
      if gap < SPLIT and not (gap >= GAP and min(most(y[2] - 12, y[2]), most(x[1], x[1] + 16)) - least(y[2], x[1]) >= DIP) and abs(p[y[2]] - p[x[1]]) < 3 then y[2] = x[2]; x = nil end
    end
    if x then joined[#joined + 1] = {x[1], x[2]} end
  end
  for _, x in ipairs(joined) do
    local a, b = x[1], x[2]; local line, swings = middle(p, a, b, rest); rest()
    -- new attacks: the sound gets louder all at once after it got quieter, what is bright in it too. Or that alone gets quieter and comes back: an m, n, l or v
    local swing = {}; for _, w in ipairs(swings) do for i = w[1], w[2] do swing[i] = true end end
    local cuts = {}; local k = a + 12
    while k <= b - 10 do
      local rise = most(k + 1, k + 9) - e[k]
      local dull = bright(k, 18) - h[k]
      if e[k] <= e[k - 1] and e[k] < e[k + 1] and rise >= (swing[k] and 13 or DIP) and bright(k, 9, 0) - h[k] >= CLEAR and most(cuts[#cuts] or max(a, k - 60), k) - e[k] >= 4
        or h[k] <= h[k - 1] and h[k] < h[k + 1] and dull >= (swing[k] and DULL + 3 or DULL) and min(most(k - 18, k), most(k, k + 18)) - e[k] >= 2 then cuts[#cuts + 1] = k; k = k + 11 end
      k = k + 1; if k % 256 == 0 then rest() end
    end
    cuts[#cuts + 1] = b + 1
    local from = a
    for _, to in ipairs(cuts) do
      -- the path through steps of a fifth of a semitone: near the line, but each change costs
      local z = to - 1; local lo, hi = huge, -huge
      for i = from, z do local v = line[i]; if v then if v < lo then lo = v end if v > hi then hi = v end end end
      lo = lo - .2; local G = min(240, floor((hi - lo) / .2) + 2); local cost, back, points = {}, {}, {}
      for g = 1, G do cost[g] = 0 end
      for i = from, z, 2 do
        local v = line[i] or line[i + 1]
        if v then
          local bk = {}; local best, at = huge, 1; for g = 1, G do local w = cost[g]; if w < best then best, at = w, g end end
          best = best + CHANGE
          for g = 1, G do
            local d = (lo + g * .2 - v) / .45; d = d * d; if d > 1.5 then d = 1.5 end
            local w = cost[g]; if w > best then w = best; bk[g] = at end cost[g] = w - best + CHANGE + d
          end
          points[#points + 1] = i; back[#points] = bk; if #points % 32 == 0 then rest() end
        end
      end
      local g, w = 1, huge; for k = 1, G do if cost[k] < w then g, w = k, cost[k] end end
      local parts = {{z = z, g = lo + g * .2}}
      for k = #points, 1, -1 do local h = back[k][g]; if h and k > 1 then parts[#parts].a = points[k]; g = h; parts[#parts + 1] = {z = points[k] - 1, g = lo + g * .2} end end
      parts[#parts].a = from
      local list = {}; for k = #parts, 1, -1 do local q = parts[k]; q.c = centre(line, e, q.a, q.z) or q.g; list[#list + 1] = q end
      -- a note stays at its pitch for a while. What does not is the way to the next one, or the end of the last one
      local function still(q, near) local most, now = 0, 0; for i = q.a, q.z do local v = line[i]; if v and abs(v - q.c) < near then now = now + 1; if now > most then most = now end elseif v then now = 0 end end return most end
      -- a short one at the edge of a phrase is a note when it stands still and the voice then leaps. A scoop or a fall creeps
      local function leaps(q, y)
        local step = q.a < y.a and 1 or -1; local first, last = step > 0 and q.a or q.z, step > 0 and y.z or y.a
        if abs(q.c - y.c) < 1.5 then return false end
        for i = step > 0 and y.a or y.z - 12, step > 0 and y.a + 12 or y.z do
          if swing[i] then               -- after a vibrato: its last swing never stands still
            local now, lo, hi = 0, huge, -huge
            for k = q.a, q.z do local v = p[k] or huge; lo, hi = min(lo, v), max(hi, v); if hi - lo > .2 then now, lo, hi = 0, v, v end now = now + 1; if now >= 10 then break end end
            if now < 10 then return false end
            break
          end
        end
        local j = first; while j ~= last and not (line[j] and abs(line[j] - y.c) < .35) do j = j + step end
        local i = j; while i ~= first and not (line[i] and abs(line[i] - q.c) < .3) do i = i - step end
        local on = 0; for k = min(first, i), max(first, i) do if line[k] and abs(line[k] - q.c) < .3 then on = on + 1 end end
        return abs(j - i) <= QUICK and on >= 9
      end
      local k = 1
      while k <= #list do
        local q, before, after = list[k], list[k - 1], list[k + 1]
        local short = q.z - q.a < 18 and (not after or not before)            -- a scoop or a fall also when it is slow at its end
        if short and #list > 1 and leaps(q, after or before) then short = false end
        local passing = before and after and q.z - q.a < 30 and (q.c - before.c) * (after.c - q.c) > 0          -- on the way up or down it has to stand still to be a note
        if #list > 1 and (short or still(q, passing and .3 or .4) < (passing and 13 or 10)) then
          if after and not (before and abs(before.c - q.c) < .7 and abs(after.c - q.c) > .7) then after.a = q.a else before.z = q.z end
          table.remove(list, k); local y = after or before; if y ~= after then k = k - 1 end; y.c = centre(line, e, y.a, y.z) or y.c; if y == after and k > 1 then k = k - 1 end
        elseif before and abs(before.c - q.c) < ((k == 2 and before.z - before.a < 32 or not after and q.z - q.a < 32) and .8 or .6) then before.z = q.z; before.c = centre(line, e, before.a, before.z) or before.c; table.remove(list, k); k = max(1, k - 1)
        else k = k + 1 end
      end
      -- the way from one note to the next belongs to the next
      for k = 2, #list do
        local x, y = list[k - 1], list[k]; local far = max(.2, min(.35, .1 * abs(x.c - y.c))); local i = y.a
        while i > x.a + 10 and i > y.a - 40 and (not line[i - 1] or abs(line[i - 1] - x.c) > far and (i > y.a - 6 or not line[i - 4] or not line[i] or (line[i] - line[i - 4]) * (y.c - x.c) > .1 * abs(y.c - x.c) ^ .5)) do i = i - 1 end
        y.a = i; x.z = i - 1
      end
      if #list > 1 and list[1].z - list[1].a < CREEP and not leaps(list[1], list[2]) then list[2].a = list[1].a; table.remove(list, 1) end
      if #list > 1 and list[#list].z - list[#list].a < CREEP and not leaps(list[#list], list[#list - 1]) then list[#list - 1].z = list[#list].z; list[#list] = nil end
      for _, q in ipairs(list) do o[#o + 1] = q end
      from = to; rest()
    end
  end
  -- what only rings on is no note any more
  local notes = {}
  for _, q in ipairs(o) do
    rest(); local a, z = q.a, q.z; local top = most(a, z)
    while z > a and (not p[z] or e[z] < top - 26) do z = z - 1 end while a < z and (not p[a] or e[a] < top - 30) do a = a + 1 end
    if z - a + 1 >= LEAST then
      local sure = 0; for i = a, z do sure = sure + (p[i] and c[i] or 0) end
      local v = centre(middle(p, a, z), e, a, z)
      -- a very short one has to be surer, the more so the quieter it is than what is around it: else it is the last note in the echo of the room
      local need = .55; if z - a < 25 then need = .70 + .03 * max(0, most(a - 60, z + 60) - 3 - most(a, z)) end
      if v and sure / (z - a + 1) > need then notes[#notes + 1] = {s0 = track.t0 + (a - 1) * DT, s1 = track.t0 + z * DT, p = v} end
    end
  end
  return notes
end

-- judging ------------------------------------------------------------------------------------------------------------------
-- the blocks of a job as one track. seen: from frame number to {hollow at first sight, share of the first partial, still hollow in the end}
local function track_of(job, rest)
  local p, c, e, h2, seen, n = {}, {}, {}, {}, {}, 0; local first = job.a * BLOCK
  for b = job.a, job.b do
    local h = job.m.blocks[b]; local at = 1
    for i = 1, #h.frames // 6 do local x, y, z, w; x, y, z, w, at = ("<I2BI2B"):unpack(h.frames, at); n = n + 1; p[n] = x > 0 and x / PITCH; c[n] = y / 255; e[n] = z / 200 - 200; h2[n] = w / 2 - 120 end
    local k = -(-b * BLOCK // SEEN) * SEEN; for i = 1, #h.seen, 3 do local one, two, c = h.seen:byte(i, i + 2); if p[k - first + 1] then seen[k - first + 1] = {one > 0, two / 200, one > 1, c / 255} end k = k + SEEN end
    rest()
  end
  return {t0 = first * DT, dt = DT, n = n, p = p, c = c, e = e, h = h2}, seen
end
-- More than one note at once? Then most of what is loud is hollow (see partials), or not much like itself after any time
local function several(t, seen, rest)
  local loud, sec = {}, 200; for i = 1, t.n do local k = i // sec; if t.e[i] > (loud[k] or -200) then loud[k] = t.e[i] end if i % 1024 == 0 then rest() end end
  local all, bad, count = 0, 0, 0
  for i, v in pairs(seen) do
    local k = i // sec; count = count + 1; if count % 256 == 0 then rest() end
    if t.e[i] > max(loud[k], loud[k - 1] or -200, loud[k + 1] or -200) - 20 then all = all + 1; bad = bad + (v[1] and 1 or max(0, min(1, (.95 - v[4]) / .25))) end
  end
  return all >= 5 and bad / all > .43, all > 0 and bad / all or 0
end
-- The mains hum in the pauses: a pitch of exactly 50, 60, 100 or 120 Hz that never moves, far below the voice
local HUM = {}; for i, f in ipairs{50, 60, 100, 120} do HUM[i] = 69 + OCT * log(f / 440) end
local function hums(t, rest)
  local p, e, n = t.p, t.e, t.n; local loud, first = {}, floor(t.t0 / DT + .5)                -- the loudest of each second
  for i = 1, n do local k = (first + i) // 200; if e[i] > (loud[k] or -200) then loud[k] = e[i] end if i % 1024 == 0 then rest() end end
  for _, h in ipairs(HUM) do
    local i, stop = 1, 1024
    while i <= n do
      if i > stop then rest(); stop = i + 1024 end
      local a, off = i, 0; while p[i] and abs(p[i] - h) < .12 do off = off + abs(p[i] - h); i = i + 1 end
      if i - a >= 12 and off < .05 * (i - a) then
        local top, k = -200, (first + a) // 200; for j = a, i - 1 do top = max(top, e[j]) end
        local around = -200; for j = k - 2, k + 2 do around = max(around, loud[j] or -200) end
        if top < around - 12 then for j = a, i - 1 do p[j] = false; t.c[j] = 0 end end
      end
      if i == a then i = i + 1 end
    end
  end
end
-- Short islands that lie far from what is around them and are hollow come from two notes at once: the end of one in the echo of the room and the next. What is shorter than 30 ms is nothing at all
local function tidy(t, seen, rest)
  local p, n = t.p, t.n; local i, stop = 1, 1024
  while i <= n do
    if i > stop then rest(); stop = i + 1024 end
    if p[i] then
      local a = i; while i < n and p[i + 1] and abs(p[i + 1] - p[i]) < 5 do i = i + 1 end
      local bad, all = 0, 0; if i - a < 200 then for k = a, i do local v = seen[k]; if v then all = all + 1; if v[3] then bad = bad + 1 end end end end
      local s, u, v = 0, a > 1 and p[a - 1], p[i + 1]
      if i - a < 60 and u and v and (u - p[a]) * (v - p[i]) > 0 then for k = a, i do s = s + t.c[k] end if s / (i - a + 1) < .9 then bad = all + 1 end end
      if i - a < 5 or bad > all / 2 then for k = a, i do p[k] = false; t.c[k] = 0 end end
    end
    i = i + 1
  end
end
-- Only when somebody said that this is one voice: where the last note still rings the next one starts at a pitch that fits both, a whole number of times too low, or too high.
-- One voice does not leap there and back within a moment, so that is taken as the pitch of the note beside it
local function fold(t, rest)
  local p, n = t.p, t.n; local list, i = {}, 1
  while i <= n do
    if p[i] then local a = i; while i < n and p[i + 1] and abs(p[i + 1] - p[i]) < 3 do i = i + 1 end list[#list + 1] = {a, i} end
    i = i + 1; if i % 1024 == 0 then rest() end
  end
  local function beside(j, step)         -- the pitch of the next longer piece on that side, near its edge
    local q = list[j]; local i = j + step; local y = list[i]
    while y and y[2] - y[1] <= q[2] - q[1] and max(q[1] - y[2], y[1] - q[2]) <= 12 do i = i + step; y = list[i] end
    if not y or max(q[1] - y[2], y[1] - q[2]) > 12 then return end
    local s = {}; for k = step > 0 and y[1] or max(y[1], y[2] - 15), step > 0 and min(y[2], y[1] + 15) or y[2] do if p[k] then s[#s + 1] = p[k] end end table.sort(s); return s[#s // 2 + 1]
  end
  for j = #list, 1, -1 do
    local q = list[j]
    if q[2] - q[1] < 60 then
      for side = 1, 2 do
        local to = beside(j, side == 1 and 1 or -1); local fit, by = 0, {}
        if to then
          for k = q[1], q[2] do
            local d = to - p[k]; local m = floor(2 ^ (abs(d) / 12) + .5)
            if m > 1 and m <= 6 then local v = d > 0 and p[k] + OCT * log(m) or p[k] - OCT * log(m); if abs(v - to) < 1 then fit = fit + 1; by[k] = v end end
          end
        end
        if fit > .6 * (q[2] - q[1] + 1) then for k = q[1], q[2] do p[k] = by[k] or false; if not by[k] then t.c[k] = 0 end end break end
      end
    end
    if j % 64 == 0 then rest() end
  end
end
-- A drum has a pitch as well: nearly a pure tone, loudest at once, and it falls off without a stop. One among notes is taken away, and where many are like that there are no notes
local function drums(t, seen, notes, rest)
  local o, thuds = {}, 0
  for _, q in ipairs(notes) do
    rest(); local a, z = floor((q.s0 - t.t0) / DT + .5) + 1, floor((q.s1 - t.t0) / DT + .5); local top, at = -huge, a
    for i = a, z do if t.e[i] > top then top, at = t.e[i], i end end
    local pure, n = 0, 0; for i = a, z do local v = seen[i]; if v then n = n + 1; pure = pure + v[2] end end
    local fall, soon = (top - t.e[z]) / max(1, z - at) / DT, top - t.e[min(z, at + 12)]
    if n > 0 and pure / n > .85 and at - a < 12 and (q.p < 51 and fall > 45 and soon >= 4 or q.p < 70 and fall > 80 and soon >= 5) then thuds = thuds + 1; if pure / n < .97 then o[#o + 1] = q end else o[#o + 1] = q end
  end
  return thuds > .3 * #notes and {} or o
end

-- jobs ---------------------------------------------------------------------------------------------------------------------
local Job = {}; Job.__index = Job
local function work(job, rest)
  local m = job.m
  for b = job.a, job.b do
    if not m.blocks[b] then local a = b * BLOCK; local z = min(job.frames, a + BLOCK); m.blocks[b] = hear(job, a, z, rest); m.count = m.count + z - a end
    job.at = b + 1; rest()
  end
  local t, seen = track_of(job, rest); local refused, odd = several(t, seen, rest); local poly = refused and not job.alone
  if not poly then hums(t, rest); if refused then fold(t, rest) end tidy(t, seen, rest) end
  rest(); m.last = {a = job.a, b = job.b, refused = refused, alone = job.alone, track = t, notes = poly and {} or drums(t, seen, notes_of(t, rest), rest), poly = poly, odd = odd}
end
local function finish(job)
  local l = job.m.last; job.track, job.poly, job.odd, job.forced = l.track, l.poly, l.odd, l.refused and not l.poly; job.notes = {}
  for _, q in ipairs(l.notes) do if q.s1 > job.from and q.s0 < job.to then job.notes[#job.notes + 1] = {s0 = q.s0, s1 = q.s1, p = q.p} end end
  job.done = true; job.progress = 1; clean()
  for _, k in ipairs{"raw", "A", "B", "low", "shape", "soft", "short", "middle", "long", "env", "co", "loud", "pair"} do job[k] = nil end
end
local function fail(job, why) job.fault = why; job.done = true; job.poly = false; job.notes = {}; job.track = {t0 = 0, dt = DT, n = 0, p = {}, c = {}, e = {}}; return true end

-- source: a PCM_source. from, to: only this part of it (seconds), nil: all. The track then covers this part and at least a second around it, the notes are those that touch it.
-- alone: somebody who knows says that this is one voice. What would be refused as several gets its notes all the same, and job.forced is true. For all else nothing changes.
-- The track belongs to the ear, do not change it
function E.job(source, from, to, alone)
  local job = setmetatable({source = source, progress = 0, done = false, alone = alone and true or false}, Job)
  if not there(source) then fail(job, "The audio is not there any more"); return job end
  local kind = r.GetMediaSourceType(source, "")
  local len, beats = r.GetMediaSourceLength(source); local sr = floor(r.GetMediaSourceSampleRate(source) + .5); local ch = r.GetMediaSourceNumChannels(source)
  if kind == "MIDI" or kind == "MIDIPOOL" or beats then fail(job, "This is not audio"); return job end
  if sr <= 0 or len <= 0 or ch <= 0 then fail(job, "The file is missing or offline"); return job end
  job.len, job.sr, job.ch, job.w = len, sr, ch, min(ch, 2); job.samples = floor(len * sr + .5)
  local D = 1; while sr / D >= 20000 do D = D * 2 end job.D, job.E, job.fs = D, 32 * D, sr / D
  job.frames = max(1, floor(len / DT))
  job.raw = r.new_array(CHUNK * ch * 2 + 8); job.loud, job.pair = {}, {}
  if (r.PCM_Source_GetPeaks(source, sr, 0, ch, min(64, job.samples), 0, job.raw) & 0xFFFFF) == 0 then fail(job, "The file cannot be read"); return job end
  job.name = name_here(source, len, ch); peaked[job.name] = nil; peaks_there(source, job.name, 0)
  local key = name_of(source, len, sr, ch); local m = heard[key]; if not m then m = {blocks = {}, count = 0}; heard[key] = m end
  job.m = m; touch(m)
  job.from, job.to = max(0, from or 0), min(len, to or len)
  job.a = max(0, floor((job.from - 1) / DT / BLOCK)); job.b = max(0, min((job.frames - 1) // BLOCK, floor((job.to + 1) / DT / BLOCK))); job.a = min(job.a, job.b); job.at = job.a
  local l = m.last; if l and l.a == job.a and l.b == job.b and (l.alone == job.alone or not l.refused) then finish(job) return job end
  job.A, job.B = r.new_array(CHUNK * job.w), r.new_array(CHUNK * job.w)
  job.low = r.new_array(ceil(((BLOCK + 2 * WARM) * DT + 1) * job.fs) + CHUNK)
  job.shape, job.soft = shape(job), soft(job); job.short, job.middle, job.long = frame(job, SHORT), frame(job, MIDDLE), frame(job, LONG)
  return job
end

function Job:step(seconds)
  if self.done then return true end
  if not there(self.source) then return fail(self, "The audio is not there any more") end
  local stop = r.time_precise() + (seconds or .008)
  if not self.co and not peaks_there(self.source, self.name, seconds or .008) then return false end
  if not self.co then
    self.co = coroutine.create(function() work(self, function() if r.time_precise() >= self.stop then coroutine.yield() end end) end)
  end
  self.stop = stop
  local ok, call = true, self.call
  repeat
    if call then ok, call = coroutine.resume(self.co, call()) else ok, call = coroutine.resume(self.co) end
  until not call or not ok or r.time_precise() >= stop
  if not ok then self.done = true; error(call, 0) end
  self.call = call
  if coroutine.status(self.co) == "dead" then finish(self); return true end
  self.progress = (self.at - self.a) / (self.b - self.a + 1) * .98
  return false
end
return E
