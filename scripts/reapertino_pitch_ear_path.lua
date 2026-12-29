-- The best path through the candidates of all frames, and what is remembered of it. A part of
-- reapertino_pitch_ear.lua.
--
-- It is the path that is worth most (Viterbi): each frame counts by how like itself the sound is, 0 to 1,
-- and what the path does from frame to frame costs something in the same measure.
local part = ...
local floor, max, min, abs, log, huge =
  math.floor, math.max, math.min, math.abs, math.log, math.huge
local units, sound, frames = part("units"), part("sound"), part("frames")
local path = {}

local FRAME, BLOCK, SEEN, DECIBEL = units.FRAME, units.BLOCK, units.SEEN, units.DECIBEL

-- frames around a block that are heard too, so that the path through it does not depend on where it is cut
local BESIDE = 60
local EDGE = 0.06 -- seconds beside them: half of the longest frame, and some more

-- ---------------- Prices ----------------
local NONE = 0.5 -- "nothing is sung" is as good as a likeness of this
-- so much better is a pitch an octave higher: after two periods a tone is as like itself as after one
local OCTAVE = 0.02
local JUMP, FREE_JUMP = 0.045, 0.3 -- for each semitone from one frame to the next, above this one
local TURN = 0.2 -- for each change between sung and not sung
-- for each dB by which the lows are more than 4 dB quieter than all together: an s over a tone that still
-- rings
local HISS = 0.03
local TWO_NOTES = 0.4 -- for a pitch that is only the common period of two notes

-- ---------------- Candidates ----------------
local ENOUGH = 0.97 -- a frame that is so sure needs no longer one
local LEAST_ALIKE = 0.25
local MOST = 7 -- candidates of a frame that are kept, without "nothing is sung"
-- so far below the loudest around nothing is looked for, and nothing below this
local TOO_QUIET, SILENCE = 50, -85 -- dB

-- arrays and filters for sound.lower and the frames
function path.prepare(listener)
  sound.prepare(listener, (BLOCK + 2 * BESIDE) * FRAME + 1)
  frames.prepare(listener)
end

local function is_sure(found)
  for i = 1, #found do
    if found[i][2] >= ENOUGH then
      return true
    end
  end
end

-- asks one length of frames after the other. Gives {lag, how alike} of all that was found, and power and
-- brightness of the short one
local function ask_frames(listener, sample)
  local found = {}
  local power, bright = frames.look(listener, listener.short, sample, found)
  if not is_sure(found) then
    frames.look(listener, listener.middle, sample, found)
    if not is_sure(found) then
      frames.look(listener, listener.long, sample, found)
    end
  end
  return found, power, bright
end

-- the best ones, no two of the same pitch: {pitch, alike, worth}
local function choose(found, hiss)
  local list = {}
  for i = 1, #found do
    local hz, alike = 1 / found[i][1], found[i][2]
    if alike > 1 then
      alike = 1 / alike
    end
    alike = alike - hiss
    if hz > frames.LOWEST and hz < frames.HIGHEST and alike > LEAST_ALIKE then
      local pitch = units.pitch_of(hz)
      local place = #list + 1
      for k = 1, #list do
        if abs(list[k].pitch - pitch) < 0.5 then
          place = list[k].alike < alike and k
          break
        end
      end
      if place then
        list[place] = { pitch = pitch, alike = alike, worth = alike + OCTAVE * (pitch - 60) / 12 }
      end
    end
  end
  if #list > MOST then
    table.sort(list, function(a, b)
      return a.worth > b.worth
    end)
    for i = #list, MOST + 1, -1 do
      list[i] = nil
    end
  end
  return list
end

-- All candidates of the frames first to last. Gives three tables by the number of the frame: the lists
-- of candidates, how loud it is, and how loud what is bright in it (dB). start: time of the first sample
-- in listener.low
local function find_candidates(listener, first, last, start, rest)
  local env, env_rate = listener.env, listener.env_rate
  local candidates, loudness, brightness = {}, {}, {}
  for j = first, last do
    local time = j * FRAME
    local x = (time - start) * env_rate
    local k = floor(x)
    local before, after = env[k + 1] or 0, env[k + 2] or 0
    local power = before + (after - before) * (x - k)
    local dB = DECIBEL * log(power + 1e-10)
    loudness[j], brightness[j] = dB, -120

    local below = sound.loudest_around(listener, time) - 3 - dB
    local list = {}
    if below < TOO_QUIET and dB > SILENCE then
      local sample = floor((time - start) * listener.low_rate + 0.5)
      local found, low_power, bright = ask_frames(listener, sample)
      brightness[j] = DECIBEL * log(max(bright, 1e-12))
      list = choose(found, max(0, -4 - DECIBEL * log(low_power / power + 1e-10)) * HISS)
    end
    -- the quieter it is the more likely nothing is sung
    local worth = NONE + 0.8 * max(0, (below - 28) / 20)
    list[#list + 1] = { pitch = false, alike = 0, worth = worth }
    candidates[j] = list
    if j % 8 == 0 then
      rest()
    end
  end
  return candidates, loudness, brightness
end

-- ---------------- The best way ----------------
-- Which candidate it takes in each of the frames first to last: a table by the number of the frame
local function find_way(candidates, first, last, rest)
  local came_from = {}
  -- the candidates of the frame before, and what the best path to each is worth
  local before, before_worth
  for j = first, last do
    local list = candidates[j]
    local worth, from = {}, {}
    for i = 1, #list do
      local pitch = list[i].pitch
      local best, best_from = before and -huge or 0, 1
      if before then
        for k = 1, #before do
          local old_pitch = before[k].pitch
          local v = before_worth[k]
          if old_pitch and pitch then
            local jump = abs(old_pitch - pitch)
            if jump > FREE_JUMP then
              v = v - JUMP * (jump - FREE_JUMP)
            end
          elseif old_pitch or pitch then
            v = v - TURN
          end
          if v > best then
            best, best_from = v, k
          end
        end
      end
      worth[i] = best + list[i].worth
      from[i] = best_from
    end
    before, before_worth = list, worth
    came_from[j] = from
    if j % 16 == 0 then
      rest()
    end
  end
  -- from its end back to the beginning
  local best, number = -huge, 1
  for i = 1, #before_worth do
    if before_worth[i] > best then
      best, number = before_worth[i], i
    end
  end
  local way = {}
  for j = last, first, -1 do
    way[j] = number
    number = came_from[j][number]
  end
  return way
end

-- ---------------- Two notes at once ----------------
-- Around frame j this pitch is only the common period of two notes: it is worth less in all frames up to
-- the next ones that are looked at. When the two notes are known (pair, shares) they are worth more
local function devalue(candidates, first, last, j, pitch, pair, shares)
  for i = max(first, j - SEEN + 1), min(last, j + SEEN - 1) do
    local list, alike = candidates[i], nil
    for _, candidate in ipairs(list) do
      if candidate.pitch and abs(candidate.pitch - pitch) < 0.6 then
        alike = candidate.alike
        if not candidate.is_out then
          candidate.is_out = true
          candidate.worth = candidate.worth - TWO_NOTES
        end
      end
    end
    if pair and alike then
      for k = 1, 2 do
        local note = pitch + units.OCTAVE * log(pair[k])
        local new = alike * shares[k]
        for _, candidate in ipairs(list) do
          local is_it = candidate.pitch and abs(candidate.pitch - note) < 0.5
          if is_it and not candidate.is_out and new > candidate.alike then
            candidate.worth = candidate.worth + new - candidate.alike
            candidate.alike = new
          end
        end
      end
    end
  end
end

-- ---------------- Memory ----------------
-- A block is kept as two texts. frames, 6 bytes each: pitch (0: none), how sure, how loud, how bright.
-- seen, 3 bytes for each sixth frame, what its partials say: a number of HOLLOW_FIRST and HOLLOW_LAST, the
-- share of the first partial, how sure it was at first
local PACKED, PACKED_SIZE = "<I2BI2B", 6
local PITCH_STEPS = 640 -- of a semitone
local HOLLOW_FIRST, HOLLOW_LAST = 1, 2 -- hollow at first sight, and still in the end

local function pack_frame(candidate, loudness, brightness)
  local pitch = candidate.pitch
  return PACKED:pack(
    pitch and floor(pitch * PITCH_STEPS + 0.5) or 0,
    floor(max(0, candidate.alike) * 255 + 0.5),
    floor(max(0, loudness + 200) * 200 + 0.5),
    floor(min(255, (brightness + 120) * 2) + 0.5)
  )
end

-- Hears the frames from to to - 1 of a source with so many frames. Gives {frames, seen}
function path.hear(listener, frame_count, from, to, rest)
  local first, last = max(0, from - BESIDE), min(frame_count - 1, to - 1 + BESIDE)
  local seconds = (last - first) * FRAME + 2 * EDGE + 0.01
  local start = sound.lower(listener, first * FRAME - EDGE, seconds, rest)
  local candidates, loudness, brightness = find_candidates(listener, first, last, start, rest)
  local way = find_way(candidates, first, last, rest)

  -- what the partials say about the pitch the path has there
  local function ask_partials(j)
    local pitch = candidates[j][way[j]].pitch
    if not pitch then
      return 1, 0
    end
    local sample = floor((j * FRAME - start) * listener.low_rate + 0.5)
    return frames.partials(listener, sample, units.frequency_of(pitch))
  end

  -- Where two notes at once were taken for a third one, that does not count any more, and the path is
  -- looked for once again
  local at_first, asked = {}, {}
  local ROUNDS = 3
  for round = 1, ROUNDS do
    local has_changed = false
    for j = first + -first % SEEN, last, SEEN do
      local candidate = candidates[j][way[j]]
      local pitch = candidate.pitch
      if asked[j] ~= pitch then
        asked[j] = pitch
        local rare, share, pair, share_a, share_b = ask_partials(j)
        local is_hollow = rare < frames.HOLLOW
        if round == 1 then
          at_first[j] = {
            is_hollow = is_hollow,
            share = floor(share * 200),
            alike = floor(max(0, candidate.alike) * 255 + 0.5),
          }
        end
        if is_hollow or pair then
          has_changed = true
          devalue(candidates, first, last, j, pitch, pair, { share_a, share_b })
        end
        rest()
      end
    end
    if not has_changed then
      break
    end
    way = find_way(candidates, first, last, rest)
  end

  local packed, seen = {}, {}
  for j = from, to - 1 do
    packed[#packed + 1] = pack_frame(candidates[j][way[j]], loudness[j], brightness[j])
    if j % SEEN == 0 then
      local known, hollow = at_first[j], 0
      if known.is_hollow then
        hollow = HOLLOW_FIRST
        if ask_partials(j) < frames.HOLLOW then
          hollow = hollow + HOLLOW_LAST
        end
      end
      seen[#seen + 1] = string.char(hollow, known.share, known.alike)
      rest()
    end
  end
  return { frames = table.concat(packed), seen = table.concat(seen) }
end

-- The blocks first to last as one track, see Job in reapertino_pitch_ear.lua. Also what the partials
-- say, by the number of the frame in the track: {was_hollow = at first sight, is_hollow = still in the
-- end, share = of the first partial, alike}. Only frames with a pitch have it
function path.track(blocks, first, last, rest)
  local pitch, sure, loudness, brightness, seen = {}, {}, {}, {}, {}
  local count, first_frame = 0, first * BLOCK
  for number = first, last do
    local block = blocks[number]
    local at = 1
    for _ = 1, #block.frames // PACKED_SIZE do
      local p, s, l, b
      p, s, l, b, at = PACKED:unpack(block.frames, at)
      count = count + 1
      pitch[count] = p > 0 and p / PITCH_STEPS
      sure[count] = s / 255
      loudness[count] = l / 200 - 200
      brightness[count] = b / 2 - 120
    end
    local frame = -(-number * BLOCK // SEEN) * SEEN - first_frame + 1
    for i = 1, #block.seen, 3 do
      local hollow, share, alike = block.seen:byte(i, i + 2)
      if pitch[frame] then
        seen[frame] = {
          was_hollow = hollow & HOLLOW_FIRST ~= 0,
          is_hollow = hollow & HOLLOW_LAST ~= 0,
          share = share / 200,
          alike = alike / 255,
        }
      end
      frame = frame + SEEN
    end
    rest()
  end
  local track = {
    t0 = first_frame * FRAME,
    dt = FRAME,
    n = count,
    p = pitch,
    c = sure,
    e = loudness,
    h = brightness,
  }
  return track, seen
end

return path
