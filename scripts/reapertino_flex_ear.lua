-- The ear of the Flex panel: finds the hits in a recording and gives its waveform. It knows only
-- sources (files), no regions, no markers, no window.
--
-- How it listens: the sound is cut into frames of 21 ms, one every 5 ms, and each frame into 21
-- bands of about a third of an octave. A hit is where many bands get louder at once.
-- Louder than what? Than the loudest of the last 60 ms in the same band (above 2.3 kHz: 27 ms), not
-- only than the frame before: so the pulses of a low string, the beating of a cymbal, vibrato and
-- tremolo, which go up and down all the time, are no hits. Loudness counts in decibels above a
-- floor that lies 60 dB below the loudest sound of the seconds around, so a quiet recording gives
-- the
-- same hits as a loud one, and the noise of the room gives none.
--
-- Then the start of each hit is looked for in the samples themselves, in their differences from one
-- to the next: what still rings is mostly low there, and a pick, a stick or a bow is not.
--
-- All that a hit depends on lies within a few seconds around it. So the ear can listen to any part
-- of a long file, in small steps, and always comes to the same result.
local r = reaper
local E = {}
local floor, ceil, max, min, abs, log, exp, huge =
  math.floor, math.ceil, math.max, math.min, math.abs, math.log, math.exp, math.huge
local DB = 10 / log(10)

-- the borders of the bands, in steps of the spectrum (about 47 Hz): 94 Hz to 16 kHz. Lower ones are
-- left out: a frame is too short for them, they would go up and down with each wave
local EDGE =
  { 2, 3, 4, 5, 6, 8, 10, 13, 16, 20, 25, 32, 40, 50, 64, 80, 101, 128, 161, 203, 256, 341 }
local BANDS = #EDGE - 1
-- the lower ones, up to about 2.3 kHz: there pitch, vibrato and beating live
local LOW = 13
local FLOOR = 60 -- dB below the loudest of the seconds around
local LEAST = 0.4 -- dB, on average of all bands: less is no candidate
local HALF = 5 -- dB, on average of all bands: a hit of the strength 0.5
local BLOCK = 2048 -- frames that are heard and remembered together, about 11 s
-- frames before a block that are needed to judge its first ones
local WARM = 16
local PART = 128 -- frames that are read from the file at once
local MARGIN = 0.11 -- seconds around them for the search in the samples

-- A file of floating point numbers can hold broken samples: no number at all, infinite, or absurdly
-- large. What is beyond this counts as silence
local ODD = 64

-- memory
-- ----------------------------------------------------------------------------------------------------------------
-- What was heard, by file and section, so that a second look at a region costs nothing. The least
-- used go when it gets too much.
local heard, used, KEEP, MOST = {}, 0, 60, 400000
E.heard = heard
local function touch(m)
  used = used + 1
  m.used = used
end
local function clean()
  while true do
    local n, hits, old = 0, 0
    for k, m in pairs(heard) do
      n = n + 1
      hits = hits + m.count
      if not old or m.used < heard[old].used then
        old = k
      end
    end
    if not old or n <= KEEP and hits <= MOST then
      return
    end
    heard[old] = nil
  end
end
function E.forget()
  for k in pairs(heard) do
    heard[k] = nil
  end
end

local function there(source)
  return source and r.ValidatePtr2(0, source, "PCM_source*")
end
-- REAPER's peaks. A file that has none yet, or only those of what it was before, gets them here, a
-- little with each call. To begin with that also makes REAPER read a changed file anew:
-- without it even the samples may be the old ones. Tells whether they are there
-- which sources were asked, false while their peaks are being made
local peaked, many = {}, 0
local function name_here(source, len, ch)
  return ("%s %s %.9f %d"):format(tostring(source), r.GetMediaSourceFileName(source, ""), len, ch)
end
local function peaks_there(source, name, seconds)
  local done = peaked[name]
  if done == nil then
    if many > 500 then
      peaked, many = {}, 0
    end
    done = r.PCM_Source_BuildPeaks(source, 0) == 0
    many = many + 1
  end
  if not done then
    local stop = r.time_precise() + seconds
    repeat
      done = r.PCM_Source_BuildPeaks(source, 1) == 0
    until done or r.time_precise() > stop
    if done then
      r.PCM_Source_BuildPeaks(source, 2)
    end
  end
  peaked[name] = done
  return done
end
-- a name for the sound of a source: its file, how long it is, which part of it, and a sum over a
-- second of its samples (a file may be rendered again with the same length).
local function name_of(source, len, sr, ch)
  local o, s = {}, source
  while s do
    local ok, from, len, back = r.PCM_Source_GetSectionInfo(s)
    if ok then
      o[#o + 1] = ("section %.9f %.9f %s"):format(from, len, back)
    end
    local up = r.GetMediaSourceParent(s)
    if not up then
      break
    end
    s = up
  end
  local file = r.GetMediaSourceFileName(s, "")
  o[#o + 1] = file ~= "" and file or tostring(source)
  o[#o + 1] = ("%.9f %d %d"):format(len, sr, ch)
  local sum, buf = 0, r.new_array(512 * ch * 2)
  for i = 0, 7 do
    local got = r.PCM_Source_GetPeaks(source, 4000, len * i / 8, ch, 512, 0, buf) & 0xFFFFF
    if got > 0 then
      for _, v in ipairs(buf.table(1, got * ch)) do
        sum = (sum * 31 + (v > -ODD and v < ODD and floor(v * 1e6) or 7)) & 0xFFFFFFFFFFFF
      end
    end
  end
  o[#o + 1] = tostring(sum)
  return table.concat(o, "\n")
end

-- reading
-- ---------------------------------------------------------------------------------------------------------------
-- REAPER fills no reaper.array for a call out of a coroutine, and the listening is one. So it gives
-- such a call to Job:step, which makes it and goes on
local function peaks(q, rate, at, ch, n)
  return (
    coroutine.yield(function()
      return r.PCM_Source_GetPeaks(q.source, rate, at, ch, n, 0, q.raw)
    end) or 0
  ) & 0xFFFFF
end
-- n samples from sample `at` on into q.buf, tells how many there were. One channel stays as it is,
-- two are pairs, more are added up to two (left ones, right ones).
-- q.right: what the right side counts when both become one signal, 0 where it only cancels the left one out
local function read(q, at, n)
  local ch, raw = q.ch, q.raw
  if n <= 0 then
    return 0
  end
  local got = peaks(q, q.sr, at / q.sr, ch, n)
  if got == 0 then
    return 0
  end
  if ch > 2 then
    local t, o = raw.table(1, got * ch), {}
    for i = 0, got - 1 do
      local x, y, p = 0, 0, i * ch
      for c = 1, ch, 2 do
        x = x + t[p + c]
        if c < ch then
          y = y + t[p + c + 1]
        end
      end
      o[2 * i + 1], o[2 * i + 2] = x, y
    end
    raw.copy(o, 1, 2 * got, 1)
  end
  if ch > 1 then
    local both, one = 0, 0
    for i = 0, 15 do -- a few places are enough to see that
      local a = got * i // 16
      local t = raw.table(2 * a + 1, 2 * min(32, got - a))
      for k = 1, #t, 2 do
        local x, y = t[k], t[k + 1]
        local e = x * x + y * y
        if e < ODD * ODD then
          both = both + (x + y) * (x + y)
          one = one + e
        end
      end
    end
    q.right = both < 0.1 * one and 0 or 1
  end
  q.buf.copy(raw, 1, got * q.w, 1)
  return got
end
-- Puts silence where samples in q.buf are broken. To look at each one costs time, so this is only
-- called when a result cannot be right
local function mend(q, got, rest)
  local n = got * q.w
  for a = 1, n, 4096 do
    local t = q.buf.table(a, min(4096, n - a + 1))
    for i = 1, #t do
      local v = t[i]
      if not (v > -ODD and v < ODD) then
        q.buf[a + i - 1] = 0
      end
    end
    rest()
  end
end
-- the loudest sample (as dB) of a second of the source
local function loudest(q, sec)
  local v = q.loud[sec]
  if v then
    return v
  end
  v = 0
  if sec >= 0 and sec < q.len then
    local ch = min(q.ch, 64)
    local n = 1000
    local got = peaks(q, 1000, sec, ch, n)
    if got > 0 then
      -- without its middle: a recording may lie beside zero
      local t = q.raw.table(1, n * ch * 2)
      local hi, lo = {}, {}
      for c = 1, ch do
        hi[c], lo[c] = -huge, huge
      end
      for i = 0, got - 1 do
        for c = 1, ch do
          local a, b = t[i * ch + c], t[(n + i) * ch + c]
          if a > hi[c] and a < ODD then
            hi[c] = a
          end
          if b < lo[c] and b > -ODD then
            lo[c] = b
          end
        end
      end
      for c = 1, ch do
        v = max(v, (hi[c] - lo[c]) / 2)
      end
    end
  end
  v = 2 * DB * log(max(v, 3e-5))
  q.loud[sec] = v
  return v
end
-- the loudest of the seconds around a time, without steps
local function around(q, t)
  t = t - 0.5
  local k = floor(t)
  local p = q.pair
  if p.k ~= k then
    local a, b = -huge, -huge
    for i = k - 3, k + 4 do
      local v = loudest(q, i)
      if i < k + 4 and v > a then
        a = v
      end
      if i > k - 3 and v > b then
        b = v
      end
    end
    p.k, p.a, p.b = k, a, b
  end
  return p.a + (p.b - p.a) * (t - k)
end

-- the start of a hit
-- ----------------------------------------------------------------------------------------------------
-- the sample where a rise begins: the first one that is louder than those before, on the way to the
-- two loud milliseconds that begin at step b
local function sample(e, b, step)
  local z = (b + 1) * step
  local a, to = max(1, z - 5 * step), min(#e, z + 2 * step)
  local before, most = 0, 0
  for i = max(1, a - 8 * step), a - 1 do
    local v = e[i] - e[i - 1]
    if v > before then
      before = v
    end
  end
  for i = a, to do
    local v = e[i] - e[i - 1]
    if v > most then
      most = v
    end
  end
  local limit = max(before * 1.5, most * 0.02)
  for i = a, to do
    if e[i] - e[i - 1] > limit then
      return i
    end
  end
  return z
end
-- e: energy, summed up, e[0] = 0. lo to hi: where the start may be, sr: how many of them make a
-- second. Also how sudden it is: how many times louder than before
local function start_of(e, lo, hi, sr)
  local N = #e
  local s = e[N]
  hi = min(hi, N)
  -- a sudden start: the first place where two milliseconds are far louder than any two of the 12 before
  local step = max(1, floor(sr / 2000))
  local last = N // step - 4
  local two, jump, peak, top = {}, {}, 0, 0
  for b = 0, last do
    local v = e[(b + 4) * step] - e[b * step]
    two[b] = v
    if v > peak then
      peak = v
    end
  end
  -- what lies 50 dB below the hit is silence
  local quiet = peak * 1e-5
  local first, stop = max(4, lo // step), min(last, hi // step)
  for b = first, stop do
    local m = 0
    for i = max(0, b - 24), b - 4 do
      local v = two[i]
      if v > m then
        m = v
      end
    end
    local v = (two[b] + quiet) / (m + quiet)
    jump[b] = v
    if v > top then
      top = v
    end
  end
  if top > 4 then
    local want = max(4, top ^ 0.6)
    for b = first, stop do
      if jump[b] >= want and two[b] > peak * 0.003 then
        -- up to the top of this rise: all two milliseconds are inside the hit
        while jump[b + 1] and jump[b + 1] > jump[b] do
          b = b + 1
        end
        return sample(e, b, step), top
      end
    end
  end
  -- a slow one: the place that divides it best into a quiet and a loud part, as two different loudnesses
  local best, at = huge, lo
  lo, hi = max(lo, 9), min(hi, N - 8)
  local function try(i)
    local x = e[i - 1]
    local k = i - 1
    local v = k * log(x / k) + (N - k) * log((s - x) / (N - k))
    if v < best then
      best, at = v, i
    end
  end
  for i = lo, hi, 8 do
    try(i)
  end
  for i = max(lo, at - 7), min(hi, at + 7) do
    try(i)
  end
  return at, top
end

-- A second look at the start `at`, now at the samples as they are (e), in steps of half a
-- millisecond. Two things can be wrong with it:
-- A string that still rings is struck again: it begins with a low push, and only its next wave, up
-- to 25 ms later, has something high. So the push is looked for before it. The old note is made
-- of such pushes too: only one that is louder than all of the 30 ms before it counts, comes at
-- once, and is about as loud as what was found.
-- Or something small came first, a finger on the string, a hi-hat just before the snare: what
-- follows within 18 ms and is 12 dB louder than all before gives the place.
-- sudden: what start_of gave. Something as sudden as a stick (200 and more) is no second wave of a
-- string, so two strokes close together stay two.
-- hit: where the last hit is. What lies closer to it than 20 ms may not be taken, unless it is that
-- very push: then this is the same note, heard once more. Gives the start and how loud it is
local function again(e, at, sudden, hit, sr)
  local step = max(1, floor(sr / 2000))
  local last = #e // step - 4
  local i = at // step
  local two = {}
  for b = max(0, i - 128), min(last, i + 40) do
    two[b] = e[(b + 4) * step] - e[b * step]
  end
  local function most(a, b)
    local m = 1e-12
    for k = max(a, 0, i - 128), min(b, last, i + 40) do
      local v = two[k]
      if v > m then
        m = v
      end
    end
    return m
  end
  if sudden < 200 then
    local jump, top = {}, 2
    for b = max(8, i - 60), min(last, i - 6) do
      local v = two[b] / most(b - 60, b - 4)
      jump[b] = v
      if v > top then
        top = v
      end
    end
    local want = max(2, top ^ 0.6)
    for b = max(8, i - 60), min(last, i - 6) do
      if jump[b] >= want then
        while jump[b + 1] and jump[b + 1] > jump[b] do
          b = b + 1
        end
        local loud = most(b, b + 4)
        if loud > 0.7 * most(i, i + 16) and loud > 5 * most(b - 12, b - 4) then
          local far = b * step - hit
          if far > 40 * step then
            return sample(e, b, step), loud
          elseif abs(far) < 8 * step then
            return hit, loud
          end
        end
        break
      end
    end
  end
  local far, b1 = 16, nil
  for b = i + 9, min(last, i + 36) do
    local v = two[b] / most(b - 40, b - 4)
    if v > far then
      far, b1 = v, b
    end
  end
  if b1 then
    return sample(e, b1, step), most(b1, b1 + 16)
  end
  return at, most(i, i + 16)
end

-- listening
-- -------------------------------------------------------------------------------------------------------------
local windows = {}
-- a soft window for single samples (w = 1) or pairs (2). A full sine has the power 2 in its band
local function window(N, w)
  local key = N * w
  local f = windows[key]
  if f then
    return f
  end
  -- REAPER's transform of single samples gives twice as much as the one of pairs
  local size = 2 * (2 / w) ^ 0.5 * w / N
  f = r.new_array(N * w)
  for i = 0, N - 1 do
    local v = (0.5 - 0.5 * math.cos(2 * math.pi * (i + 0.5) / N)) * size
    for c = 1, w do
      f[i * w + c] = v
    end
  end
  windows[key] = f
  return f
end
-- the energy of n samples in t, summed up. Each is made of `thin` ones. differences: of the steps
-- from one to the next (what is high counts more), else of the samples as they are
local function energy(q, t, n, thin, differences)
  local w, right = q.w, q.w > 1 and q.right or 0
  local e, sum, last = { [0] = 0 }, 0, 0
  if differences then
    last = (t[1] + right * t[2]) * thin
  -- the middle
  else
    for i = 1, n * thin * w, 7 * w do
      last = last + t[i] + right * t[i + 1]
    end
    last = last / ((n * thin - 1) // 7 + 1) * thin
  end
  local k = 1 + w
  for i = 1, n do
    local y = t[k] + right * t[k + 1]
    k = k + w
    for _ = 2, thin do
      y = y + t[k] + right * t[k + 1]
      k = k + w
    end
    local d = y - last
    sum = sum + d * d + 1e-12
    e[i] = sum
    if differences then
      last = y
    end
  end
  return e
end

-- hears the frames a to b - 1 and gives their candidates. rest(): called often, comes back when there is time again
local function hear(q, a, b, rest)
  local N, hop, sr = q.N, q.hop, q.sr
  local w = q.w
  local win, f, buf = window(N, w), q.f, q.buf
  -- of each frame: its bands in dB above the floor, how much louder it is than what was before
  local L, S, most, out = {}, {}, {}, {}
  local first, last = max(0, a - WARM), min(q.frames - 1, b + 3)
  local margin = floor(MARGIN * sr)
  local place, got = 0, 0
  local edge = {}
  for k = 1, BANDS + 1 do
    edge[k] = min(EDGE[k], N // 2)
  end
  local off, size = 2 * edge[1] + 1, 2 * (edge[BANDS + 1] - edge[1])
  local nothing = {}
  for k = 1, BANDS do
    nothing[k] = 0
  end
  -- what the first frames of the file are compared with
  local before = nothing
  -- samples that are taken together for the search of the start
  local thin = max(1, floor(sr / 44100))
  local function candidate(j)
    local v = S[j]
    if not v or v < LEAST then
      return
    end
    for i = j - 3, j + 3 do
      local x = S[i]
      if x and (x > v or x == v and i < j) then
        return
      end
    end
    local s, l = 0, nil
    if j > 1 then
      -- the samples around: from 31 ms before the frame to 18 after. The start may lie between -18 and 12
      local c, ms = j * hop, sr / 1000
      local lo = max(1, c - floor(18 * ms))
      local from = max(1, lo - floor(13 * ms))
      local n = (min(q.samples, place + got, c + floor(18 * ms)) - from) // thin
      local function listen(from, n, thin, differences)
        local function get()
          return energy(
            q,
            buf.table((from - 1 - place) * w + 1, (n * thin + 1) * w + 1),
            n,
            thin,
            differences
          )
        end
        local e = get()
        if not (e[n] < ODD * ODD * 8 * thin * thin) then
          mend(q, got, rest)
          e = get()
        end
        return e
      end
      local first, stop = (lo - from) // thin + 1, (lo - from + floor(30 * ms)) // thin
      local at, sudden = start_of(listen(from, n, thin, true), first, stop, sr / thin)
      -- hardly to be seen in the differences: a drum under a cymbal is low. So the samples as they
      -- are
      if sudden < 8 then
        local at2, sudden2 = start_of(listen(from, n, thin), first, stop, sr / thin)
        if sudden2 > max(4, sudden) * 1.5 then
          at = at2
        end
      end
      s = from + (at - 1) * thin
      if v > 0.8 then -- not worth it for what only the highest sense brings
        local thin, last = 4 * thin, out[#out]
        local from = max(1, s - floor((sudden < 200 and 62 or 17) * ms))
        local n = (min(q.samples, place + got, s + floor(22 * ms)) - from) // thin
        local at2, loud = again(
          listen(from, n, thin),
          (s - from) // thin + 1,
          sudden,
          last and floor((last.s * sr - from) / thin + 1.5) or -huge,
          sr / thin
        )
        if abs(at2 - (s - from) // thin - 1) > 2 * ms // thin then
          s = from + (at2 - 1) * thin
        end
        l = DB * log(loud / (2 * ms / thin) / thin ^ 2) - around(q, c / sr)
      end
    end
    -- l: how loud it is, in dB against the loudest of the seconds around
    out[#out + 1] = { s = s / sr, v = v / (v + HALF), l = l }
  end
  for part = first, last, PART do
    local z = min(last, part + PART - 1)
    -- samples: from a margin before the first frame to a margin after the last
    place = max(0, part * hop - N // 2 - margin)
    got = read(q, place, min(q.samples, z * hop + N // 2 + margin) - place)
    rest()
    if got == 0 then
      break
    end
    -- true: the samples of this part were looked through for broken ones
    local whole = false
    local function bands(j)
      local p = j * hop - N // 2 - place
      if p >= 0 and p + N <= got then
        f.copy(buf, p * w + 1, N * w, 1)
      -- before the beginning of the file its first sample is held, behind its end the last one
      else
        local t = {}
        for i = 0, N - 1 do
          local k = max(0, min(got - 1, p + i)) * w
          for c = 1, w do
            t[i * w + c] = buf[k + c]
          end
        end
        f.copy(t, 1, N * w, 1)
      end
      f.multiply(win)
      if w == 1 then
        f.fft_real(N, true)
      else
        f.fft(N, true)
      end
      f.multiply(f)
      local t = f.table(off, size)
      local l, i, base = {}, 1, exp((around(q, j * hop / sr) - FLOOR) / DB)
      local s
      for k = 1, BANDS do
        -- of the wide bands every second or fourth step is enough
        local stop, by = i + 2 * (edge[k + 1] - edge[k]), k < 13 and 2 or k < 20 and 4 or 8
        s = 0
        for n = i, stop - 1, by do
          s = s + t[n] + t[n + 1]
        end
        i = stop
        l[k] = DB * log(1 + s * by / 2 / base)
      end
      -- a broken sample is in all bands, also in the highest, where music has little
      return l, s < 1 or whole
    end
    for j = part, z do
      local l, fine = bands(j)
      if not fine then -- the frames before have it at their soft end perhaps
        whole = true
        mend(q, got, rest)
        for i = part, j do
          l = bands(i)
          L[i] = l
          rest()
        end
      end
      L[j] = l
      rest()
    end
    if part == 0 then
      -- The file begins. With a sound: that is a hit. With the noise of a room, that is, something
      -- quiet that goes on like that: this noise is what was before
      local far, sum = min(z, 60), 0
      local l = {}
      for k = 1, BANDS do
        local m = 0
        for j = min(far, 20), far do
          m = m + L[j][k]
        end
        l[k] = m / (far - min(far, 20) + 1) + 3
        sum = sum + exp(l[k] / DB)
      end
      if far > 20 and DB * log(sum) < FLOOR - 20 then
        before = l
      end
    end
    for j = part, z do
      local now, s = L[j], 0
      -- the loudest of this frame and the three before; with these the loudest of 4 (upper bands)
      -- or 11 frames (lower ones), the newest of them two frames ago
      local one, two, three, four = L[j - 1] or before, L[j - 2] or before, L[j - 3] or before, {}
      most[j] = four
      for k = 1, BANDS do
        local m, x = now[k], one[k]
        if x > m then
          m = x
        end
        x = two[k]
        if x > m then
          m = x
        end
        x = three[k]
        if x > m then
          m = x
        end
        four[k] = m
      end
      local a, b, c = most[j - 2] or before, most[j - 6] or before, most[j - 9] or before
      for k = 1, LOW do
        local m, x = a[k], b[k]
        if x > m then
          m = x
        end
        x = c[k]
        if x > m then
          m = x
        end
        x = now[k]
        if x > m then
          s = s + x - m
        end
      end
      -- the three highest bands also for themselves: a hi-hat under a snare that still rings is
      -- only there
      local high = 0
      for k = LOW + 1, BANDS do
        local m, x = a[k], now[k]
        if x > m then
          s = s + x - m
          if k > BANDS - 3 then
            high = high + x - m
          end
        end
      end
      S[j] = max(s / BANDS, high * 0.1)
      if j % 16 == 0 then
        rest()
      end
    end
    for j = max(a, part - 3), min(z == last and z or z - 3, b - 1) do
      candidate(j)
      rest()
    end
    for j = part - PART, z - WARM do
      L[j], most[j] = nil, nil
    end
  end
  return out
end

-- the hits of all blocks in one list, two that turned out to be one place only once
local SAME = 0.012
local function gather(job)
  local o = {}
  for b = job.a, job.b do
    for _, h in ipairs(job.m.blocks[b] or {}) do
      if h.s >= job.from and h.s <= job.to then
        local p = o[#o]
        if p and h.s - p.s < SAME then
          p.v = max(p.v, h.v)
          p.l = p.l and h.l and max(p.l, h.l) or p.l or h.l
        else
          o[#o + 1] = { s = h.s, v = h.v, l = h.l }
        end
      end
    end
  end
  return o
end

local Job = {}
Job.__index = Job
local function work(job, rest)
  local m = job.m
  local q = job
  for b = job.a, job.b do
    if not m.blocks[b] then
      local h = hear(q, b * BLOCK, min(q.frames, (b + 1) * BLOCK), rest)
      m.blocks[b] = h
      m.count = m.count + #h
    end
    job.at = b + 1
    rest()
  end
end
local function finish(job)
  job.hits = gather(job)
  job.done = true
  job.progress = 1
  job.raw, job.buf, job.f, job.co = nil, nil, nil, nil
  clean()
end
local function fail(job, why)
  job.fault = why
  job.done = true
  job.hits = {}
  return true
end

-- source: a PCM_source. from, to: only this part of it (seconds), nil: all
function E.job(source, from, to)
  local job = setmetatable({ source = source, hits = {}, progress = 0, done = false }, Job)
  if not there(source) then
    fail(job, "The audio is not there any more")
    return job
  end
  local kind = r.GetMediaSourceType(source, "")
  local len, beats = r.GetMediaSourceLength(source)
  local sr = floor(r.GetMediaSourceSampleRate(source) + 0.5)
  local ch = r.GetMediaSourceNumChannels(source)
  if kind == "MIDI" or kind == "MIDIPOOL" or beats then
    fail(job, "This is not audio")
    return job
  end
  if sr <= 0 or len <= 0 or ch <= 0 then
    fail(job, "The file is missing or offline")
    return job
  end
  job.len, job.sr, job.ch = len, sr, ch
  job.samples = floor(len * sr + 0.5)
  local N = 1024
  while sr / N > 66 do
    N = N * 2
  end
  while sr / N < 33 and N > 64 do
    N = N // 2
  end
  job.N, job.hop = N, N // 4
  -- a frame that hangs over the end would hear the cut as a hit
  job.frames = max(1, (job.samples - N // 2) // job.hop + 1)
  local want = PART * job.hop + N + 2 * ceil(MARGIN * sr) + 8
  job.raw = r.new_array(max(want * ch * 2, 2000 * ch) + 8)
  job.w = min(ch, 2)
  job.buf = r.new_array(want * job.w + 8)
  job.f = r.new_array(N * job.w)
  job.loud, job.pair = {}, {}
  if
    (r.PCM_Source_GetPeaks(source, sr, 0, ch, min(64, job.samples), 0, job.raw) & 0xFFFFF) == 0
  then
    fail(job, "The file cannot be read")
    return job
  end
  job.name = name_here(source, len, ch)
  peaked[job.name] = nil
  peaks_there(source, job.name, 0)
  local key = name_of(source, len, sr, ch)
  local m = heard[key]
  if not m then
    m = { blocks = {}, count = 0 }
    heard[key] = m
  end
  job.m = m
  touch(m)
  job.from, job.to = max(0, from or 0), min(len, to or len)
  local fps = sr / job.hop
  job.a = max(0, floor((job.from - 0.05) * fps / BLOCK))
  job.b = min((job.frames - 1) // BLOCK, floor((job.to + 0.05) * fps / BLOCK))
  job.at = job.a
  local all = true
  for b = job.a, job.b do
    if not m.blocks[b] then
      all = false
      break
    end
  end
  if all then
    finish(job)
  end
  return job
end

function Job:step(seconds)
  if self.done then
    return true
  end
  if not there(self.source) then
    return fail(self, "The audio is not there any more")
  end
  local stop = r.time_precise() + (seconds or 0.008)
  if not self.co and not peaks_there(self.source, self.name, seconds or 0.008) then
    return false
  end
  if not self.co then
    self.co = coroutine.create(function()
      work(self, function()
        if r.time_precise() >= self.stop then
          coroutine.yield()
        end
      end)
    end)
  end
  self.stop = stop
  local ok, call = true, self.call
  repeat
    if call then
      ok, call = coroutine.resume(self.co, call())
    else
      ok, call = coroutine.resume(self.co)
    end
  until not call or not ok or r.time_precise() >= stop
  if not ok then
    self.done = true
    error(call, 0)
  end
  self.call = call
  if coroutine.status(self.co) == "dead" then
    finish(self)
    return true
  end
  self.progress = (self.at - self.a) / (self.b - self.a + 1)
  return false
end
-- what counts
-- ------------------------------------------------------------------------------------------------------------
-- the strength that a hit needs at a sense of 0 to 100
function E.limit(sense)
  sense = max(0, min(100, sense or 50))
  local x = 50 - sense
  -- 0: only what is as sudden as it gets. 100: 0.4 dB, the least that is a candidate
  local dB = 1.35 * exp(x > 0 and x * (0.0173 + 0.000733 * x) or x * 0.0243)
  return dB / (dB + HALF)
end
function E.pick(hits, sense)
  local o, v = {}, E.limit(sense)
  for _, h in ipairs(hits) do
    if h.v >= v then
      o[#o + 1] = h
    end
  end
  return o
end
-- the hits of several sources that sound together (drums with many microphones), their times
-- already on one time line. What lies closer than 12 ms is one hit, with the strength of the
-- strongest.
-- Its time comes from the first that is at most 12 dB quieter than the loudest of them, each as
-- loud as it is within its own microphone (l): what only leaks into one does not decide.
-- And like in a single source, something 12 dB quieter up to 18 ms before or after belongs to the loud one
local function loudness(h)
  return h.l or 25 * (h.v - 1)
end
function E.merge(lists)
  local all, o = {}, {}
  for _, l in ipairs(lists) do
    for _, h in ipairs(l) do
      all[#all + 1] = h
    end
  end
  table.sort(all, function(a, b)
    if a.s ~= b.s then
      return a.s < b.s
    end
    return loudness(a) > loudness(b)
  end)
  -- the first hit of this group, the one that gives the time so far
  local first, last
  for _, h in ipairs(all) do
    local p = o[#o]
    local gap = p and h.s - first.s or huge
    local more = p and loudness(h) - loudness(last)
    if gap < 0.012 or gap < 0.018 and abs(more) >= 12 then
      p.v = max(p.v, h.v)
      if more >= 12 then
        p.s, p.l, last = h.s, h.l, h
      end
    else
      o[#o + 1] = { s = h.s, v = h.v, l = h.l }
      first, last = h, h
    end
  end
  return o
end

-- the waveform
-- ----------------------------------------------------------------------------------------------------------
-- REAPER's own peaks are used where they are fine enough, else the samples. Until a file has some,
-- a wide view of it is empty.
-- the last pictures. Two seconds long, then a file that was written again is seen
local shown, SHOWN = {}, 12
-- broken samples: none for what is no number, as high as the window for what is too large
local function plain(t)
  for i = 1, #t do
    local v = t[i]
    if not (v > -ODD and v < ODD) then
      t[i] = v >= ODD and 1 or v <= -ODD and -1 or 0
    end
  end
end
local buffer -- one for all calls, it only grows
-- n columns between two times of the source: maxima, minima (of all channels, so nothing is lost
-- where they differ), and true when that is final, false while the peaks are not there yet.
-- The lists belong to the ear, do not change them
function E.wave(source, from, to, n)
  n = floor(n)
  local hi, lo = {}, {}
  for i = 1, n do
    hi[i], lo[i] = 0, 0
  end
  if n < 1 or not (to > from) or not there(source) then
    return hi, lo, true
  end
  local len, beats = r.GetMediaSourceLength(source)
  local sr, ch = r.GetMediaSourceSampleRate(source), r.GetMediaSourceNumChannels(source)
  if beats or sr <= 0 or ch <= 0 or len <= 0 then
    return hi, lo, true
  end
  local name = name_here(source, len, ch)
  local key = ("%s %.12g %.12g %d"):format(name, from, to, n)
  local now = r.time_precise()
  local old = shown[key]
  if old and now - old.time < 2 then
    return old.hi, old.lo, true
  end
  -- seconds of a column
  local wide = (to - from) / n
  local done = true
  local function get(rate, at, count)
    if not buffer or #buffer < count * ch * 2 then
      buffer = r.new_array(max(count * ch * 2, 16384))
    end
    return (r.PCM_Source_GetPeaks(source, rate, at, ch, count, 0, buffer) or 0) & 0xFFFFF
  end
  if wide * sr < 6 then
    -- close up: the samples themselves. Between two of them the line goes straight, and a column
    -- has all that the line passes in it
    local a = max(0, floor(from * sr) - 1)
    local count = ceil(to * sr) + 2 - a
    local got = count > 0 and a < len * sr and get(sr, a / sr, count) or 0
    if got > 0 then
      local t = buffer.table(1, got * ch)
      local step = wide * sr
      plain(t)
      for c = 1, ch do
        for i = 1, n do
          -- in samples from the first one that was read
          local x, y = from * sr + (i - 1) * step - a, from * sr + i * step - a
          if y > 0 and x < got - 1 or x >= 0 and x < got then
            x, y = max(0, x), min(got - 1, max(0, y))
            local k = floor(x)
            local l = floor(y)
            local p = t[k * ch + c]
            local q = t[min(got - 1, k + 1) * ch + c]
            local v = p + (q - p) * (x - k)
            local m, s = v, v
            for j = k + 1, l do
              local w = t[j * ch + c]
              if w > m then
                m = w
              elseif w < s then
                s = w
              end
            end
            p = t[l * ch + c]
            q = t[min(got - 1, l + 1) * ch + c]
            v = p + (q - p) * (y - l)
            if v > m then
              m = v
            elseif v < s then
              s = v
            end
            if c == 1 or m > hi[i] then
              hi[i] = m
            end
            if c == 1 or s < lo[i] then
              lo[i] = s
            end
          end
        end
      end
    end
  else
    -- first column that lies in the source, and how many do. Where the source begins inside a
    -- column, the columns are moved by up to half of one: else its first hit would be lost
    local a = max(0, floor(-from / wide + 0.5))
    local at = max(0, from + a * wide)
    local count = min(n - a, ceil((len - at) / wide - 1e-9))
    if count > 0 then
      -- so many a second REAPER takes from the samples at once
      local fine = 1 / wide >= 500
      done = fine or peaks_there(source, name, 0.003)
      local got = done and get(1 / wide, at, count) or 0
      if got > 0 then
        local t = buffer.table(1, count * ch * 2)
        local z = count * ch
        plain(t)
        for c = 1, ch do
          for i = 1, got do
            local k = (i - 1) * ch + c
            local m, s = t[k], t[z + k]
            if c == 1 or m > hi[a + i] then
              hi[a + i] = m
            end
            if c == 1 or s < lo[a + i] then
              lo[a + i] = s
            end
          end
        end
      end
    end
  end
  if done then
    shown[key] = { hi = hi, lo = lo, time = now }
    local k, count = nil, 0
    for q, v in pairs(shown) do
      count = count + 1
      if not k or v.time < shown[k].time then
        k = q
      end
    end
    if count > SHOWN then
      shown[k] = nil
    end
  end
  return hi, lo, done
end
return E
