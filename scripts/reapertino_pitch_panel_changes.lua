-- Changes of the Flex Pitch view: from the first move of the mouse to the undo step. A part of
-- reapertino_panel_pitch.lua.
--
-- A drag:      begin, then preview for each move, then commit (or cancel).
-- A command:   changes.once for the selected notes, changes.every for all selected regions.
local r = reaper

local ITEMS_CHANGED = 4 -- a flag for the undo step

return function(panel)
  local U, E, R = panel.ui, panel.engine, panel.region
  local listen, copy = panel.Listen, panel.copy
  local changes = {}

  -- ---------------- Small steps ----------------
  -- the numbers of the selected notes, in order
  function changes.selected_notes()
    local numbers = {}
    for i, note in ipairs(panel.current and panel.current.notes or {}) do
      if panel.selected[note] then
        numbers[#numbers + 1] = i
      end
    end
    return numbers
  end

  -- back to how it was when the work began
  local function restore(work)
    local current = panel.current
    current.doc.set, current.notes = copy(work.set), work.notes
    local selected, last = listen.find_again(panel.selected, panel.last)
    panel.selected, panel.last = selected, last or panel.last
    listen.refresh()
  end

  -- writes one entry. True, or false and why not
  local function store(entry)
    local why = R.blocked(entry.doc)
    if why then
      return false, why
    end
    entry.doc.notes = entry.notes
    return R.write(entry.doc, listen.make_curve(entry), entry.track)
  end

  -- ---------------- Writing ----------------
  -- does the change with one entry and writes it. True, or false and why not
  local function change_entry(entry, work)
    local is_shown = entry == panel.current
    if not is_shown and entry.is_due then
      listen.read(entry)
    end
    if work.is_update and not (entry.doc and entry.doc.changed) then
      return false -- only what needs it, each with its own settings
    end
    if entry.no or not entry.doc or not entry.is_ready then
      return false, entry.no
    end
    if not is_shown and not work.is_update then
      work.fn(entry.doc.set, entry.notes, entry)
      entry.doc.set.on = panel.current.doc.set.on
    end
    return store(entry)
  end

  -- left_out: a list of {name, why}
  local function say_left_out(left_out)
    local first = left_out[1]
    if #panel.entries == 1 then
      U.say(first.why, true, 6)
      return
    end
    local text = ('Left out: "%s". %s'):format(first.name, first.why)
    if #left_out > 1 then
      text = text .. " And " .. #left_out - 1 .. " more."
    end
    U.say(text, true, 10)
  end

  -- writes what is shown now, as one undo step
  function changes.commit()
    local work, current = panel.work, panel.current
    panel.work = nil
    if not work or not current then
      return
    end
    U.dirty = true
    local is_same = E.text(current.doc.set, current.notes) == E.text(work.set, work.notes)
    if not work.is_changed or not work.is_wide and is_same then
      restore(work)
      return
    end
    local left_out, is_done = {}, false
    U.change(work.name, function()
      for _, entry in ipairs(panel.entries) do
        if entry == current or work.is_wide then
          local ok, why = change_entry(entry, work)
          if ok then
            is_done = true
          elseif why then
            left_out[#left_out + 1] = { name = entry.name or "?", why = why }
          end
        end
      end
      return is_done
    end, ITEMS_CHANGED)
    if #left_out > 0 then
      if #panel.entries == 1 then
        restore(work)
      end
      say_left_out(left_out)
    end
    panel.signature = nil
  end

  function changes.cancel()
    local work = panel.work
    panel.work, panel.drag, U.mouse.held = nil, nil, nil
    if work and panel.current then
      restore(work)
    end
    U.dirty = true
  end

  -- What the arrow keys moved waits a moment, so that many presses are one undo step. Writes it now
  function changes.flush()
    if panel.work and panel.work.nudged then
      changes.commit()
    end
  end

  -- ---------------- A change that is shown but not written ----------------
  -- is_wide: for all entries. Then it does not matter that the shown one is locked. False: it is not
  -- possible now
  function changes.begin(name, is_wide)
    changes.flush()
    if panel.work or not panel.is_ready() then
      return false
    end
    local current = panel.current
    local why = R.blocked(current.doc)
    if why and not (is_wide and #panel.entries > 1) then
      U.say(why, true, 6)
      return false
    end
    local work = {
      name = name,
      set = copy(current.doc.set),
      notes = E.copy(current.notes),
      is_wide = is_wide,
      picked = {},
    }
    for i, note in ipairs(current.notes) do
      if panel.selected[note] then
        work.picked[i] = true
      end
      if note == panel.last then
        work.last = i
      end
    end
    panel.work = work
    return true
  end

  -- Shows fn(set, notes, entry) done to what there was when the work began. It gets copies, and gives
  -- false when nothing has changed. The numbers of the notes stay those of the beginning, but when fn
  -- cuts or joins notes (has_new_numbers) it cannot be told which ones are selected
  function changes.preview(fn, has_new_numbers)
    local work, current = panel.work, panel.current
    current.doc.set, current.notes = copy(work.set), E.copy(work.notes)
    if not has_new_numbers then
      panel.selected, panel.last = {}, nil
      for i, note in ipairs(current.notes) do
        note.body = work.notes[i].body -- or it had to be made again for each move of the mouse
        if work.picked[i] then
          panel.selected[note] = true
        end
        if work.last == i then
          panel.last = note
        end
      end
    end
    if fn(current.doc.set, current.notes, current) ~= false then
      work.is_changed = true
    end
    -- whoever changes something wants to hear it
    current.doc.set.on = true
    work.fn = fn
    listen.refresh()
  end

  -- ---------------- Commands ----------------
  -- The regions that are selected at this moment: a command must not wait for the next look at the
  -- project. What is kept is not the plain signature, so the next look reads them once more
  function changes.look_now()
    panel.signature = listen.look()
  end

  -- While the ear is busy a command waits, and is done as soon as all is heard. Given again it is taken
  -- back. True when it has to wait. name: for "Listening ..., then <name>"
  function changes.must_wait_for_ear(id, name, fn)
    if not listen.is_waiting() then
      return false
    end
    local is_again = panel.pending and panel.pending.id == id
    panel.pending = nil
    if not is_again then
      panel.pending = { id = id, name = name, fn = fn }
    end
    U.dirty = true
    return true
  end

  -- a command for all selected regions. fn: see preview
  function changes.every(id, name, fn)
    changes.look_now()
    local must_wait = changes.must_wait_for_ear(id, name, function()
      changes.every(id, name, fn)
    end)
    if not must_wait and changes.begin(name, true) then
      changes.preview(fn)
      changes.commit()
    end
  end

  -- a command for the selected notes. name: with %s for "note" or "notes". fn(set, note)
  function changes.once(name, fn)
    changes.look_now()
    local numbers = changes.selected_notes()
    if #numbers == 0 or not changes.begin(name:format(panel.plural(#numbers, "note", "notes"))) then
      return
    end
    changes.preview(function(set, notes)
      for _, i in ipairs(numbers) do
        fn(set, notes[i])
      end
    end)
    changes.commit()
  end

  -- each round: writes what the arrow keys moved when no more keys come
  function changes.write_nudged(seconds)
    local work = panel.work
    if work and work.nudged and r.time_precise() - work.time > seconds then
      changes.commit()
    end
  end

  -- does it in the project the regions belong to: another tab may be in front by now
  changes.in_own_project = panel.shared.home

  return changes
end
