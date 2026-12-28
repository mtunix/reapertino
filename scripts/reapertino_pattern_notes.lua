-- The engine of the step sequencer, part 2: which notes and controllers a pattern makes, and which
-- step sounds at a moment. Pure calculation, REAPER is not asked anything here.
--
-- Loaded by reapertino_pattern.lua, which hands over the table `engine`. How time is counted, what
-- swing does and why chance is not random: see there. tests/pattern_oracle.py calculates the same
-- in another way and compares.
--
-- Three layers:
--   engine.play()       which step of a row begins when (playback modes, rates, ties, skipped steps)
--   engine.step_at()    the step that sounds at a tick, for the light in the grid and for recording
--   engine.make()       the events of a pattern for a part of a region
local engine = ...
local floor, ceil, max, min = math.floor, math.ceil, math.max, math.min
local TICKS_PER_QUARTER = engine.TICKS_PER_QUARTER

-- ---------------- Dice ----------------

-- mixes the bits of a whole number (splitmix64)
local function scramble(x)
  x = x + 0x9E3779B97F4A7C15
  x = (x ~ x >> 30) * 0xBF58476D1CE4E5B9
  x = (x ~ x >> 27) * 0x94D049BB133111EB
  return x ~ x >> 31
end

-- What a roll is for, so that two purposes never share their numbers. Projects of users depend on
-- these numbers and on roll(): other ones would play other notes
local ROLL_WALK, ROLL_SHUFFLE, ROLL_PICK, ROLL_CHANCE = 2, 3, 4, 5

-- the same number for the same five values, never below 0
local function roll(seed, row_id, purpose, a, b)
  local x = scramble(seed)
  x = scramble(x ~ row_id)
  x = scramble(x ~ purpose)
  x = scramble(x ~ a)
  x = scramble(x ~ b)
  return x >> 1
end

-- ---------------- Which step of a row plays when ----------------

-- The steps as they are played: tied ones are one, skipped ones are left out. -> list of
-- {i = first step, last = last step, dur = ticks}
local function played_steps(pattern, row)
  local list = {}
  local steps, base_rate = row.steps, engine.row_rate(pattern, row)
  local i, last = engine.first_step(row), engine.last_step(pattern, row)
  while i <= last do
    local played = { i = i, last = i, dur = 0 }
    while true do
      local step = steps[i]
      if not (step and step.skip) then
        if played.dur == 0 then
          played.i = i
        end
        played.dur = played.dur + (step and step.rate or base_rate)
      end
      played.last = i
      if not (step and step.tie) or i >= last then
        break
      end
      i = i + 1
    end
    if played.dur > 0 then
      list[#list + 1] = played
    end
    i = i + 1
  end
  return list
end

local function duration(steps)
  local sum = 0
  for _, step in ipairs(steps) do
    sum = sum + step.dur
  end
  return sum
end

-- The playback modes. All get the same: from, to = the ticks that count, call(start, step, pass,
-- count). `count` says how many steps came before, only in the modes where a step can come twice in
-- one pass

-- one step to the left or the right, as the dice say; from the ends only back
local function play_wander(pattern, row, steps, from, to, call)
  local n = #steps
  local time, at, count = 0, 1, 0
  while time < to do
    if time + steps[at].dur > from then
      call(time, steps[at], count // n, count)
    end
    time = time + steps[at].dur
    count = count + 1
    if n > 1 then
      if at == 1 then
        at = 2
      elseif at == n then
        at = n - 1
      elseif roll(pattern.seed, row.id, ROLL_WALK, count, 0) & 1 == 0 then
        at = at - 1
      else
        at = at + 1
      end
    end
  end
end

-- each time any step
local function play_random(pattern, row, steps, from, to, call)
  local n = #steps
  local all_alike = true
  for _, step in ipairs(steps) do
    if step.dur ~= steps[1].dur then
      all_alike = false
    end
  end
  -- when all steps are equally long, the beginning can be left out
  local count = all_alike and max(0, from // duration(steps) * n) or 0
  local time = count * steps[1].dur
  while time < to do
    local step = steps[roll(pattern.seed, row.id, ROLL_PICK, count, 0) % n + 1]
    if time + step.dur > from then
      call(time, step, count // n, count)
    end
    time = time + step.dur
    count = count + 1
  end
end

-- all steps in another order in each pass
local function play_shuffle(pattern, row, steps, from, to, call)
  local n, one_pass = #steps, duration(steps)
  local pass = max(0, from // one_pass)
  local time = pass * one_pass
  while time < to do
    local order = {}
    for i = 1, n do
      order[i] = i
    end
    for i = n, 2, -1 do
      local other = roll(pattern.seed, row.id, ROLL_SHUFFLE, pass, i) % i + 1
      order[i], order[other] = order[other], order[i]
    end
    for i = 1, n do
      local step = steps[order[i]]
      if time < to then
        call(time, step, pass)
      end
      time = time + step.dur
    end
    pass = pass + 1
  end
end

-- the four modes that repeat two passes: there and back
local function two_passes(mode, steps)
  local n = #steps
  local forward, back = {}, {}
  for i = 1, n do
    forward[i], back[i] = steps[i], steps[n + 1 - i]
  end
  if mode == "rev" then
    return { back, back }
  elseif mode == "ping" then
    return { forward, back }
  elseif mode == "pend" then
    -- the ends are not played twice
    table.remove(back, 1)
    table.remove(back)
    return { forward, back }
  end
  return { forward, forward }
end

local function play_in_order(mode, steps, from, to, call)
  local passes = two_passes(mode, steps)
  local both = duration(passes[1]) + duration(passes[2])
  local pass = max(0, from // both) * 2
  local time = pass // 2 * both
  while time < to do
    for _, step in ipairs(passes[pass % 2 + 1]) do
      if time < to then
        call(time, step, pass)
      end
      time = time + step.dur
    end
    pass = pass + 1
  end
end

-- Calls call(start, step, pass, count) in order for every step of a row that begins before `to` and
-- could still be heard at `from`. step: see played_steps()
function engine.play(pattern, row, from, to, call)
  local steps, mode = played_steps(pattern, row), engine.row_mode(pattern, row)
  if #steps == 0 then
    return
  end
  local longest = 0
  for _, step in ipairs(steps) do
    longest = max(longest, step.dur)
  end
  -- an offset and the swing move steps later
  from = from - 2 * longest - pattern.div
  if mode == "wander" then
    play_wander(pattern, row, steps, from, to, call)
  elseif mode == "random" then
    play_random(pattern, row, steps, from, to, call)
  elseif mode == "shuffle" then
    play_shuffle(pattern, row, steps, from, to, call)
  else
    play_in_order(mode, steps, from, to, call)
  end
end

-- ---------------- Swing ----------------

-- where a tick lies after the swing. Times are given and returned as three whole numbers:
-- base + num / den ticks
local function swing(pattern, base, num, den)
  local half = pattern.div * den
  local time = base * den + num
  local pair = time // (2 * half)
  local inside = time - pair * 2 * half
  local share = pattern.swing
  local moved
  if inside < half then
    moved = inside * share
  else
    moved = half * share + (inside - half) * (100 - share)
  end
  return pair * 2 * pattern.div, moved, den * 50
end

local function row_swings(pattern, row)
  return pattern.swing ~= 50 and not engine.is_triplet(engine.row_rate(pattern, row))
end

-- ---------------- Which step sounds now ----------------

-- The step that sounds at a tick of the pattern. -> first step, last step (tied), nil when there is
-- none. known: an empty table at first. It keeps the answer of each row until it changes, as
-- {i, last, from, to = when it begins and ends, in ticks}
function engine.step_at(pattern, row, tick, known)
  local answer = known[row.id]
  if answer and tick >= answer.from and tick < answer.to then
    return answer.i, answer.last
  end
  local swings = row_swings(pattern, row)
  local function place(time)
    if not swings then
      return time
    end
    local base, num, den = swing(pattern, time, 0, 1)
    return base + num / den
  end
  known[row.id] = nil
  engine.play(pattern, row, tick, tick + pattern.div + 1, function(start, step)
    local from, to = place(start), place(start + step.dur)
    if tick >= from and tick < to then
      known[row.id] = { i = step.i, last = step.last, from = from, to = to }
    end
  end)
  answer = known[row.id]
  if answer then
    return answer.i, answer.last
  end
end
-- the tests know it by this name
engine.now = engine.step_at

-- the step that begins nearest to a tick of the pattern. -> step, from, to
function engine.nearest_step(pattern, row, tick)
  local known = {}
  if not engine.step_at(pattern, row, tick, known) then
    return
  end
  local here = known[row.id]
  if tick - here.from <= here.to - tick then
    return here.i, here.from, here.to
  end
  known = {}
  if engine.step_at(pattern, row, here.to + 0.5, known) then
    local next_one = known[row.id]
    return next_one.i, next_one.from, next_one.to
  end
  return here.i, here.from, here.to
end

-- ---------------- From steps to events ----------------

-- Does this step sound in this pass? final_pass: the last one in the region. count: see
-- engine.play()
local function sounds(pattern, row, step, i, pass, count, final_pass)
  if not step or not step.on then
    return false
  end
  local condition = step.cond
  if condition == "first" and pass ~= 0 then
    return false
  end
  if condition == "last" and pass ~= final_pass then
    return false
  end
  if condition == "cycle" and pass % (step.cyc or 2) + 1 ~= (step.it or 1) then
    return false
  end
  local chance = step.chance or 100
  if chance >= 100 then
    return true
  end
  local rolled
  if count then
    rolled = roll(pattern.seed, row.id, ROLL_CHANCE, i | 256, count)
  else
    rolled = roll(pattern.seed, row.id, ROLL_CHANCE, i, pass)
  end
  return rolled % 100 < chance
end

-- the pass in which "Last Loop" plays, -1 when the row has no such step
local function final_pass_of(pattern, row, stop)
  local wanted = false
  for _, step in pairs(row.steps) do
    if step.cond == "last" then
      wanted = true
    end
  end
  local final = -1
  if wanted then
    engine.play(pattern, row, stop - 1, stop, function(start, _, pass)
      if start < stop then
        final = pass
      end
    end)
  end
  return final
end

-- a pitch outside of the keyboard comes back in octaves
function engine.fold_pitch(pitch)
  while pitch > 127 do
    pitch = pitch - 12
  end
  while pitch < 0 do
    pitch = pitch + 12
  end
  return pitch
end

local last_fraction = {} -- the answer of the last call
-- ticks of the region in a quarter / 960 as a fraction a / b, nil when it is none with small numbers
local function stretch_fraction(ticks_per_quarter)
  local ratio = ticks_per_quarter / TICKS_PER_QUARTER
  if last_fraction.ratio ~= ratio then
    last_fraction = { ratio = ratio }
    for b = 1, 1000 do
      local a = floor(ratio * b + 0.5)
      if a > 0 and math.abs(ratio * b - a) < 1e-9 * b then
        last_fraction.a, last_fraction.b = a, b
        break
      end
    end
  end
  return last_fraction.a, last_fraction.b
end

-- a function that turns a time of the pattern (base + num / den ticks) into ticks of the region, and
-- true when the two are the same
local function region_clock(window)
  local phase = window.phase
  local a, b = stretch_fraction(window.eff)
  if a and not window.at then
    local function place(base, num, den)
      local x = base * a
      local whole = x // b
      local rest = (x - whole * b) * den + num * a
      local d = den * b
      return whole + (2 * rest + d) // (2 * d) - phase
    end
    return place, a == 1 and b == 1
  end
  local function place(base, num, den)
    local time = base + num / den
    local ticks
    if window.at then
      ticks = window.at(time / TICKS_PER_QUARTER)
    else
      ticks = time * window.eff / TICKS_PER_QUARTER
    end
    return floor(ticks + 0.5) - phase
  end
  return place, false
end

-- the same with the swing of a row
local function row_clock(job, row)
  local pattern, place = job.pattern, job.place
  if not row_swings(pattern, row) then
    return place, job.same_ticks
  end
  return function(base, num, den)
    return place(swing(pattern, base, num, den))
  end, false
end

-- The velocity of repetition j (from 0) of a step that is repeated `count` times. A ramp above 0
-- begins softer and ends with the velocity of the step, one below 0 begins with it and gets softer;
-- the curve bends it. In whole numbers, rounded once
local function ramped_velocity(velocity, ramp, curve, j, count)
  local last = count - 1
  local way = 100 * j * last - curve * j * (last - j)
  if ramp > 0 then
    way = 100 * last * last - way
  end
  local whole = 10000 * last * last
  return max(1, min(127, (2 * velocity * (whole - math.abs(ramp) * way) + whole) // (2 * whole)))
end

-- adds the notes of a row to a list
local function make_notes(job, row, notes)
  local pattern, window = job.pattern, job.window
  local phase, length, lead = window.phase, window.len, window.lead
  local channel = engine.channel(pattern, row) - 1
  local place, same_ticks = row_clock(job, row)
  local final_pass = final_pass_of(pattern, row, window.stop)

  -- a, b: begin and end in ticks of the region; grid: where the step begins without its offset
  local function add(i, a, b, grid, gate, pitch, velocity)
    if pattern.legato and gate == 100 then
      b = b + 1
    end
    -- moved out of the region by its offset: it begins with the region
    if grid >= 0 and a < 0 then
      a = 0
      b = max(b, 1)
    end
    if b <= a then
      b = a + 1
    end
    if a < 0 and b > 0 and lead then
      a = 0
    end
    if a >= 0 and a < length then
      notes[#notes + 1] =
        { a = a, b = min(b, length), c = channel, p = pitch, v = velocity, row = row, i = i }
    end
  end

  -- a step with an offset, repetitions or on another grid: all times are fractions
  local function add_repeated(i, step, start, ticks, grid, gate, pitch, velocity)
    local count, offset = step.rep or 1, step.off or 0
    local ramp, curve, distribution = step.ramp or 0, step.curve or 0, step.dist or 0
    local unit = 400 * count * count
    local den = 100 * unit
    -- where repetition j begins, `unit` is the whole step
    local function begin_of(j)
      return 400 * count * j + 3 * distribution * j * (count - j)
    end
    for j = 0, count - 1 do
      local num = ticks * offset * unit + ticks * begin_of(j) * 100
      local sounding = ticks * gate * (begin_of(j + 1) - begin_of(j))
      local loudness = velocity
      if count > 1 and ramp ~= 0 then
        loudness = ramped_velocity(velocity, ramp, curve, j, count)
      end
      add(i, place(start, num, den), place(start, num + sounding, den), grid, gate, pitch, loudness)
    end
  end

  engine.play(pattern, row, job.from, job.to, function(start, played, pass, count)
    local i, ticks = played.i, played.dur
    local step = row.steps[i]
    if not sounds(pattern, row, step, i, pass, count, final_pass) then
      return
    end
    local grid = place(start, 0, 1)
    if grid >= length then
      return
    end
    local pitch = engine.fold_pitch(row.num + (step.note or 0) + 12 * (step.oct or 0))
    local gate, velocity = step.gate or 100, step.vel or 100
    if same_ticks and not step.off and not step.rep then
      -- one note on the grid: the same as add_repeated(), faster
      local stop = start + (2 * ticks * gate + 100) // 200 - phase
      add(i, grid, stop, grid, gate, pitch, velocity)
    else
      add_repeated(i, step, start, ticks, grid, gate, pitch, velocity)
    end
  end)
end

-- a value from 0 to 127 as the row sends it: pitch bend has more steps, both ends reach the limit
local function controller_value(row, value)
  if row.kind == "bend" then
    return floor(max(-8192, min(8191, (value - 64) * 128 + (value == 127 and 127 or 0))))
  end
  return value
end

-- Adds the values of an automation row to a list. Counted from the beginning of the pattern: the
-- last value before the source counts too
local function make_automation(job, row, values)
  local pattern, window = job.pattern, job.window
  local length = window.len
  local channel = engine.channel(pattern, row) - 1
  local place = row_clock(job, row)
  local final_pass = final_pass_of(pattern, row, window.stop)
  local slide = row.slide
  if slide == nil then
    slide = pattern.slide
  end
  engine.play(pattern, row, 0, job.to, function(start, played, pass, count)
    local i = played.i
    local step = row.steps[i]
    if not sounds(pattern, row, step, i, pass, count, final_pass) then
      return
    end
    local grid = place(start, 0, 1)
    if grid >= length then
      return
    end
    local time = grid
    if grid >= 0 then
      -- an offset never moves it out of the region
      time = max(place(start, played.dur * (step.off or 0), 100), 0)
    end
    if time < length then
      values[#values + 1] = {
        t = time,
        row = row,
        step = i,
        v = controller_value(row, step.val or 64),
        slide = slide,
        ch = channel,
      }
    end
  end)
end

-- ---------------- Order and overlaps ----------------

-- Sorts by a whole number below 2^43; equal ones stay in their order. Much faster than a function
-- that compares
function engine.sort_by_number(list, number_of)
  local keys, sorted = {}, {}
  for i, entry in ipairs(list) do
    keys[i] = number_of(entry) << 20 | i
  end
  table.sort(keys)
  for i, key in ipairs(keys) do
    sorted[i] = list[key & 0xFFFFF]
  end
  return sorted
end

-- a note as such a number: begin, channel, pitch
function engine.note_order(note)
  return note.a << 11 | note.c << 7 | note.p
end

local function sort_one_pitch(notes)
  for i = 2, #notes do
    if notes[i].a <= notes[i - 1].a then
      table.sort(notes, function(x, y)
        if x.a ~= y.a then
          return x.a < y.a
        end
        if x.b ~= y.b then
          return x.b < y.b
        end
        return x.v < y.v
      end)
      return
    end
  end
end

-- REAPER and most players end all notes of a pitch at the first end, so one pitch never overlaps
-- itself: notes that begin together are one, the loudest and longest counts; the others end where
-- the next one begins. -> the notes in order
local function without_overlaps(notes)
  local pitches = {} -- [channel and pitch] = its notes
  for _, note in ipairs(notes) do
    local key = note.c << 7 | note.p
    local list = pitches[key]
    if not list then
      list = {}
      pitches[key] = list
    end
    list[#list + 1] = note
  end
  local result = {}
  for _, list in pairs(pitches) do
    sort_one_pitch(list)
    local before
    for _, note in ipairs(list) do
      if before and before.a == note.a then
        before.b, before.v = max(before.b, note.b), max(before.v, note.v)
      else
        if before then
          before.b = min(before.b, note.a)
        end
        before = note
        result[#result + 1] = note
      end
    end
  end
  return engine.sort_by_number(result, engine.note_order)
end

local function controller_message(row, channel, value)
  if row.kind == "cc" then
    return string.char(0xB0 | channel, row.num, value)
  elseif row.kind == "press" then
    return string.char(0xD0 | channel, value)
  end
  local bend = value + 8192
  return string.char(0xE0 | channel, bend & 127, bend >> 7)
end

-- REAPER keeps no curve for CC 0 and 32 to 63
local function can_slide(row)
  return row.kind ~= "cc" or not (row.num == 0 or row.num > 31 and row.num < 64)
end

local CURVE_LINEAR = 16 -- a flag of REAPER's MIDI events: linear to the next value

-- by time, then by message
function engine.sort_events(events)
  table.sort(events, function(x, y)
    if x.t ~= y.t then
      return x.t < y.t
    end
    return x.m < y.m
  end)
end

-- one value for each controller and place, the lowest row counts. -> the MIDI events in order
local function controller_events(values)
  local lanes, names = {}, {} -- [kind, channel, number] = its values
  for i, value in ipairs(values) do
    value.order = i
    local row = value.row
    local name = row.kind .. ":" .. value.ch .. ":" .. (row.kind == "cc" and row.num or 0)
    if not lanes[name] then
      lanes[name] = {}
      names[#names + 1] = name
    end
    table.insert(lanes[name], value)
  end
  table.sort(names)
  local events = {}
  for _, name in ipairs(names) do
    local lane = lanes[name]
    table.sort(lane, function(x, y)
      if x.t ~= y.t then
        return x.t < y.t
      end
      return x.order < y.order
    end)
    for i, value in ipairs(lane) do
      local after = lane[i + 1]
      -- the last one before the source is its first value
      local counts = not after or after.t > value.t and (value.t >= 0 or after.t > 0)
      if counts then
        local slides = value.slide and after and can_slide(value.row)
        events[#events + 1] = {
          row = value.row,
          i = value.step,
          t = max(0, value.t),
          m = controller_message(value.row, value.ch, value.v),
          f = slides and CURVE_LINEAR or 0,
        }
      end
    end
  end
  engine.sort_events(events)
  return events
end

-- ---------------- The events of a pattern ----------------

-- The events of a pattern between two places of a region. window:
--   phase   ticks of the region from the beginning of the pattern to the beginning of its source
--   len     length of the source, in ticks of the region
--   eff     ticks of the region in a quarter (960 in a region that is not stretched)
--   stop    end of the region in ticks of the pattern
--   lead    true: a note that began before the source goes on in it
--   at      function(quarter) -> ticks, for a region that has a tempo of its own
-- -> notes in order: {a, b = begin and end, c = channel (0 to 15), p = pitch, v = velocity},
--    controllers in order: {t = time, m = MIDI message, f = flags}
-- Both also have `row` and `i`, the step that made them
function engine.make(pattern, window)
  local place, same_ticks = region_clock(window)
  local stretch = window.eff / TICKS_PER_QUARTER
  local job = {
    pattern = pattern,
    window = window,
    place = place,
    same_ticks = same_ticks,
    from = floor(window.phase / stretch) - 1,
    to = ceil((window.phase + window.len) / stretch) + 1,
  }
  if window.at then
    job.from, job.to = 0, floor(window.stop or job.to) + 4 * TICKS_PER_QUARTER
  end
  local audible, notes, values = engine.audible(pattern), {}, {}
  for n, row in ipairs(pattern.rows) do
    if audible[n] then
      if row.kind == "note" then
        make_notes(job, row, notes)
      else
        make_automation(job, row, values)
      end
    end
  end
  return without_overlaps(notes), controller_events(values)
end
