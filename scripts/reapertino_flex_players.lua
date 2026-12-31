-- Microphones of one take, or several players? A part of the Flex engine
-- (reapertino_flex_engine.lua). All numbers here are measured, see rule 13 in
-- docs/development/flex.md.
--
-- The regions look the same, so first the hits decide: what several microphones hear of one player
-- comes with always the same lag, to a millisecond or so. Two players are together by 10 ms at one
-- time and by -5 at the next, however well they play. But the limbs of a drummer are not together
-- either, and where the kick microphone hears mostly the kick and the overhead mostly the cymbals,
-- a kit looks like two players. So when the hits say "two players", the sound is asked: whoever
-- hears the same sound must move together, because then it breaks the phase to move apart.
--
-- Wrongly together only means that they get one time map. Wrongly apart breaks the phase, and nobody
-- sees why. So it must be clear, and one microphone that agrees with one other of the group is
-- enough (kick with overhead, overhead with snare). And even then one of the two must be something
-- that is surely no drum.
--
-- Comparing recordings takes time. So this runs as a coroutine that stops when its time is up
-- (`pause`). REAPER fills no reaper.array for a call out of a coroutine: the coroutine hands such
-- calls out, see `players.find`.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local members = part("member")
local sets = part("sets")
local hit_weight = part("memory").hit_weight
local short = part("memory").short
local players = {}
local floor, ceil, max, min, abs, sqrt =
  math.floor, math.ceil, math.max, math.min, math.abs, math.sqrt
local huge = math.huge

-- ---------------- Settings ----------------
-- the lag between common hits
local LAG = {
  near = 0.025, -- seconds: how far apart the same hit may be in two regions
  same = 0.003, -- seconds: how much the lag of one take may vary
  least = 12, -- common hits: with fewer nobody can tell
}

-- does one recording hear the other? See players.bleed
local BLEED = {
  rate = 8000,
  window = 8192, -- samples, about 1 s
  least = 5, -- windows
  most = 20,
  early = 8, -- after so many a clear answer is enough
  lowest = 60, -- Hz
  highest = 3500,
  near = 0.025, -- seconds: the lag of two microphones
  room = 0.05, -- that of one far away in the room
  far = 0.45, -- up to here the noise of the correlation is measured
  clear = 7.5, -- so many times the noise
}

-- does it hold its notes? See players.held
local HELD = {
  rate = 8000,
  warm_up = 160, -- samples before the hit, for the filters
  length = 1280, -- samples behind it, 160 ms
  lowest = 150, -- Hz
  highest = 1500,
  room = 0.165, -- seconds without another hit behind it
  least = 12, -- hits
  most = 48,
  limit = -5, -- dB
  own = 0.02, -- of the energy of the loudest hit: softer ones are hits of another drum
}

-- does it play notes? See plays_notes
local NOTES = {
  size = 2048, -- of the spectrum
  from = 320, -- samples: 20 ms after the hit
  to = 1280, -- 140 ms after it
  lines = 8, -- the strongest ones
  half_width = 3, -- of a line
  bend = 0.3,
  tone = 0.48, -- so much of the spectrum the strongest lines hold
  same = 0.7, -- so much two hits of the same note agree
  others = 0.25, -- so many hits play another note than the most frequent one
}

-- so many recordings are compared at most: between two groups, and in one question
local MOST_COMPARED_PER_PAIR, MOST_COMPARED = 4, 100
local MOST_REMEMBERED = 2000 -- answers about recordings

-- the lowest 20 bits of what PCM_Source_GetPeaks returns: how many peaks it gave
local COUNT_BITS = 0xFFFFF

-- What was found out about recordings: how two of them hear each other does not change.
-- [names of two] = 1, 0 or -1, and [name] = {held, plays}
local bleed_known, bleed_count = {}, 0
local held_known, held_count = {}, 0

function players.forget_recordings()
  bleed_known, held_known = {}, {}
end

local function recording_name(member)
  local file = r.GetMediaSourceFileName(member.src, "")
  return table.concat({
    file ~= "" and file or tostring(member.src),
    short(member.source_length),
    maps.channels_text(member.channels),
  }, ":")
end

-- brings peaks of a member into `buffer`; true when all of them came. pause: makes the call
local function read_peaks(member, rate, start, channels, count, buffer, pause)
  local got = pause(function()
    return r.PCM_Source_GetPeaks(member.src, rate, start, channels, count, 0, buffer)
  end)
  return (got or 0) & COUNT_BITS >= count
end

-- the channels of a member that are looked at, two at the most, and how many the file has up to there
local function channels_of(member)
  local picked = member.channels
  if not picked then
    picked = r.GetMediaSourceNumChannels(member.src) > 1 and { 1, 2 } or { 1 }
  end
  return picked, picked[#picked] or 0
end

-- brings peaks of these channels into a list: first all the highest samples, then all the lowest
-- ones, and the channels alternate. nil when not all of them came
local function read_channels(member, rate, start, count, pause)
  local picked, channels = channels_of(member)
  if channels == 0 then
    return nil
  end
  local buffer = r.new_array(count * channels * 2)
  if not read_peaks(member, rate, start, channels, count, buffer, pause) then
    return nil
  end
  if #picked == channels then
    return buffer
  end
  local all, values = buffer.table(), {}
  for i = 0, 2 * count - 1 do
    for _, channel in ipairs(picked) do
      values[#values + 1] = all[i * channels + channel]
    end
  end
  return r.new_array(values)
end

-- a soft window: the weight of number i of `count`, from 0 on
local function soft(i, count)
  return 0.5 - 0.5 * math.cos(2 * math.pi * i / count)
end

-- ---------------- The lag between their hits ----------------
-- 1 one take, -1 two players, 0 hard to say; and how many common hits it knows it from
function players.lag(hits_a, hits_b)
  if #hits_a > #hits_b then
    hits_a, hits_b = hits_b, hits_a
  end
  local lags, k = {}, 1
  for _, hit in ipairs(hits_a) do
    while hits_b[k + 1] and abs(hits_b[k + 1].t - hit.t) <= abs(hits_b[k].t - hit.t) do
      k = k + 1
    end
    if hits_b[k] and abs(hits_b[k].t - hit.t) < LAG.near then
      lags[#lags + 1] = hit.t - hits_b[k].t
    end
  end
  local count = #lags
  if count < LAG.least then
    return 0, count
  end
  -- so many have the usual lag. Of one take 38 % and more, of players 20 to 33 %
  table.sort(lags)
  local most, first = 0, 1
  for i = 1, count do
    while lags[i] - lags[first] > LAG.same do
      first = first + 1
    end
    most = max(most, i - first + 1)
  end
  local share = most / count
  if share > 0.27 + 1.15 / sqrt(count) then
    return 1, count
  elseif share < 0.28 then
    return -1, count
  end
  return 0, count
end

-- ---------------- Does one hear the other? ----------------
-- The places where both have loud hits, the loudest first: times at which a window begins
local function loud_places(hits_a, hits_b, first, last, length)
  if #hits_a == 0 or #hits_b == 0 then
    return {}
  end
  local function loudness(hits, time)
    local sum = 0
    for _, hit in ipairs(hits) do
      if hit.t >= time and hit.t < time + length - 0.1 then
        sum = sum + 10 ^ (hit_weight(hit) * 2.5)
      end
    end
    return sum
  end
  local places = {}
  for time = max(first, min(hits_a[1].t, hits_b[1].t) - 0.05), last - length, length / 2 do
    places[#places + 1] = { time = time, loud = loudness(hits_a, time) * loudness(hits_b, time) }
  end
  table.sort(places, function(a, b)
    if a.loud ~= b.loud then
      return a.loud > b.loud
    end
    return a.time < b.time
  end)
  return places
end

-- soft windows, by the number of channels
local function soft_window(windows, channels)
  if not windows[channels] then
    local size = BLEED.window * channels * 2
    local values = {}
    for i = 0, size - 1 do
      values[i + 1] = soft(i // channels % BLEED.window + 0.5, BLEED.window)
    end
    windows[channels] = r.new_array(size)
    windows[channels].copy(values)
  end
  return windows[channels]
end

-- The spectrum of a member from a time on, up to line `last_line`, or nil. REAPER gives the highest
-- sample of each eight thousandth of a second, then all the lowest ones; two channels alternate.
-- Nothing has to be added up in Lua: of two halves one behind the other every second line of the
-- spectrum is that of their sum, and two channels that alternate are one signal of twice the rate
local function spectrum(member, time, last_line, windows, pause)
  local count, length = BLEED.window, BLEED.window / BLEED.rate
  local from, to = members.source_at(member, time), members.source_at(member, time + length)
  if member.loop and member.source_length > 0 then
    local round = floor(from / member.source_length) * member.source_length
    from, to = from - round, to - round
  end
  if to <= from or from < 0 or to > member.source_length then
    return nil
  end
  local buffer = read_channels(member, count / (to - from), from, count, pause)
  if not buffer then
    return nil
  end
  local size = #buffer
  buffer.multiply(soft_window(windows, size // (2 * count)))
  buffer.fft_real(size, true)
  return buffer.table(1, 4 * last_line + 2)
end

-- adds the phase between two spectra to `sum`, each line with the same weight. False when both are
-- silent
local function add_phases(sum, spectrum_a, spectrum_b, first_line, last_line)
  local any = false
  for line = first_line, last_line do
    local k, j = 2 * line + 1, 4 * line + 1
    local a, b, c, d = spectrum_a[j], spectrum_a[j + 1], spectrum_b[j], spectrum_b[j + 1]
    local real, imaginary = a * c + b * d, b * c - a * d
    local size = sqrt(real * real + imaginary * imaginary)
    if size > 1e-12 then
      sum[k], sum[k + 1] = sum[k] + real / size, sum[k + 1] + imaginary / size
      any = true
    end
  end
  return any
end

-- how high the peak of a lag that microphones can have stands over the rest
local function peak_height(sum)
  local count = BLEED.window
  local correlation = r.new_array(count)
  correlation.copy(sum)
  correlation.ifft_real(count, true)
  local values = correlation.table()
  local near, room, far =
    floor(BLEED.near * BLEED.rate), floor(BLEED.room * BLEED.rate), floor(BLEED.far * BLEED.rate)
  local near_peak, room_peak, noise, noise_count = 0, 0, 0, 0
  for lag = -far, far do
    local v = abs(values[lag % count + 1])
    if abs(lag) <= near then
      near_peak = max(near_peak, v)
    elseif abs(lag) <= room then
      room_peak = max(room_peak, v)
    else
      noise = noise + v * v
      noise_count = noise_count + 1
    end
  end
  if noise <= 0 then
    return 0
  end
  noise = sqrt(noise / noise_count)
  -- the more lags are looked at, the more there is by chance: so the room counts less
  return max(near_peak / noise, room_peak / noise - 4)
end

local function hits_between(hits, first, last)
  local inside = {}
  for _, hit in ipairs(hits) do
    if hit.t >= first and hit.t < last then
      inside[#inside + 1] = hit
    end
  end
  return inside
end

-- Do two regions hear the same sound? Then every wave of it is in both, with one lag, and the
-- phases of all frequencies agree on that lag: a peak in the correlation of the phases, however soft
-- the one is in the other. Both are listened to where both have loud hits.
-- 1 yes, -1 no, 0 cannot be told: too short, silent, no file. It takes some hundredths of a second
function players.bleed(member_a, member_b, hits_a, hits_b, pause)
  local distance = members.source_at(member_a, member_a.pos) / member_a.rate
    - members.source_at(member_b, member_a.pos) / member_b.rate
  local key = ("%s|%s|%.3f"):format(recording_name(member_a), recording_name(member_b), distance)
  if bleed_known[key] then
    return bleed_known[key]
  end
  local first = max(member_a.pos, member_b.pos)
  local last = min(member_a.pos + member_a.len, member_b.pos + member_b.len)
  local length = BLEED.window / BLEED.rate
  local places = loud_places(
    hits_between(hits_a, first, last),
    hits_between(hits_b, first, last),
    first,
    last,
    length
  )

  local first_line, last_line = ceil(BLEED.lowest * length), floor(BLEED.highest * length)
  local sum, windows, compared = {}, {}, 0
  for i = 1, BLEED.window do
    sum[i] = 0
  end
  for i, place in ipairs(places) do
    if compared == BLEED.most or i > 2 * BLEED.most then
      break
    elseif compared == BLEED.early then
      local height = peak_height(sum)
      if height < 5 or height > 14 then
        break
      end
    end
    local spectrum_a = spectrum(member_a, place.time, last_line, windows, pause)
    local spectrum_b = spectrum(member_b, place.time, last_line, windows, pause)
    if spectrum_a and spectrum_b then
      if add_phases(sum, spectrum_a, spectrum_b, first_line, last_line) then
        compared = compared + 1
      end
    end
    pause()
  end

  local answer = 0
  if compared >= BLEED.least then
    -- the more there is to hear, the higher a real one stands out
    answer = peak_height(sum) >= BLEED.clear + compared * 0.1 and 1 or -1
  end
  if bleed_count > MOST_REMEMBERED then
    bleed_known, bleed_count = {}, 0
  end
  bleed_known[key] = answer
  bleed_count = bleed_count + 1
  pause()
  return answer
end

-- ---------------- Does it play notes? ----------------
-- the strongest lines of a spectrum, as {[line] = strength}, with the sum of the squares 1. Second
-- value: how much of the spectrum they hold. Changes the spectrum
local function strongest_lines(levels, first_line, last_line)
  local total = 1e-30
  for k = first_line, last_line do
    total = total + levels[k]
  end
  local lines, held, power = {}, 0, 1e-30
  for _ = 1, NOTES.lines do
    local top = first_line
    for k = first_line, last_line do
      if levels[k] > levels[top] then
        top = k
      end
    end
    for k = max(first_line, top - NOTES.half_width), min(last_line, top + NOTES.half_width) do
      local v = levels[k]
      if v > 0 then
        lines[k] = v
        held = held + v
        power = power + v * v
        levels[k] = 0
      end
    end
  end
  for k, v in pairs(lines) do
    lines[k] = v / sqrt(power)
  end
  return lines, held / total
end

-- how often the most frequent note comes. Two hits are the same note when their lines agree
local function count_same_note(hits_lines)
  local notes, most = {}, 0
  for _, lines in ipairs(hits_lines) do
    local best, agreement = nil, NOTES.same
    for _, note in ipairs(notes) do
      local v = 0
      for k, strength in pairs(lines) do
        v = v + strength * (note.lines[k] or 0)
      end
      if v >= agreement then
        best, agreement = note, v
      end
    end
    if not best then
      best = { lines = lines, count = 0 }
      notes[#notes + 1] = best
    end
    best.count = best.count + 1
    most = max(most, best.count)
  end
  return most
end

-- sounds: the samples of each hit, in the band of HELD, looked at from 20 to 140 ms after it.
-- A tone is a few lines in the spectrum: the 8 strongest ones hold half of it even when the loud
-- ones are bent down (NOTES.bend), or else a dark room would look like one too. The quarter of the
-- hits with the least tone counts: .51 and more for a bass, keys and strings, .45 at the most for a
-- bus of crushed toms, .35 for a crushed room, kit or snare.
-- And a player plays other notes: up to 6 % of the hits of an 808 are another note than the most
-- frequent one, 42 % and more of all players
local function plays_notes(sounds, pause)
  local size, count = NOTES.size, NOTES.to - NOTES.from
  local buffer, line_width = r.new_array(size), HELD.rate / size
  local first_line, last_line = floor(HELD.lowest / line_width), ceil(HELD.highest / line_width)
  local window, samples = {}, {}
  for i = 1, count do
    window[i] = soft(i, count + 1)
  end
  for i = 1, size do
    samples[i] = 0
  end
  local shares, hits_lines = {}, {}
  for h, sound in ipairs(sounds) do
    for i = 1, count do
      samples[i] = sound[NOTES.from + i] * window[i]
    end
    buffer.copy(samples)
    buffer.fft_real(size, true)
    local values, levels = buffer.table(1, 2 * last_line + 2), {}
    for k = first_line, last_line do
      levels[k] = (values[2 * k + 1] ^ 2 + values[2 * k + 2] ^ 2) ^ NOTES.bend
    end
    hits_lines[h], shares[h] = strongest_lines(levels, first_line, last_line)
    pause()
  end
  table.sort(shares)
  if shares[(#shares + 3) // 4] < NOTES.tone then
    return false
  end
  local most = count_same_note(hits_lines)
  pause()
  return #hits_lines - most >= NOTES.others * #hits_lines
end

-- ---------------- Does it hold its notes? ----------------
-- the numbers of a filter of 12 dB for each octave. kind: "low" lets what is below pass, "high" what
-- is above
local function filter(kind, frequency)
  local w = 2 * math.pi * frequency / HELD.rate
  local cosine, a = math.cos(w), math.sin(w) / math.sqrt(2)
  local b, sign = (1 + cosine) / 2, -2
  if kind == "low" then
    b, sign = (1 - cosine) / 2, 2
  end
  return {
    b / (1 + a),
    sign * b / (1 + a),
    b / (1 + a),
    -2 * cosine / (1 + a),
    (1 - a) / (1 + a),
  }
end

-- two of each, so it is a steep one
local BAND = {
  filter("high", HELD.lowest),
  filter("high", HELD.lowest),
  filter("low", HELD.highest),
  filter("low", HELD.highest),
}

local function run_filter(numbers, samples)
  local b0, b1, b2, a1, a2 = table.unpack(numbers)
  local x1, x2, y1, y2 = 0, 0, 0, 0
  for i = 1, #samples do
    local v = samples[i]
    local out = b0 * v + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
    x1, x2, y1, y2 = v, x1, out, y1
    samples[i] = out
  end
end

-- the loud hits that have room behind them
local function free_hits(hits)
  local loud, free = {}, {}
  for _, hit in ipairs(hits) do
    if hit_weight(hit) > 0.5 then
      loud[#loud + 1] = hit
    end
  end
  for i, hit in ipairs(loud) do
    if not loud[i + 1] or loud[i + 1].t - hit.t >= HELD.room then
      free[#free + 1] = hit
    end
  end
  return free
end

-- The sound at a time in the source, in the band of HELD: {samples, attack, rest}, the energies of
-- the first 40 ms and of 80 to 160 ms after it. nil when it is silent or cannot be read
local function sound_of_hit(member, source, pause)
  local count, warm_up = HELD.warm_up + HELD.length, HELD.warm_up
  if source <= warm_up / HELD.rate then
    return nil
  end
  local start = source - warm_up / HELD.rate
  local buffer = read_channels(member, HELD.rate, start, count, pause)
  if not buffer then
    return nil
  end
  local channels = #buffer // (2 * count)
  -- the highest and the lowest samples of all channels, added up
  local values, samples = buffer.table(), {}
  for i = 1, count do
    local sum = 0
    for c = 1, channels do
      local at = (i - 1) * channels + c
      sum = sum + values[at] + values[count * channels + at]
    end
    samples[i] = sum
  end
  for _, numbers in ipairs(BAND) do
    run_filter(numbers, samples)
  end
  local function energy(from_ms, to_ms)
    local per_ms, sum = HELD.rate // 1000, 0
    for i = warm_up + from_ms * per_ms + 1, warm_up + to_ms * per_ms do
      sum = sum + samples[i] * samples[i]
    end
    return sum / (to_ms - from_ms)
  end
  local attack, rest = energy(0, 40), energy(80, 160)
  if attack > 1e-12 and rest - rest == 0 then
    return { samples = samples, attack = attack, rest = rest }
  end
end

-- Is this something that holds its notes, like a bass, keys or strings? A drum is hit and dies away,
-- in every microphone of a kit and whatever cymbals ring in it: 80 to 160 ms after the hit most of
-- it is gone between 150 and 1500 Hz. What counts is the quarter of the loud hits that dies away
-- most: a kit where only toms or crashes ring is none of these. true, false, or nil when there are
-- too few hits to tell.
-- The second answer says more: this is surely no drum, somebody plays notes. A long 808 kick and the
-- microphone of a room behind a hard compressor ring on just as well. But what rings in a room is
-- noise and no tone, and an 808 plays the same note again and again. So a player needs both, a tone
-- in what rings and other notes from hit to hit
function players.held(member, hits, pause)
  local free = free_hits(hits)
  if #free < HELD.least then
    return nil
  end
  local key = ("%s|%d|%.4f|%.4f"):format(
    recording_name(member),
    #free,
    members.source_at(member, free[1].t),
    members.source_at(member, free[#free].t)
  )
  local known = held_known[key]
  if known then
    return known.held, known.plays
  end

  local sounds, loudest = {}, 0
  local count = min(#free, HELD.most)
  for k = 0, count - 1 do
    local hit = free[floor(k * #free / count) + 1]
    local source = members.source_at(member, hit.t)
    if member.loop and member.source_length > 0 then
      source = source % member.source_length
    end
    local sound = sound_of_hit(member, source, pause)
    if sound then
      sounds[#sounds + 1] = sound
      loudest = max(loudest, sound.attack)
    end
    pause()
  end

  local decays, own = {}, {}
  for _, sound in ipairs(sounds) do
    if sound.attack > loudest * HELD.own then
      decays[#decays + 1] = 10 * math.log(max(sound.rest, 1e-15) / sound.attack, 10)
      own[#own + 1] = sound.samples
    end
  end
  if #decays < HELD.least then
    return nil
  end
  table.sort(decays)
  local answer = { held = decays[(#decays + 3) // 4] > HELD.limit }
  answer.plays = answer.held and plays_notes(own, pause)
  if held_count > MOST_REMEMBERED then
    held_known, held_count = {}, 0
  end
  held_known[key] = answer
  held_count = held_count + 1
  return answer.held, answer.plays
end

-- ---------------- Sorting a set ----------------
-- How surely two regions are one take
local USER_SAYS <const> = 3
local WAS_ONE <const> = 2 -- flexed together, or one group in REAPER
local SOUNDS_LIKE_ONE <const> = 1 -- the hits or the sound say so
local UNKNOWN <const> = 0
local LOOKS_LIKE_TWO <const> = -1 -- the hits say so
local NEVER <const> = -3 -- the user says so, or they were flexed apart

-- The questions about the regions of one set. Each is answered at most once
local Sorting = {}
Sorting.__index = Sorting

-- hits: a list for each region. job: {deadline, progress}, see players.find. read: F.read
local function new_sorting(set, hits, job, read)
  local self =
    setmetatable({ set = set, hits = hits, job = job, read = read, compared = 0 }, Sorting)
  self.pause = function(call)
    if call then
      return coroutine.yield(call)
    end
    while r.time_precise() > job.deadline do
      coroutine.yield(false)
    end
  end
  self.regions = {}
  for i, item in ipairs(set) do
    self.regions[i] = sets.region(item, i)
    self.regions[i].group = r.GetMediaItemInfo_Value(item, "I_GROUPID")
  end
  sets.find_kin(self.regions)
  self:start_pairs()
  return self
end

-- For each pair of regions i < j: sure (see above), common (hits it is known from), overlap (they
-- sound together), hits_asked, sound_asked, sound (the answer of players.bleed)
function Sorting:start_pairs()
  local pairs_ = {}
  for i = 1, #self.regions do
    pairs_[i] = {}
    for j = i + 1, #self.regions do
      local a, b = self.regions[i], self.regions[j]
      local pair = { sure = UNKNOWN, common = 0, overlap = sets.sound_together(a, b) }
      local wanted = sets.wanted_together(a, b)
      if wanted ~= nil then
        pair.sure = wanted and USER_SAYS or NEVER
      elseif a.kin and b.kin then
        -- flexed apart: put together, the work of the hand on one of them would be lost
        pair.sure = a.kin == b.kin and WAS_ONE or NEVER
      elseif a.group ~= 0 and a.group == b.group then
        pair.sure = WAS_ONE
      end
      pairs_[i][j] = pair
    end
  end
  self.pairs = pairs_
end

function Sorting:pair(i, j)
  return self.pairs[min(i, j)][max(i, j)]
end

-- the same, when the hits were asked as well
function Sorting:pair_by_hits(i, j)
  local pair = self:pair(i, j)
  if pair.sure == UNKNOWN and not pair.hits_asked and pair.overlap then
    pair.sure, pair.common = players.lag(self.hits[min(i, j)] or {}, self.hits[max(i, j)] or {})
    pair.hits_asked = true
    self.pause()
  end
  return pair
end

-- the member of a region, as the engine reads it
function Sorting:member(i)
  if not self.members then
    self.members = {}
    local doc = self.read(self.set)
    for _, member in ipairs(doc and doc.members or {}) do
      self.members[member.it] = member
    end
  end
  return self.members[self.set[i]]
end

-- is this region surely no drum?
function Sorting:is_player(i)
  local region = self.regions[i]
  if region.plays == nil then
    region.plays = false
    local member = self:member(i)
    if member then
      local _, plays = players.held(member, self.hits[i] or {}, self.pause)
      region.plays = plays or false
    end
  end
  return region.plays
end

-- 1: one of the two hears the other, -1: not, 0: cannot be told
function Sorting:compare_sound(i, j)
  local pair = self:pair(i, j)
  if pair.sure == LOOKS_LIKE_TWO and not pair.sound_asked then
    i, j = min(i, j), max(i, j)
    local a, b = self:member(i), self:member(j)
    pair.sound_asked = true
    self.compared = self.compared + 1
    pair.sound = 0
    if a and b and self.compared <= MOST_COMPARED then
      pair.sound = players.bleed(a, b, self.hits[i], self.hits[j], self.pause)
    end
    if pair.sound > 0 then
      pair.sure = SOUNDS_LIKE_ONE
    end
  end
  return pair.sure > 0 and 1 or pair.sound
end

-- groups are put together in three turns, each knows more
local BY_CERTAINTY <const> = 1
local BY_HITS <const> = 2
local BY_SOUND <const> = 3

-- Compares the pairs that look like two players (`open`), the ones with the most common hits first.
-- True when one hears the other. Second value: something says that they are two
function Sorting:compare_pairs(open, strict)
  table.sort(open, function(a, b)
    if a.common ~= b.common then
      return a.common > b.common
    end
    if a.i ~= b.i then
      return a.i < b.i
    end
    return a.j < b.j
  end)
  local two = false
  for k = 1, min(MOST_COMPARED_PER_PAIR, #open) do
    local i, j = open[k].i, open[k].j
    if strict or self:is_player(i) or self:is_player(j) then
      local answer = self:compare_sound(i, j)
      if answer > 0 then
        return true
      end
      two = two or answer < 0 or strict
    end
  end
  return false, two
end

-- how surely two groups are one, more is surer: nil = they are not, or not in this turn yet
function Sorting:sureness(group_a, group_b, turn, strict)
  local best, common, open = 0, 0, {}
  for _, i in ipairs(group_a) do
    for _, j in ipairs(group_b) do
      local pair = turn == BY_CERTAINTY and self:pair(i, j) or self:pair_by_hits(i, j)
      if pair.sure == NEVER then
        return nil
      end
      best = max(best, pair.sure)
      common = common + pair.common
      if pair.sure == LOOKS_LIKE_TWO then
        open[#open + 1] = { i = i, j = j, common = pair.common }
      end
    end
  end
  if best > 0 then
    return best * 1e6 + common
  elseif turn < BY_SOUND then
    return nil
  end
  local one, two = self:compare_pairs(open, strict)
  if one then
    return 1e6
  end
  return not two and common or nil
end

-- Puts together what belongs together, the surest first. Until the last turn only what is clearly
-- one is put together. Gives a list of groups, each a list of the numbers of regions.
-- strict: nothing but the hits and the sound says that they are players. Or else, and that is what
-- Flex does by itself, one of the two must be something that no drum is: held notes, and not always
-- the same
function Sorting:sort(numbers, strict)
  local groups = {}
  for k, i in ipairs(numbers) do
    groups[k] = { i }
  end
  local known = {} -- [two groups and the turn] = the answer of `sureness`, or false
  local function sureness(a, b, turn)
    local key = table.concat(a, ",") .. "|" .. table.concat(b, ",") .. "|" .. turn
    if known[key] == nil then
      known[key] = self:sureness(a, b, turn, strict) or false
      self.job.progress = 1 - 1 / (1 + self.compared / #self.set)
    end
    return known[key]
  end
  for turn = BY_CERTAINTY, BY_SOUND do
    while #groups > 1 do
      local surest, a, b = nil, nil, nil
      for i = 1, #groups do
        self.pause()
        for j = i + 1, #groups do
          local v = sureness(groups[i], groups[j], turn)
          if v and (not surest or v > surest) then
            surest, a, b = v, i, j
          end
        end
      end
      if not surest then
        break
      end
      for _, i in ipairs(groups[b]) do
        table.insert(groups[a], i)
      end
      table.sort(groups[a])
      table.remove(groups, b)
    end
  end
  table.sort(groups, function(a, b)
    return a[1] < b[1]
  end)
  return groups
end

-- a set of its own for some regions of the set
function Sorting:subset(numbers)
  local set = self.set
  local new = { added = {}, frozen = false, whole = set }
  for _, i in ipairs(numbers) do
    new[#new + 1] = set[i]
    for _, item in ipairs(set.added) do
      if item == set[i] then
        new.added[#new.added + 1] = item
      end
    end
    if self.regions[i].kin and self.regions[i].kin == set.kin then
      new.frozen = set.frozen
    end
  end
  return new
end

-- the sets of a set, one for each player. maybe: a list of sets, when it could be several players as
-- well
function Sorting:run()
  local all = {}
  for i = 1, #self.set do
    all[i] = i
  end
  local groups, found = self:sort(all, false), {}
  for k, group in ipairs(groups) do
    found[k] = #groups == 1 and self.set or self:subset(group)
    found[k].maybe = nil
    local doubtful = self:sort(group, true)
    if #doubtful > 1 then
      found[k].maybe = {}
      for i, one in ipairs(doubtful) do
        found[k].maybe[i] = self:subset(one)
      end
    end
  end
  return found
end

-- ---------------- The question ----------------
local last_answer -- {stamp, sets}
local open_job -- {stamp, run, deadline, progress}: one whose time was up

-- after somebody changed something without an undo step yet
function players.forget()
  last_answer = nil
end

-- set: one of sets.find. hits: for each of its regions what F.hits gives, in the order of the set.
-- Gives a list of sets, each like one of sets.find; {set} itself when all is one take. First comes
-- what is certain: what the user said, what was flexed together or apart, one group of REAPER. Flex
-- never tears a kit apart by itself: it takes regions for players only when one of them is surely no
-- drum. Where it only looks like it, they stay together, and `maybe` says so: a list of the sets it
-- could be, for F.apart, when the user wants it.
-- While nothing changed it is the very same list again.
-- With seconds it works about that long, and gives nil and how far it is (0 to 1) when that was not
-- enough: ask again with the same set and hits, it goes on where it was. Without seconds it stays
-- until it knows. read: F.read
function players.find(set, hits, seconds, read)
  local stamp = { set, r.GetProjectStateChangeCount(0) }
  for _, list in ipairs(hits) do
    stamp[#stamp + 1] = #list
    stamp[#stamp + 1] = list[1] and list[1].t or 0
    stamp[#stamp + 1] = list[#list] and list[#list].t or 0
  end
  if last_answer and sets.same_values(stamp, last_answer.stamp) then
    return last_answer.sets
  end
  local deadline = seconds and r.time_precise() + seconds or huge
  local job = open_job
  if not job or not sets.same_values(stamp, job.stamp) then
    job = { stamp = stamp, progress = 0 }
    job.run = coroutine.wrap(function()
      return true, new_sorting(set, hits, job, read):run()
    end)
  end
  open_job = nil
  job.deadline = deadline
  -- it gives a call that it wants to have made, false when its time is up, or true and the answer
  local done, answer = job.run()
  while type(done) == "function" do
    done, answer = job.run(done())
  end
  if not done then
    open_job = job
    return nil, job.progress
  end
  last_answer = { stamp = stamp, sets = answer }
  return answer
end

return players
