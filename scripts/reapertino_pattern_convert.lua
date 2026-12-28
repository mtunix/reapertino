-- The engine of the step sequencer, part 4: from the notes of a region to a pattern. For "Convert to
-- Pattern Region", and for taking over notes that were changed outside of the step sequencer.
--
-- Loaded by reapertino_pattern.lua, which hands over the table `engine`.
--
-- How it works: engine.fit() tries many step rates and pattern lengths, lets each of these patterns
-- play and compares its notes with those of the region; the best one wins. When the region had a
-- pattern before, engine.from_region() first tries to keep it and to change only single steps
-- (adapt), so that swing, chance, loops and names survive. Nothing is written here.
local engine = ...
local floor, max, min = math.floor, math.max, math.min
local TICKS_PER_QUARTER = engine.TICKS_PER_QUARTER

-- ---------------- Settings ----------------

-- step rates to try, the longest first
local RATES_TO_TRY = { 960, 640, 480, 320, 240, 160, 120, 80, 60 }

-- Pattern lengths to try: those of the menu, and short ones that count only when nothing else holds
-- the notes
local LENGTHS_TO_TRY = {}
do
  local wanted = {}
  for _, group in ipairs(engine.LENGTHS) do
    for _, length in ipairs(group.steps) do
      wanted[length] = true
    end
  end
  for length = 1, 10 do
    wanted[length] = true
  end
  for length in pairs(wanted) do
    LENGTHS_TO_TRY[#LENGTHS_TO_TRY + 1] = length
  end
  table.sort(LENGTHS_TO_TRY)
end
local SHORT = 12 -- a pattern with fewer steps is a short one

-- repetitions are looked for only in steps that are at least a sixteenth long
local SHORTEST_WITH_REPETITIONS = 240
local MOST_REPETITIONS = 16

-- what is heard of a looped region is compared up to so many notes
local MOST_NOTES_HEARD = 6000

-- 5 ticks are 3 ms: nobody hears that
engine.INAUDIBLE_TICKS = 5

-- ---------------- Comparing ----------------

-- Notes as they are and as a pattern makes them. scale: 960 / ticks in a quarter, reach: how far a
-- note may move, in ticks of 960. ->
--   exact   how many are the same
--   moved   ... are moved by one tick or more, or have another length or velocity
--   lost    ... have no partner
--   extra   ... are only in the pattern
--   far     the largest shift, in ticks of 960
--   loud    the largest change of a velocity
local function compare(notes, made, scale, reach)
  local result = { exact = 0, moved = 0, lost = 0, extra = 0, far = 0, loud = 0 }
  local waiting = {} -- [channel and pitch] = made notes without a partner
  for _, m in ipairs(made) do
    local key = m.c << 7 | m.p
    waiting[key] = waiting[key] or {}
    table.insert(waiting[key], m)
  end
  for _, n in ipairs(notes) do
    local partners = waiting[n.c << 7 | n.p] or {}
    local nearest, place = nil, nil
    for i, m in ipairs(partners) do
      local distance = math.abs(m.a - n.a)
      if m.b ~= n.b then
        distance = distance + 0.3
      end
      if m.v ~= n.v then
        distance = distance + 0.3
      end
      if not nearest or distance < nearest then
        nearest, place = distance, i
      end
    end
    if not place or math.abs(partners[place].a - n.a) * scale > reach then
      result.lost = result.lost + 1
    else
      local m = table.remove(partners, place)
      if m.a == n.a and m.b == n.b and m.v == n.v then
        result.exact = result.exact + 1
      else
        result.moved = result.moved + 1
        result.far = max(result.far, math.abs(m.a - n.a) * scale, math.abs(m.b - n.b) * scale)
        result.loud = max(result.loud, math.abs(m.v - n.v))
      end
    end
  end
  for _, left in pairs(waiting) do
    result.extra = result.extra + #left
  end
  return result
end

-- ---------------- One try: this rate, this number of steps ----------------

-- several notes in one step: repetitions of it, with a ramp when their velocities differ
local function set_repetitions(step, notes, rate)
  local first, last = notes[1], notes[#notes]
  step.rep = #notes
  local gate = floor((last.b - last.a) * #notes * 100 / rate + 0.5)
  if gate < 100 then
    step.gate = max(1, gate)
  end
  if last.v == first.v then
    return
  end
  if last.v < first.v then
    step.ramp = -floor((first.v - last.v) * 100 / first.v + 0.5)
  else
    -- a ramp upwards ends with the velocity of the step
    step.vel = last.v ~= 100 and last.v or nil
    step.ramp = floor((last.v - first.v) * 100 / last.v + 0.5)
  end
  if step.ramp == 0 then
    step.ramp = nil
  end
end

-- Offset and gate of a single note. A note longer than its step is tied with the free ones behind
-- it. free_until: the last step it may reach
local function set_single(row, place, note, rate, free_until)
  local step = row.steps[place]
  local offset = floor((note.a - (place - 1) * rate) * 100 / rate + 0.5)
  if offset ~= 0 then
    step.off = max(-50, min(50, offset))
  end
  local length, last = note.b - note.a, place
  while length > (last - place + 1) * rate + rate // 200 and last < free_until do
    row.steps[last] = row.steps[last] or {}
    row.steps[last].tie = true
    last = last + 1
  end
  local gate = floor(length * 100 / ((last - place + 1) * rate) + 0.5)
  gate = max(1, min(100, gate))
  if gate ~= 100 then
    step.gate = gate
  end
end

-- the steps of one row from its notes, which are in order
local function set_steps(row, notes, rate, length, with_repetitions)
  local i = 1
  while i <= #notes do
    local first = notes[i]
    -- the first step is 0 here. With repetitions a note belongs to the step it lies in, else to the
    -- nearest one
    local place = floor(first.a / rate + (with_repetitions and 0 or 0.5))
    if place >= length then
      place = length - 1
    end
    local group = { first }
    if with_repetitions then
      while
        notes[i + #group]
        and floor(notes[i + #group].a / rate) == place
        and #group < MOST_REPETITIONS
      do
        group[#group + 1] = notes[i + #group]
      end
    end
    if not row.steps[place + 1] then
      local step = { on = true }
      row.steps[place + 1] = step
      if first.v ~= 100 then
        step.vel = first.v
      end
      if #group > 1 then
        set_repetitions(step, group, rate)
      else
        local after = notes[i + 1]
        local free_until = length
        if after then
          free_until = min(length, floor(after.a / rate + 0.5))
        end
        set_single(row, place + 1, first, rate, free_until)
      end
    end
    i = i + #group
  end
end

-- A pattern of this rate and length from the notes of its first pass. The other passes have to be
-- the same, compare() finds out
local function pattern_from_notes(notes, rate, length, with_repetitions, old)
  local pattern = engine.new_pattern(length, rate)
  pattern.seed = old and old.seed or pattern.seed
  pattern.ids = old and old.ids or 0
  local rows, order = {}, {} -- [channel and pitch] = notes; the keys as they come
  for _, note in ipairs(notes) do
    if note.a < length * rate then
      local key = note.c << 7 | note.p
      if not rows[key] then
        rows[key] = {}
        order[#order + 1] = key
      end
      table.insert(rows[key], note)
    end
  end
  for _, key in ipairs(order) do
    local row = engine.add_row(pattern, "note", key & 127)
    local channel = key >> 7
    if channel ~= 0 then
      row.ch = channel + 1
    end
    set_steps(row, rows[key], rate, length, with_repetitions)
  end
  return pattern
end

-- ---------------- The best of all tries ----------------

-- how many steps say something unusual, and whether one of them is repeated
local function unusual_steps(pattern)
  local count, repeats = 0, false
  for _, row in ipairs(pattern.rows) do
    for _, step in pairs(row.steps) do
      if step.rep then
        count = count + 1
        repeats = true
      end
      if step.off then
        count = count + 1
      end
    end
  end
  return count, repeats
end

-- do the first pass and the others have about the same number of notes?
local function passes_look_alike(notes, rate, length, passes)
  local first_pass = 0
  for _, note in ipairs(notes) do
    if note.a < length * rate - rate / 2 then
      first_pass = first_pass + 1
    end
  end
  return math.abs(first_pass * passes - #notes) <= passes
end

-- How unwelcome this rate and length are, whatever the notes: small next to a note that is lost
-- (1000) or moved (20)
local function cost_of(rate, rate_place, length, fits_evenly, old)
  if old and old.rate == rate then
    rate_place = 0
  end
  local cost = rate_place * 0.01
  if rate % 3 ~= 0 then
    cost = cost + 0.03
  end
  if length < SHORT then
    cost = cost + (0.4 + (SHORT - length) * 0.02)
  else
    cost = cost + length / 1000
  end
  if not fits_evenly then
    cost = cost + 0.5
  end
  if old and old.rate == rate and old.len == length then
    cost = cost - (fits_evenly and 1 or 0.02)
  end
  return cost
end

-- May a pattern of this length fill the region? It fits in evenly, or it is a little longer than the
-- region. -> true or false, how often it goes in, evenly or not
local function can_fill(rate, length, total)
  local pattern_ticks = length * rate
  local passes = total / pattern_ticks
  local evenly = passes > 1 - 1e-6 and math.abs(passes - floor(passes + 0.5)) < 1e-6
  if evenly then
    return true, passes, true
  end
  local longer = pattern_ticks >= total and pattern_ticks < total * 2
  return longer and (pattern_ticks - total < rate or length >= SHORT), passes, false
end

local function best_pattern(notes, length, ticks_per_quarter, old)
  local scale = TICKS_PER_QUARTER / ticks_per_quarter
  local total = length * scale
  local scaled = {} -- the notes in ticks of 960
  for i, n in ipairs(notes) do
    scaled[i] = { a = n.a * scale, b = n.b * scale, c = n.c, p = n.p, v = n.v }
  end
  table.sort(scaled, function(x, y)
    return x.a < y.a
  end)

  local window = { phase = 0, len = length, eff = ticks_per_quarter, stop = floor(total + 0.5) }
  local best, best_result, best_score = nil, nil, nil
  local function judge(pattern, cost)
    local result = compare(notes, engine.make(pattern, window), scale, pattern.rate / 2)
    local score = (result.lost + result.extra) * 1000
      + result.moved * 20
      + min(400, result.far) / 40
      + cost
    if not best_score or score < best_score then
      best, best_result, best_score = pattern, result, score
    end
  end

  for rate_place, rate in ipairs(RATES_TO_TRY) do
    for _, steps in ipairs(LENGTHS_TO_TRY) do
      local possible, passes, evenly = can_fill(rate, steps, total)
      if possible then
        local cost = cost_of(rate, rate_place, steps, evenly, old)
        local can_win = not best_score or best_score > cost
        if can_win and passes > 1.5 and steps < SHORT then
          can_win = passes_look_alike(scaled, rate, steps, passes)
        end
        if can_win then
          local plain = pattern_from_notes(scaled, rate, steps, false, old)
          judge(plain, cost + min(5, unusual_steps(plain) * 0.5))
          if rate >= SHORTEST_WITH_REPETITIONS then
            local repeating = pattern_from_notes(scaled, rate, steps, true, old)
            local count, repeats = unusual_steps(repeating)
            if repeats then
              judge(repeating, cost + min(5, count * 0.5))
            end
          end
        end
      end
    end
  end
  return best, best_result
end

-- ---------------- What the new pattern takes over from the old one ----------------

-- Order and names of the rows: as they were; new rows by pitch, the highest on top, drums from the
-- kick up. -> {[id] = true} of the rows that were there before
local function keep_rows(pattern, old, old_audible, drums)
  local old_rows = {} -- [channel and pitch] = {place, row}
  local any_solo, any_silent = false, false
  if old then
    for i, row in ipairs(old.rows) do
      any_solo = any_solo or row.solo
      any_silent = any_silent or not old_audible[i]
      if row.kind == "note" and old_audible[i] then
        local key = (row.ch or old.ch) << 7 | row.num
        old_rows[key] = old_rows[key] or { place = i, row = row }
      end
    end
  end
  local kept, order = {}, {}
  for _, row in ipairs(pattern.rows) do
    local before = old_rows[(row.ch or 1) << 7 | row.num]
    if before then
      order[row] = before.place
    else
      order[row] = 1000 + (drums and row.num or -row.num)
    end
    if before and not kept[before.row.id] then
      row.id, row.name = before.row.id, before.row.name
      row.icon, row.color = before.row.icon, before.row.color
      kept[row.id] = true
    else
      pattern.ids = pattern.ids + 1
      row.id = pattern.ids
    end
    if any_solo and any_silent then
      row.solo = true
    end
  end
  table.sort(pattern.rows, function(x, y)
    return order[x] < order[y]
  end)
  return kept
end

-- rows without notes, and those that write automation, stay. Those that are not heard keep their
-- steps
local function keep_other_rows(pattern, old, old_audible, kept)
  for i, old_row in ipairs(old.rows) do
    if old_row.kind ~= "note" or not kept[old_row.id] then
      local row = engine.copy(old_row)
      if row.kind == "note" and old_audible[i] then
        row.steps = {}
      end
      -- what it had from the old pattern it says itself now
      if old.rate ~= pattern.rate then
        row.rate = row.rate or old.rate
      end
      if old.mode ~= pattern.mode then
        row.mode = row.mode or old.mode
      end
      if old.ch ~= pattern.ch then
        row.ch = row.ch or old.ch
      end
      if old.len < pattern.len then
        row.b = row.b or old.len
      end
      table.insert(pattern.rows, min(i, #pattern.rows + 1), row)
    end
  end
end

-- Which pattern gives these notes? length: of the source; ticks_per_quarter: of the region; old: a
-- pattern whose rows keep their names and places; drums: true = new rows from the kick up. ->
-- pattern, what compare() says. nil when there are no notes
function engine.fit(notes, length, ticks_per_quarter, old, drums)
  if #notes == 0 then
    return nil
  end
  local pattern, result = best_pattern(notes, length, ticks_per_quarter, old)
  if not pattern then
    return nil
  end
  local old_audible = old and engine.audible(old) or {}
  if old then
    pattern.slide, pattern.drums, pattern.mono = old.slide, old.drums, old.mono
  end
  local kept = keep_rows(pattern, old, old_audible, drums)
  if old then
    keep_other_rows(pattern, old, old_audible, kept)
  end
  return pattern, result
end

-- ---------------- Changing single steps of a pattern ----------------

-- Two lists of events, compared by a key. -> those only in `found`, those only in `made`
local function differences(key_of, found, made)
  local count = {}
  for _, event in ipairs(found) do
    local key = key_of(event)
    count[key] = (count[key] or 0) + 1
  end
  local only_made = {}
  for _, event in ipairs(made) do
    local key = key_of(event)
    if (count[key] or 0) > 0 then
      count[key] = count[key] - 1
    else
      only_made[#only_made + 1] = event
    end
  end
  local only_found = {}
  for _, event in ipairs(found) do
    local key = key_of(event)
    if count[key] > 0 then
      count[key] = count[key] - 1
      only_found[#only_found + 1] = event
    end
  end
  return only_found, only_made
end

local function note_key(n)
  return (n.a << 32 | (n.b - n.a) << 11 | n.c << 7 | n.p) .. "," .. n.v
end

local function controller_key(event)
  return event.t .. "," .. (event.f & 0xF0) .. event.m
end

-- the row for a note that the pattern does not make yet: one of its pitch, or a melodic one whose
-- nearest step is free. tick: where the note begins in the pattern
local function row_for_note(pattern, audible, note, tick)
  for i, row in ipairs(pattern.rows) do
    local channel = engine.channel(pattern, row) - 1
    if audible[i] and row.kind == "note" and row.num == note.p and channel == note.c then
      return row
    end
  end
  for i, row in ipairs(pattern.rows) do
    if audible[i] and row.melodic and engine.channel(pattern, row) - 1 == note.c then
      local step = engine.nearest_step(pattern, row, tick)
      if step and not engine.get(row, step, "on") then
        return row
      end
    end
  end
end

-- -> true, or false when the row has no step there
local function add_note(row, pattern, note, tick, scale)
  local i, from, to = engine.nearest_step(pattern, row, tick)
  if not i then
    return false
  end
  engine.put(row, i, "on", true)
  engine.put(row, i, "vel", note.v)
  engine.put(row, i, "gate", (note.b - note.a) * scale * 100 / (to - from))
  engine.put(row, i, "off", (tick - from) * 100 / (to - from))
  engine.put(row, i, "rep", nil)
  if row.melodic or row.num ~= note.p then
    engine.put(row, i, "oct", 0)
    engine.put(row, i, "note", note.p - row.num)
  end
  return true
end

local function adapt_notes(pattern, window, scale, notes, made)
  local audible, any_solo = engine.audible(pattern), false
  for _, row in ipairs(pattern.rows) do
    any_solo = any_solo or row.solo
  end
  local missing, wrong = differences(note_key, notes, made)
  for _, note in ipairs(wrong) do
    engine.put(note.row, note.i, "on", false)
  end
  for _, note in ipairs(missing) do
    local tick = (note.a + window.phase) * scale
    local row = row_for_note(pattern, audible, note, tick)
    if not row then
      row = engine.add_row(pattern, "note", note.p)
      audible[#pattern.rows] = true
      if note.c + 1 ~= pattern.ch then
        row.ch = note.c + 1
      end
      row.solo = any_solo or nil
    end
    if not add_note(row, pattern, note, tick, scale) then
      return false
    end
  end
  return true
end

-- the value of a step from the message of a controller
local function step_value(row, message)
  if row.kind == "cc" then
    return message:byte(3)
  elseif row.kind == "press" then
    return message:byte(2)
  end
  return 64 + floor(((message:byte(3) << 7 | message:byte(2)) - 8192) / 128)
end

local function adapt_controllers(pattern, window, scale, controllers, made)
  local audible = engine.audible(pattern)
  local missing, wrong = differences(controller_key, controllers, made)
  for _, event in ipairs(wrong) do
    engine.put(event.row, event.i, "on", false)
  end
  for _, event in ipairs(missing) do
    for n, row in ipairs(pattern.rows) do
      local is_automation = audible[n] and row.kind ~= "note"
      if is_automation and engine.owned({ rows = { row }, ch = pattern.ch })(event.m) then
        local tick = (event.t + window.phase) * scale
        local i, from, to = engine.nearest_step(pattern, row, tick)
        if i then
          engine.put(row, i, "on", true)
          engine.put(row, i, "val", step_value(row, event.m))
          engine.put(row, i, "off", (tick - from) * 100 / (to - from))
        end
        break
      end
    end
  end
end

-- Brings the rows of a pattern to other events with small changes of single steps. -> what
-- compare() says, how many controllers still differ; nil when a note has no step
local function adapt(pattern, window, notes, controllers)
  local scale = TICKS_PER_QUARTER / window.eff
  local made_notes, made_controllers = engine.make(pattern, window)
  if not adapt_notes(pattern, window, scale, notes, made_notes) then
    return nil
  end
  adapt_controllers(pattern, window, scale, controllers, made_controllers)
  made_notes, made_controllers = engine.make(pattern, window)
  local missing, wrong = differences(controller_key, controllers, made_controllers)
  return compare(notes, made_notes, scale, pattern.rate / 2), max(#missing, #wrong)
end

-- ---------------- The pattern for a region ----------------

-- has it settings that make other notes in other rounds, or notes that are not simply on their
-- step? They are gone when the steps are read from the notes
local function has_live_settings(pattern)
  if pattern.mode ~= "fwd" or pattern.swing ~= 50 or pattern.legato then
    return true
  end
  local audible = engine.audible(pattern)
  for i, row in ipairs(pattern.rows) do
    if audible[i] and row.kind == "note" then
      local has_loop = engine.first_step(row) > 1 or engine.last_step(pattern, row) < pattern.len
      if row.rate or row.mode or row.melodic or has_loop then
        return true
      end
      for _, step in pairs(row.steps) do
        if step.on and (step.chance or step.cond) or step.skip or step.rate then
          return true
        end
      end
    end
  end
  return false
end

-- how many steps that are on make no note in this window
local function count_unheard_steps(pattern, window)
  local audible, count = engine.audible(pattern), 0
  for i, row in ipairs(pattern.rows) do
    if audible[i] and row.kind == "note" then
      for _, step in pairs(row.steps) do
        if step.on then
          count = count + 1
        end
      end
    end
  end
  local heard = {}
  local notes = engine.make(pattern, window)
  for _, note in ipairs(notes) do
    local key = note.row.id .. ":" .. note.i
    if not heard[key] then
      heard[key] = true
      count = count - 1
    end
  end
  return count
end

-- what is heard of these notes: each round of a looped region, from its left edge to its right one.
-- nil when there are too many
local function heard_notes(take, notes, length)
  local from, to = engine.visible_part(take)
  local first_round, last_round = 0, 0
  if engine.repeats_source(take) then
    if (to - from) // length * #notes > MOST_NOTES_HEARD then
      return nil
    end
    first_round, last_round = from // length, (to - 1) // length
  end
  local heard = {}
  for round = first_round, last_round do
    for _, n in ipairs(notes) do
      local a, b = n.a + round * length, min(n.b, length) + round * length
      if b > from and a < to then
        heard[#heard + 1] = { a = max(a, from), b = min(b, to), c = n.c, p = n.p, v = n.v }
      end
    end
  end
  return heard
end

local function split_muted(all_notes)
  local notes, muted = {}, 0
  for _, note in ipairs(all_notes) do
    if note.f ~= 0 then
      muted = muted + 1
    else
      notes[#notes + 1] = note
    end
  end
  return notes, muted
end

-- The pattern for what stands in a region now. old: the pattern it had, as much of it as possible
-- stays. -> pattern, result, phase, lead. nil without notes. result: what compare() says, and
--   muted    notes that are left out because they are muted
--   cc       controllers that change
--   hidden   steps of the old pattern that this region does not reach
--   fixed    true: settings of the old pattern are gone
function engine.from_region(take, old, drums)
  local all_notes, others, stop = engine.events(take)
  if not all_notes then
    return nil
  end
  local notes, muted = split_muted(all_notes)
  local length, ticks = stop.t, engine.ticks_per_quarter(take)
  local controllers = old and engine.owned_events(old, others) or {}

  -- 1. the old pattern with other steps
  local hidden = 0
  if old and old.w and math.abs(old.w.eff - ticks) < 1e-6 then
    local _, phase, lead = engine.check(take, old)
    local window = { phase = phase, len = length, eff = ticks, stop = old.w.stop, lead = lead }
    hidden = count_unheard_steps(old, window)
    local adapted = engine.copy(old)
    local result, wrong_controllers = adapt(adapted, window, notes, controllers)
    if
      result
      and wrong_controllers == 0
      and result.lost + result.extra == 0
      and result.loud == 0
      and result.far <= engine.INAUDIBLE_TICKS
    then
      result.muted, result.cc = muted, 0
      return adapted, result, phase, lead
    end
  end

  -- 2. a new pattern
  local pattern, result = engine.fit(notes, length, ticks, old, drums)
  if not pattern then
    return nil
  end
  result.muted, result.cc, result.hidden = muted, 0, hidden
  result.fixed = old and has_live_settings(old) or false
  local window = engine.plan(take, pattern, 0, nil, true)
  if old then
    -- the automation rows of the old pattern
    local own = { phase = 0, len = length, eff = ticks, stop = window.stop }
    local own_notes = engine.make(pattern, own)
    local _, wrong_controllers = adapt(pattern, own, own_notes, controllers)
    result.cc = wrong_controllers
  end
  local before = heard_notes(take, notes, length)
  local new_notes = engine.make(pattern, window)
  local after = heard_notes(take, new_notes, window.len)
  if before and after then
    local heard = compare(before, after, TICKS_PER_QUARTER / ticks, pattern.rate / 2)
    result.lost, result.extra = max(result.lost, heard.lost), max(result.extra, heard.extra)
    if result.moved == 0 then
      result.moved, result.far, result.loud = heard.moved, heard.far, heard.loud
    end
  end
  return pattern, result, 0
end
