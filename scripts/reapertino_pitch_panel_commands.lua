-- What the menus, buttons and keys of the Flex Pitch view do. Each command is one undo step. A part of
-- reapertino_panel_pitch.lua.
local r = reaper
local max, min, abs = math.max, math.min, math.abs

local ITEMS_CHANGED, ALL_CHANGED = 4, -1 -- flags for the undo step
-- percent: so much Steady comes with Correct, unless another amount was chosen. Enough to calm a note,
-- and it still sounds sung
local STEADY_WITH_CORRECT = 30
-- semitones: a note that lies further beside its pitch is "off"
local OFF = 0.2
-- cents: a singer who is less beside the pitch needs no tuning
local TUNING_FROM, TUNING_MOST = 12, 50

return function(panel)
  local U, E, R = panel.ui, panel.engine, panel.region
  local listen, changes, canvas = panel.Listen, panel.Changes, panel.Canvas
  local plural = panel.plural
  local run = {}

  -- ---------------- All selected regions ----------------
  function run.power()
    if not panel.current then
      return
    end
    local was_on = panel.current.doc.set.on
    local name = was_on and "Flex Pitch off" or "Flex Pitch on"
    changes.look_now()
    if changes.must_wait_for_ear("power", name, run.power) then
      return
    end
    if changes.begin(name, true) then
      changes.preview(function(set)
        set.on = not was_on
      end)
      -- preview switches it on
      panel.current.doc.set.on = not was_on
      listen.refresh()
      changes.commit()
    end
  end

  -- is it on, and are all notes corrected?
  function run.is_corrected()
    local set = panel.current and panel.current.doc.set
    return set and set.on and set.correct > 0
  end

  -- the button and Q: all notes to their notes, and back
  function run.correct()
    local current = panel.current
    if not current then
      return
    end
    local was_on, amount = run.is_corrected(), current.amount or 100
    changes.every("correct", was_on and "Pitch correction off" or "Correct pitch", function(set)
      if was_on then
        set.correct = 0
        if not panel.current.calm and set == panel.current.doc.set then
          panel.current.calm = set.steady
        end
        set.steady = 0
      else
        set.correct = max(1, amount)
        if set.steady <= 0 then
          set.steady = panel.current.calm or STEADY_WITH_CORRECT
        end
      end
    end)
  end

  function run.set_scale(root, scale)
    changes.every("scale", "Scale", function(set)
      set.root, set.scale = root or set.root, scale or set.scale
      if not scale and set.scale == "chromatic" then
        set.scale = "major" -- a root alone says nothing
      end
    end)
  end

  -- how far the whole line is beside the pitch in cents, when that is clear; or else 0
  function run.tuning_of(entry)
    local tune = entry and entry.tune
    if not tune or abs(tune) < TUNING_FROM then
      return 0
    end
    return panel.round(max(-TUNING_MOST, min(TUNING_MOST, tune)))
  end

  -- the scale the notes sound like
  function run.use_found_key()
    local key = panel.current and panel.current.key
    if key then
      local name = "Scale " .. E.NAMES[key.root] .. " " .. key.scale
      changes.every("key", name, function(set, _, entry)
        set.root, set.scale = key.root, key.scale
        set.tune = run.tuning_of(entry)
      end)
    end
  end

  function run.toggle_tuning()
    if panel.current then
      local is_on = panel.current.doc.set.tune == 0
      changes.every("tune", "Tuning of the singer", function(set, _, entry)
        set.tune = is_on and run.tuning_of(entry) or 0
      end)
    end
  end

  -- writes what is shown once more, and all others that somebody else has changed
  function run.update()
    if changes.begin("Update Flex Pitch") then
      panel.work.is_changed, panel.work.is_wide, panel.work.is_update = true, true, true
      changes.commit()
    end
  end

  function run.clear()
    changes.look_now()
    local entries = panel.entries
    if not panel.current and #entries == 0 then
      return
    end
    panel.work, panel.drag = nil, nil
    local name = plural(#entries, "Remove Flex Pitch from region", "Remove Flex Pitch from regions")
    local why
    U.change(name, function()
      local is_done = false
      for _, entry in ipairs(entries) do
        if entry.is_due then
          listen.read(entry)
        end
        if entry.doc then
          local ok, fault = R.clear(entry.doc)
          is_done = is_done or ok
          why = why or fault
        end
      end
      return is_done
    end, ITEMS_CHANGED)
    if why then
      U.say(why, true, 6)
    end
    panel.signature = nil
  end

  function run.make_midi()
    if not panel.is_ready() then
      return
    end
    local current, why = panel.current, nil
    U.change("Create MIDI track from notes", function()
      local ok
      ok, why = R.midi(current.doc, current.notes, current.track)
      return ok
    end, ALL_CHANGED)
    if why then
      U.say(why, true, 6)
    end
  end

  -- shows the next entry (1) or the one before (-1) that has notes
  function run.show_next(direction)
    changes.flush()
    local entries, number = panel.entries, panel.shown
    if #entries < 2 then
      return
    end
    for _ = 1, #entries do
      number = (number + direction - 1) % #entries + 1
      if entries[number].is_due then
        listen.read(entries[number])
      end
      if not entries[number].no then
        break
      end
    end
    listen.show(number)
  end

  -- ---------------- Selected notes ----------------
  function run.set_to_perfect()
    changes.once("Set %s to perfect pitch", E.perfect)
  end

  function run.leave_as_sung()
    changes.once("Leave %s as sung", function(_, note)
      E.as_sung(note)
    end)
  end

  function run.reset()
    changes.once("Reset %s", function(_, note)
      E.reset(note)
    end)
  end

  function run.take_vibrato_out()
    changes.once("Take vibrato out of %s", function(_, note)
      E.change(note, "vib", 0)
    end)
  end

  function run.reset_all()
    changes.look_now()
    if changes.begin("Reset all notes") then
      changes.preview(function(_, notes)
        for _, note in ipairs(notes) do
          E.reset(note)
        end
      end)
      changes.commit()
    end
  end

  -- Moves the selected notes up or down: steps of the scale, or cents when is_fine
  function run.nudge(by, is_fine)
    local count = #changes.selected_notes()
    if count == 0 then
      return
    end
    local name = plural(count, "Move note", "Move notes")
    if panel.work and panel.work.nudged and panel.work.is_fine ~= is_fine then
      changes.commit() -- cents and steps of the scale cannot be added
    end
    if not (panel.work and panel.work.nudged) then
      if not changes.begin(name) then
        return
      end
      panel.work.nudged, panel.work.by, panel.work.is_fine = true, 0, is_fine
    end
    local work = panel.work
    work.by = work.by + by
    work.name = plural(#changes.selected_notes(), "Move note", "Move notes")
    local total = work.by
    changes.preview(function(set, notes)
      for i in pairs(work.picked) do
        local note, pitch = notes[i], nil
        if is_fine then
          pitch = E.goal(set, note) + total / 100
        else
          pitch = E.target(set, note)
          for _ = 1, abs(total) do
            pitch = E.step(set, pitch, total > 0 and 1 or -1)
          end
        end
        E.put(note, pitch)
      end
    end)
    work.time = r.time_precise()
  end

  -- shows what fn(notes) does, which cuts or joins notes, and writes it. number: of the note that is
  -- selected then. fault: what is said when fn gives false
  local function change_numbers(fn, number, fault)
    local ok
    changes.preview(function(_, notes)
      ok = fn(notes)
      return ok
    end, true)
    if ok then
      local note = panel.current.notes[number]
      panel.selected, panel.last = { [note] = true }, note
      changes.commit()
    else
      changes.cancel()
      U.say(fault, true, 5)
    end
  end

  -- cuts the note at this time of the project
  function run.split(time)
    local current = panel.current
    local place = current.doc.fold(current.doc.place(time))
    local number = E.at(current.notes, place)
    if not number or not changes.begin("Split note") then
      return
    end
    local measure = listen.measure(current)
    change_numbers(function(notes)
      return E.split(notes, number, place, measure)
    end, number + 1, "There is no room for a cut here.")
  end

  -- joins all from the first selected note to the last one. One alone is joined with the next one
  function run.join()
    local numbers = changes.selected_notes()
    if #numbers == 0 then
      return
    end
    local first, last = numbers[1], numbers[#numbers]
    if first == last then
      last = first + 1
    end
    if not panel.current.notes[last] or not changes.begin("Join notes") then
      return
    end
    local measure = listen.measure(panel.current)
    change_numbers(function(notes)
      for _ = first, last - 1 do
        if not E.join(notes, first, measure) then
          return false
        end
      end
      return true
    end, first, "These notes are too far apart.")
  end

  -- ---------------- Selecting notes ----------------
  -- all notes for which fn(set, note) is true
  local function select_notes(fn)
    panel.selected = {}
    local current = panel.current
    for _, note in ipairs(current and current.notes or {}) do
      if fn(current.doc.set, note) then
        panel.selected[note] = true
      end
    end
    U.dirty = true
  end

  function run.select_all()
    select_notes(function()
      return true
    end)
    if panel.current then
      panel.last = panel.current.notes[1]
    end
  end

  function run.select_off()
    select_notes(function(set, note)
      return abs(E.beside(set, note, true)) > OFF
    end)
  end

  -- every note on the pitch of the last one: A2, A2, A2 ...
  function run.select_same()
    if panel.last then
      local name = E.named(panel.current.doc.set, panel.last)
      select_notes(function(set, note)
        return E.named(set, note) == name
      end)
    end
  end

  function run.deselect_all()
    panel.selected = {}
  end

  local function number_of(wanted)
    local number
    for i, note in ipairs(panel.current.notes) do
      if note == wanted then
        number = i
      end
    end
    return number
  end

  -- the number of the last note that has begun at the playhead, or 1
  local function number_at_playhead()
    local doc, number = panel.current.doc, 1
    local place = doc.fold(doc.place(panel.playhead()))
    for i, note in ipairs(panel.current.notes) do
      if note.a <= place then
        number = i
      end
    end
    return number
  end

  -- the arrow keys left (-1) and right (1): from note to note
  function run.step(direction)
    if not panel.current or #panel.current.notes == 0 then
      return
    end
    local notes = panel.current.notes
    local number = number_of(panel.last)
    number = number and number + direction or number_at_playhead()
    local note = notes[max(1, min(#notes, number))]
    panel.selected, panel.last = { [note] = true }, note
    canvas.show_note(note)
    U.dirty = true
  end

  return run
end
