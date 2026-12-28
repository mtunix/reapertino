-- What the step sequencer does to a pattern: values of steps, rows, the length, copying, dice, the
-- user's own patterns, the preview as a MIDI file. No window and no region here: everything works on
-- the table of a pattern (described in reapertino_pattern.lua), so a test can check it without a
-- mouse. The window is reapertino_panel_steps.lua.
--
-- Use: local edit = dofile("reapertino_pattern_edit.lua")(engine)
-- Functions that change something return true when something is new.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

return function(engine)
  local edit = {}
  local MOST_STEPS = engine.MOST_STEPS

  -- ---------------- Edit modes ----------------
  --
  -- What a line of the grid shows and changes. Most of them are a value of a step of the same name

  -- automation: also for rows that write controllers; automation_title: what it is called there
  edit.MODES = {
    { id = "on", title = "On/Off", automation = true },
    { id = "vel", title = "Velocity", automation = true, automation_title = "Value" },
    { id = "gate", title = "Gate" },
    { id = "tie", title = "Tie", automation = true },
    { id = "note", title = "Note" },
    { id = "oct", title = "Octave" },
    { id = "loop", title = "Loop", automation = true },
    { id = "rep", title = "Repeat" },
    { id = "chance", title = "Chance", automation = true },
    { id = "off", title = "Offset", automation = true },
    { id = "rate", title = "Step Rate", automation = true },
    { id = "skip", title = "Skip", automation = true },
  }
  edit.MODE = {} -- [id] = its entry in MODES
  for _, mode in ipairs(edit.MODES) do
    edit.MODE[mode.id] = mode
  end

  -- modes with two states instead of a value
  edit.IS_SWITCH = { on = true, tie = true, skip = true }

  -- the subrows that open first under a row
  edit.FIRST_SUBROWS = {
    note = { "vel", "gate", "note", "rep" },
    automation = { "vel", "chance", "off" },
  }

  -- all step rates in ticks, the slowest first. The value of the mode "rate" is a place in this list
  edit.RATE_SCALE = {}
  for _, rate in ipairs(engine.RATES) do
    table.insert(edit.RATE_SCALE, rate.ticks)
  end
  table.sort(edit.RATE_SCALE, function(a, b)
    return a > b
  end)
  local PLACE_OF_RATE = {}
  for place, ticks in ipairs(edit.RATE_SCALE) do
    PLACE_OF_RATE[ticks] = place
  end

  function edit.has_mode(row, mode)
    return row.kind == "note" or edit.MODE[mode].automation or false
  end

  function edit.mode_title(row, mode)
    local entry = edit.MODE[mode]
    if row and row.kind ~= "note" and entry.automation_title then
      return entry.automation_title
    end
    return entry.title
  end

  -- the value of a step that a mode changes: automation has "val" where notes have a velocity
  local function field_of(row, mode)
    if mode == "vel" and row.kind ~= "note" then
      return "val"
    end
    return mode
  end
  edit.field_of = field_of

  -- ---------------- Values of a step ----------------
  --
  -- A number for every mode: 0 or 1 for switches, the place in RATE_SCALE for a step rate

  function edit.get_value(pattern, row, mode, i)
    if edit.IS_SWITCH[mode] then
      return engine.get(row, i, mode) and 1 or 0
    end
    if mode == "rate" then
      return PLACE_OF_RATE[engine.get(row, i, "rate") or engine.row_rate(pattern, row)]
    end
    return engine.get(row, i, field_of(row, mode))
  end

  -- -> lowest, highest value. Notes stay on the keyboard
  function edit.value_range(row, mode)
    if edit.IS_SWITCH[mode] then
      return 0, 1
    elseif mode == "rate" then
      return 1, #edit.RATE_SCALE
    elseif mode == "note" then
      return max(-24, -row.num), min(24, 127 - row.num)
    elseif mode == "oct" then
      return max(-4, -(row.num // 12)), min(4, (127 - row.num) // 12)
    end
    local field = engine.FIELD[field_of(row, mode)]
    return field.low, field.high
  end

  function edit.set_value(pattern, row, mode, i, value)
    local low, high = edit.value_range(row, mode)
    value = max(low, min(high, floor(value + 0.5)))
    if edit.IS_SWITCH[mode] then
      return engine.put(row, i, mode, value == 1)
    end
    if mode == "rate" then
      local ticks = edit.RATE_SCALE[value]
      if ticks == engine.row_rate(pattern, row) then
        ticks = nil
      end
      return engine.put(row, i, "rate", ticks)
    end
    local new = engine.put(row, i, field_of(row, mode), value)
    if new and (mode == "note" or mode == "oct") and value ~= 0 then
      row.melodic = true
    end
    return new
  end

  -- the pitch that a step plays
  function edit.step_pitch(row, i)
    local up = engine.get(row, i, "note") + 12 * engine.get(row, i, "oct")
    return engine.fold_pitch(row.num + up)
  end

  -- a value as it is written on a step
  function edit.value_text(pattern, row, mode, i)
    if mode == "rate" then
      return engine.RATE_NAME[engine.get(row, i, "rate") or engine.row_rate(pattern, row)]
    end
    if mode == "note" then
      return engine.pitch_name(edit.step_pitch(row, i))
    end
    local value = edit.get_value(pattern, row, mode, i)
    if (mode == "off" or mode == "oct") and value > 0 then
      return "+" .. value
    end
    return tostring(value)
  end

  function edit.value_unit(mode)
    return (mode == "gate" or mode == "chance" or mode == "off") and "%" or ""
  end

  -- the long step (tied steps) that step i belongs to. -> its first and its last step
  function edit.long_step(pattern, row, i)
    local steps, loop_start = row.steps, engine.first_step(row)
    local loop_end = engine.last_step(pattern, row)
    local first, last = i, i
    while first > 1 and first ~= loop_start and steps[first - 1] and steps[first - 1].tie do
      first = first - 1
    end
    while last < pattern.len and last ~= loop_end and steps[last] and steps[last].tie do
      last = last + 1
    end
    return first, last
  end

  -- ---------------- All steps of a row ----------------
  --
  -- What the buttons of the row headers do. They work on the steps in the loop of the row

  -- one more or one less (by = 1 or -1) for each step. Switches: all on or all off
  function edit.nudge_row(pattern, row, mode, by)
    if not edit.has_mode(row, mode) then
      return false
    end
    local first, last = engine.first_step(row), engine.last_step(pattern, row)
    if mode == "loop" then
      return edit.set_loop(pattern, row, nil, last + by)
    end
    if mode == "tie" then
      last = last - 1 -- there is nothing behind the last one
    end
    local new = false
    for i = first, last do
      local changed
      if edit.IS_SWITCH[mode] then
        changed = engine.put(row, i, mode, by > 0)
      else
        local value = edit.get_value(pattern, row, mode, i)
        changed = edit.set_value(pattern, row, mode, i, value + by)
      end
      new = new or changed
    end
    return new
  end

  -- a drag: all from where they were at its beginning. starts: {[i] = value}
  function edit.shift_values(pattern, row, starts, mode, by)
    local new = false
    for i, value in pairs(starts) do
      if edit.set_value(pattern, row, mode, i, value + by) then
        new = true
      end
    end
    return new
  end

  -- mode nil: everything
  function edit.clear_row(row, mode)
    if not mode then
      if not next(row.steps) then
        return false
      end
      row.steps = {}
      return true
    end
    if mode == "loop" then
      if not row.a and not row.b then
        return false
      end
      row.a, row.b = nil, nil
      return true
    end
    if not edit.has_mode(row, mode) then
      return false
    end
    local new = false
    for i in pairs(engine.copy(row.steps)) do
      if engine.put(row, i, field_of(row, mode), nil) then
        new = true
      end
    end
    return new
  end

  -- is there something to clear?
  function edit.has_values(row, mode)
    if mode == "loop" then
      return row.a ~= nil or row.b ~= nil
    end
    local field = field_of(row, mode)
    for _, step in pairs(row.steps) do
      if step[field] then
        return true
      end
    end
    return false
  end

  -- mode nil: whole steps
  function edit.rotate_row(pattern, row, by, mode)
    if mode == "tie" or mode == "loop" then
      return false
    end
    local first, last = engine.first_step(row), engine.last_step(pattern, row)
    local count = last - first + 1
    if count < 2 then
      return false
    end
    local before = engine.copy(row.steps)
    local new = false
    for i = first, last do
      local step = before[first + (i - first - by) % count]
      if mode then
        local field = field_of(row, mode)
        if engine.put(row, i, field, step and step[field] or nil) then
          new = true
        end
      else
        if step or before[i] then
          new = true
        end
        row.steps[i] = step and engine.copy(step) or nil
      end
    end
    return new
  end

  -- The steps that a row plays; nil: as it is
  function edit.set_loop(pattern, row, first, last)
    first = max(1, min(pattern.len, first or engine.first_step(row)))
    last = max(1, min(pattern.len, last or engine.last_step(pattern, row)))
    if first > last then
      first, last = last, first
    end
    -- the ends of the pattern are left out, so the loop grows with it
    local a, b = nil, nil
    if first > 1 then
      a = first
    end
    if last < pattern.len then
      b = last
    end
    if row.a == a and row.b == b then
      return false
    end
    row.a, row.b = a, b
    return true
  end

  -- a mono pattern has one step at a time in a column: step i of this row silences the other rows
  function edit.silence_other_rows(pattern, row, i)
    if not pattern.mono then
      return
    end
    for _, other in ipairs(pattern.rows) do
      if other ~= row and other.kind == "note" then
        engine.put(other, i, "on", false)
      end
    end
  end

  -- ---------------- Dice ----------------

  -- What the dice do in each edit mode; the user changes it in the window of the dice. how:
  --   "chance"   for switches: on in so many percent of the steps
  --   "range"    between two values, low and high
  --   "near"     around the value it has, by so many percent of it
  edit.dice = {}
  for _, mode in ipairs(edit.MODES) do
    edit.dice[mode.id] = {
      how = edit.IS_SWITCH[mode.id] and "chance" or "range",
      chance = mode.id == "on" and 50 or 25,
      near = 25,
    }
  end
  local DICE_RANGES = {
    vel = { 40, 127 },
    gate = { 25, 100 },
    note = { -12, 12 },
    oct = { -1, 1 },
    rep = { 1, 4 },
    chance = { 25, 100 },
    off = { -25, 25 },
    rate = { PLACE_OF_RATE[480], PLACE_OF_RATE[120] },
  }
  for mode, range in pairs(DICE_RANGES) do
    edit.dice[mode].low, edit.dice[mode].high = range[1], range[2]
  end

  local function rolled_value(pattern, row, mode, i)
    local dice = edit.dice[mode]
    local low, high = edit.value_range(row, mode)
    if dice.how == "near" then
      local value = edit.get_value(pattern, row, mode, i)
      local whole = mode == "vel" and value or high - low
      local reach = max(1, floor(whole * dice.near / 100 + 0.5))
      return math.random(max(low, value - reach), min(high, value + reach))
    end
    local from = max(low, min(high, dice.low))
    local to = max(low, min(high, dice.high))
    return math.random(min(from, to), max(from, to))
  end

  -- only: {[i] = true}, nil: all steps in the loop of the row
  function edit.randomize_row(pattern, row, mode, only)
    if not edit.has_mode(row, mode) then
      return false
    end
    if mode == "loop" then
      local a, b = math.random(1, pattern.len), math.random(1, pattern.len)
      return edit.set_loop(pattern, row, min(a, b), max(a, b))
    end
    local loop_end = engine.last_step(pattern, row)
    local first, last = engine.first_step(row), loop_end
    if only then
      first, last = 1, pattern.len
    end
    local new = false
    for i = first, last do
      if not only or only[i] then
        local changed = false
        if not edit.IS_SWITCH[mode] then
          local value = rolled_value(pattern, row, mode, i)
          changed = edit.set_value(pattern, row, mode, i, value)
        elseif mode ~= "tie" or i ~= loop_end then
          changed = engine.put(row, i, mode, math.random(1, 100) <= edit.dice[mode].chance)
        end
        new = new or changed
      end
    end
    return new
  end

  -- ---------------- The rows of a pattern ----------------

  -- Longer: its steps come again, unless something waits there from before
  function edit.set_length(pattern, length)
    if length == pattern.len or length < 1 or length > MOST_STEPS then
      return false
    end
    local before, something_waits = pattern.len, false
    for _, row in ipairs(pattern.rows) do
      for i in pairs(row.steps) do
        if i > before then
          something_waits = true
        end
      end
    end
    pattern.len = length
    for _, row in ipairs(pattern.rows) do
      if length > before and not something_waits then
        for i = before + 1, length do
          local step = row.steps[(i - 1) % before + 1]
          row.steps[i] = step and engine.copy(step) or nil
        end
      end
      if row.b and row.b >= length then
        row.b = nil
      end
      if row.a and row.a > length then
        row.a = nil
      end
    end
    return true
  end

  -- all rows of notes. false and nothing changed when one of them would leave the keyboard
  function edit.transpose(pattern, by)
    local any = false
    for _, row in ipairs(pattern.rows) do
      if row.kind == "note" then
        if row.num + by < 0 or row.num + by > 127 then
          return false
        end
        any = true
      end
    end
    for _, row in ipairs(pattern.rows) do
      if row.kind == "note" then
        row.num = row.num + by
        -- they were about the old note
        row.name, row.icon = nil, nil
      end
    end
    return any
  end

  -- -> {[id] = true} of the rows without a step that is on, and whether there are any
  function edit.unused_rows(pattern)
    local ids, any = {}, false
    for _, row in ipairs(pattern.rows) do
      local used = false
      for _, step in pairs(row.steps) do
        used = used or step.on
      end
      if not used then
        ids[row.id] = true
        any = true
      end
    end
    return ids, any
  end

  -- -> place, row
  function edit.find_row(pattern, id)
    for i, row in ipairs(pattern.rows) do
      if row.id == id then
        return i, row
      end
    end
  end

  -- ids: {[id] = true}
  function edit.remove_rows(pattern, ids)
    for i = #pattern.rows, 1, -1 do
      if ids[pattern.rows[i].id] then
        table.remove(pattern.rows, i)
      end
    end
  end

  function edit.move_row(pattern, from, to)
    if from == to or not pattern.rows[from] or to < 1 or to > #pattern.rows then
      return false
    end
    table.insert(pattern.rows, to, table.remove(pattern.rows, from))
    return true
  end

  -- how: "up" or "down" = by pitch, or "name". Automation comes last; equal ones keep their order
  function edit.sort_rows(pattern, how)
    local place = {}
    for i, row in ipairs(pattern.rows) do
      place[row] = i
    end
    table.sort(pattern.rows, function(x, y)
      if (x.kind == "note") ~= (y.kind == "note") then
        return x.kind == "note"
      end
      if how == "name" then
        local a = edit.row_name(pattern, x):lower()
        local b = edit.row_name(pattern, y):lower()
        if a ~= b then
          return a < b
        end
      elseif x.num ~= y.num then
        if how == "up" then
          return x.num < y.num
        end
        return x.num > y.num
      end
      return place[x] < place[y]
    end)
  end

  -- note_name: function(pitch, channel from 0) -> the name that the track gives to this note, or nil
  function edit.row_name(pattern, row, note_name)
    if row.name and row.name ~= "" then
      return row.name
    end
    if row.kind == "cc" then
      return engine.CONTROLLER_NAMES[row.num] or "CC " .. row.num
    elseif row.kind == "bend" then
      return "Pitch Bend"
    elseif row.kind == "press" then
      return "Channel Pressure"
    end
    if row.melodic then
      return "Melodic: " .. engine.pitch_name(row.num)
    end
    local name = note_name and note_name(row.num, engine.channel(pattern, row) - 1)
    if not name and pattern.drums then
      name = engine.DRUM_NAMES[row.num]
    end
    return name or engine.pitch_name(row.num)
  end

  -- which notes and controllers have a row. -> {[pitch, "cc" and number, "bend" or "press"] = row}
  function edit.assigned_rows(pattern)
    local rows = {}
    for _, row in ipairs(pattern.rows) do
      if row.kind == "note" then
        rows[row.num] = row
      elseif row.kind == "cc" then
        rows["cc" .. row.num] = row
      else
        rows[row.kind] = row
      end
    end
    return rows
  end

  -- ---------------- Copying ----------------

  -- a block of steps, without its place: rows from..to, steps first..last
  function edit.copy_steps(pattern, from, to, first, last)
    local block = { rows = {}, height = to - from + 1, width = last - first + 1 }
    for k = from, to do
      local row = pattern.rows[k]
      local copied = { is_note = row.kind == "note", steps = {} }
      for i = first, last do
        copied.steps[i - first + 1] = engine.copy(row.steps[i]) or false
      end
      block.rows[k - from + 1] = copied
    end
    return block
  end

  -- row, first: where its upper left corner goes. Notes only go into rows of notes, automation only
  -- into automation
  function edit.paste_steps(pattern, block, row, first)
    for k = 1, block.height do
      local target, copied = pattern.rows[row + k - 1], block.rows[k]
      if target and (target.kind == "note") == copied.is_note then
        for i = 1, block.width do
          local place = first + i - 1
          if place <= pattern.len then
            local step = copied.steps[i] and engine.copy(copied.steps[i]) or nil
            local before = target.steps[place]
            -- without a rate of its own a step takes the one of its place
            if step and not step.rate and before then
              step.rate = before.rate
            end
            target.steps[place] = step
            if step and (step.note or step.oct) then
              target.melodic = true
            end
          end
        end
      end
    end
  end

  function edit.clear_steps(pattern, from, to, first, last)
    for k = from, to do
      for i = first, last do
        pattern.rows[k].steps[i] = nil
      end
    end
  end

  local ROW_SETTINGS = { "rate", "mode", "a", "b", "ch", "slide" }
  -- copied: another row; settings_only: not its steps
  function edit.paste_row(pattern, row, copied, settings_only)
    if (row.kind == "note") ~= (copied.kind == "note") then
      return
    end
    for _, name in ipairs(ROW_SETTINGS) do
      row[name] = copied[name]
    end
    if row.b and row.b >= pattern.len then
      row.b = nil
    end
    if row.a and row.a > pattern.len then
      row.a = nil
    end
    if settings_only then
      return
    end
    row.steps = engine.copy(copied.steps)
    if copied.melodic then
      row.melodic = true
    elseif not row.melodic then
      for i in pairs(engine.copy(row.steps)) do
        engine.put(row, i, "note", 0)
        engine.put(row, i, "oct", 0)
      end
    end
  end

  -- a copy of a row as a new one at this place
  function edit.insert_copy(pattern, copied, place)
    pattern.ids = pattern.ids + 1
    local row = engine.copy(copied)
    row.id = pattern.ids
    if row.b and row.b >= pattern.len then
      row.b = nil
    end
    table.insert(pattern.rows, place, row)
    return row
  end

  -- the closest note that has no row yet, upwards first; in a drum pattern only those with a name
  local function next_free_note(pattern, pitch)
    local assigned = edit.assigned_rows(pattern)
    local function is_free(p)
      return not assigned[p] and (not pattern.drums or engine.DRUM_NAMES[p])
    end
    for p = pitch + 1, 127 do
      if is_free(p) then
        return p
      end
    end
    for p = pitch - 1, 0, -1 do
      if is_free(p) then
        return p
      end
    end
  end

  local function next_free_controller(pattern, number)
    local assigned = edit.assigned_rows(pattern)
    local next_one = number
    repeat
      next_one = next_one % 119 + 1
    until not assigned["cc" .. next_one] or next_one == number
    return next_one
  end

  -- The same row below, on the next note or controller. -> the new row, nil when there is no other
  function edit.duplicate_row(pattern, place)
    local original = pattern.rows[place]
    local row = edit.insert_copy(pattern, original, place + 1)
    row.name, row.icon, row.color = nil, nil, nil
    local number
    if original.kind == "note" then
      number = next_free_note(pattern, original.num)
    elseif original.kind == "cc" then
      number = next_free_controller(pattern, original.num)
    end
    if not number then
      table.remove(pattern.rows, place + 1)
      return nil
    end
    row.num = number
    return row
  end

  -- ---------------- The user's own patterns ----------------
  --
  -- Data/ReaPertino/patterns.tsv, one in a line: "pattern" or "template", name, text

  local FOLDER = r.GetResourcePath() .. "/Data/ReaPertino"
  local FILE = FOLDER .. "/patterns.tsv"

  -- Every line of the file as {line, and for a pattern kind, name, text}. Also those this program
  -- cannot read: a newer one may have written them, they are written back as they are
  local function read_file()
    local entries, file = {}, io.open(FILE, "rb")
    if not file then
      return entries
    end
    for line in file:lines() do
      local entry = { line = line }
      local kind, name, text = line:match("^(%a+)\t([^\t]+)\t([^\r]+)")
      if (kind == "pattern" or kind == "template") and engine.decode(text) then
        entry.kind, entry.name, entry.text = kind, name, text
      end
      entries[#entries + 1] = entry
    end
    file:close()
    return entries
  end

  -- Into a new file first, so a crash never leaves half of it. -> true, or false and why
  local function write_file(entries)
    r.RecursiveCreateDirectory(FOLDER, 0)
    local new_file = FILE .. ".tmp"
    local file, why = io.open(new_file, "wb")
    if not file then
      return false, why
    end
    local ok = true
    for _, entry in ipairs(entries) do
      local line = entry.line or entry.kind .. "\t" .. entry.name .. "\t" .. entry.text
      ok = ok and file:write(line, "\n")
    end
    ok = file:close() and ok
    if not ok then
      os.remove(new_file)
      return false, "the disk may be full"
    end
    return os.rename(new_file, FILE)
  end

  local function all_but(kind, name)
    local entries = {}
    for _, entry in ipairs(read_file()) do
      if entry.kind ~= kind or entry.name ~= name then
        entries[#entries + 1] = entry
      end
    end
    return entries
  end

  -- all patterns and templates in order: {kind, name, text}
  function edit.load_all()
    local entries = {}
    for _, entry in ipairs(read_file()) do
      if entry.kind then
        entries[#entries + 1] = entry
      end
    end
    table.sort(entries, function(a, b)
      if a.kind ~= b.kind then
        return a.kind < b.kind
      end
      local x, y = a.name:lower(), b.name:lower()
      if x ~= y then
        return x < y
      end
      return a.name < b.name
    end)
    return entries
  end

  -- without control characters and spaces at the ends, nil when nothing is left
  function edit.clean_name(name)
    name = name:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", "")
    return name ~= "" and name or nil
  end

  -- kind: "pattern", or "template" (rows without steps). Replaces one of the same name. -> true, or
  -- false and why
  function edit.save(kind, name, pattern)
    name = edit.clean_name(name)
    if not name then
      return false, "it needs a name"
    end
    pattern = engine.copy(pattern)
    pattern.w = nil
    if kind == "template" then
      for _, row in ipairs(pattern.rows) do
        row.steps = {}
      end
    end
    local entries = all_but(kind, name)
    entries[#entries + 1] = { kind = kind, name = name, text = engine.encode(pattern, true) }
    return write_file(entries)
  end

  function edit.delete(kind, name)
    return write_file(all_but(kind, name))
  end

  -- ---------------- The preview: a pattern as a .mid file ----------------

  -- a number as MIDI files write it: 7 bits in a byte, the highest bit says that more follow
  local function variable_length(number)
    local bytes = string.char(number & 127)
    number = number >> 7
    while number > 0 do
      bytes = string.char(number & 127 | 128) .. bytes
      number = number >> 7
    end
    return bytes
  end

  -- notes, controllers: as engine.make() gives them; length in ticks. -> the bytes of the file
  function edit.midi_file(notes, controllers, length, bpm)
    -- at the same tick: ends, controllers, begins
    local ENDS, CONTROLLER, BEGINS = 0, 1, 2
    local events = {}
    local function add(time, kind, place, message)
      events[#events + 1] = { time = time, kind = kind, place = place, message = message }
    end
    for i, event in ipairs(controllers) do
      add(event.t, CONTROLLER, i, event.m)
    end
    for i, note in ipairs(notes) do
      add(note.a, BEGINS, i, string.char(0x90 | note.c, note.p, note.v))
      add(note.b, ENDS, i, string.char(0x80 | note.c, note.p, 0))
    end
    table.sort(events, function(x, y)
      if x.time ~= y.time then
        return x.time < y.time
      end
      if x.kind ~= y.kind then
        return x.kind < y.kind
      end
      return x.place < y.place
    end)

    local microseconds = max(1, min(0xFFFFFF, floor(60000000 / bpm + 0.5))) -- of a quarter
    local track = { "\0\255\81\3" .. string.pack(">I3", microseconds) }
    local before = 0
    for _, event in ipairs(events) do
      track[#track + 1] = variable_length(event.time - before) .. event.message
      before = event.time
    end
    track[#track + 1] = variable_length(max(0, length - before)) .. "\255\47\0"
    local data = table.concat(track)
    -- a file of type 0 with one track
    local head = "MThd" .. string.pack(">I4I2I2I2", 6, 0, 1, engine.TICKS_PER_QUARTER)
    return head .. "MTrk" .. string.pack(">I4", #data) .. data
  end

  -- ---------------- What a conversion does to the notes, in words ----------------

  -- result: from engine.from_region(); foreign: how many controllers of the user are replaced. ->
  -- text, true when nothing is lost
  function edit.conversion_report(result, foreign)
    local changes = {}
    local function add(count, one, many)
      if count == 1 then
        changes[#changes + 1] = one
      elseif count > 1 then
        changes[#changes + 1] = many:format(count)
      end
    end
    local far = floor(result.far + 0.5)
    add(result.lost, "1 note does not fit and is lost", "%d notes do not fit and are lost")
    add(result.extra, "1 note is added", "%d notes are added")
    add(
      result.moved,
      "1 note changes a little (up to " .. far .. " ticks)",
      "%d notes change a little (up to " .. far .. " ticks)"
    )
    add(foreign, "1 controller event is replaced", "%d controller events are replaced")
    add(result.muted or 0, "1 muted note is left out", "%d muted notes are left out")
    add(result.cc or 0, "1 controller event changes", "%d controller events change")
    add(
      result.hidden or 0,
      "1 step that is not heard here is removed",
      "%d steps that are not heard here are removed"
    )
    if result.fixed then
      changes[#changes + 1] = "swing, chance, loops and the like become plain steps"
    end
    if #changes == 0 then
      return result.exact == 1 and "1 note fits exactly." or result.exact .. " notes fit exactly.",
        true
    end
    local text = table.concat(changes, ", ") .. "."
    if result.exact > 0 then
      text = result.exact .. " fit exactly. " .. text
    end
    local only_moved = #changes == 1 and result.moved > 0
    local nobody_hears_it = result.far <= engine.INAUDIBLE_TICKS and (result.loud or 0) == 0
    return text, only_moved and nobody_hears_it
  end

  return edit
end
