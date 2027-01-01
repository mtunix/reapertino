-- What the Flex Pitch view shows: it reads the selected regions and lets the ear listen to them, a
-- little in each round. A part of reapertino_panel_pitch.lua.
local r = reaper
local floor, max, min, huge = math.floor, math.max, math.min, math.huge

-- seconds beside the region that are heard as well, for trimming
local HEARD_BESIDE = 2
local SHORTEST_STEP = 0.001 -- seconds

local SEVERAL_NOTES = "Several notes seem to sound at once here. "
  .. "Flex Pitch is for one voice or one instrument that plays single notes."
local NO_NOTES = "No notes found here. "
  .. "Flex Pitch is for singing and for instruments that play single notes."

return function(panel)
  local U, E, R, ear = panel.ui, panel.engine, panel.region, panel.ear
  local view = panel.view
  local listen = {}

  -- What the ear works on, for each sound: {job, from, to = what is heard of the source, is_alone}
  local job_of = {}
  -- [sound] = true: the user says that it is one voice, whatever the ear thinks
  local is_alone = {}

  -- ---------------- One entry ----------------
  -- the correction, for what its notes and settings say now
  function listen.make_curve(entry)
    entry.curve = E.curve(entry.track, entry.notes, entry.doc.set)
    return entry.curve
  end

  -- after any change of the shown entry
  function listen.refresh()
    panel.serial = panel.serial + 1
    U.dirty = true
    if panel.is_ready() then
      listen.make_curve(panel.current)
    end
  end

  -- a function that gives the centre of a piece, for E.split and E.join
  function listen.measure(entry)
    return function(from, to)
      local found = ear.measure(entry.track, from, to)
      return found and found.p + entry.doc.tune
    end
  end

  -- the ear is done with it: the notes that are known, and those that are new
  local function take_notes(entry)
    local doc, job = entry.doc, entry.job
    entry.track = R.track(doc, job.track)
    -- less than 2 s beside the region when it was pulled out since then
    doc.heard_from, doc.heard_to = job.from, job.to
    local found = {}
    for i, note in ipairs(job.notes) do
      found[i] = { a = note.s0, b = note.s1, p = note.p + doc.tune }
    end
    entry.notes = doc.notes and R.merge(doc, found) or found
    entry.is_ready = true
    entry.tune, entry.key = E.listen(entry.notes)
    entry.is_refused = job.poly and not doc.notes
    if entry.is_refused then
      entry.no = SEVERAL_NOTES
    elseif #entry.notes == 0 then
      entry.no = NO_NOTES
    end
    if not doc.text then
      local root, scale = R.key()
      if root then
        doc.set.root, doc.set.scale = root, scale
      end
    end
    if not entry.no then
      -- doc.notes stays as it was read until the region is written
      local as_shown = setmetatable({ notes = entry.notes }, { __index = doc })
      doc.changed = doc.text ~= nil and not R.same(as_shown, listen.make_curve(entry), entry.track)
    end
  end

  -- a job for all of the region that must be heard
  local function find_job(entry)
    local doc, known = entry.doc, job_of[entry.sound]
    if known and known.job.fault then
      known = nil -- it may work now
    end
    -- who has notes already is not refused later
    local alone = is_alone[entry.sound] or doc.notes ~= nil
    if known and alone and not known.is_alone and known.job.done and known.job.poly then
      known = nil
    end
    if known and known.from <= doc.from and known.to >= doc.to then
      return known.job
    end
    known = { is_alone = alone }
    if doc.loop then
      known.from, known.to = -huge, huge
      known.job = ear.job(doc.src, nil, nil, alone, doc.channels)
    else
      local from, to = doc.from - HEARD_BESIDE, doc.to + HEARD_BESIDE
      -- nothing lies beyond the ends of the source
      known.from = from <= 0 and -huge or from
      known.to = to >= doc.size and huge or to
      known.job = ear.job(doc.src, max(0, from), min(doc.size, to), alone, doc.channels)
    end
    job_of[entry.sound] = known
    return known.job
  end

  -- reads an entry as it stands now, and finds out what there is still to hear
  function listen.read(entry)
    entry.is_due, entry.is_ready, entry.is_refused, entry.curve = nil, false, nil, nil
    entry.doc, entry.no = R.read(entry.item)
    if not entry.doc then
      return
    end
    entry.sound = R.who(entry.doc)
    entry.name, entry.colour = R.name(entry.doc), R.colour(entry.doc)
    entry.ink = U.track_ink(entry.colour)
    entry.job = find_job(entry)
    if entry.job.done and not entry.job.fault then
      take_notes(entry)
    end
  end

  -- ---------------- All of them ----------------
  -- shows the entry with this number. Nothing is selected in it, and nothing goes on
  local shown_sound
  function listen.show(number)
    panel.shown = number
    local entry = panel.entries[number]
    panel.selected, panel.last, panel.work, panel.drag = {}, nil, nil, nil
    if entry and entry.is_due then
      listen.read(entry)
    end
    panel.current = nil
    if entry and entry.doc and not entry.no then
      panel.current = entry
      if shown_sound ~= entry.sound then
        shown_sound = entry.sound
        view.shows_all, view.own_row, view.low = true, nil, nil
      end
    else
      panel.why = entry and entry.no or panel.why
    end
    listen.refresh()
  end

  -- Something was selected or changed. The selected notes stay selected when the regions are the same,
  -- they are found again by their place
  function listen.gather()
    local items, why = R.pick(panel.playhead())
    local before = {}
    for _, entry in ipairs(panel.entries) do
      before[entry.guid] = entry
    end
    local shown = panel.entries[panel.shown]
    local entries, guids = {}, {}
    for i, item in ipairs(items) do
      local guid = R.guid(item)
      local entry = before[guid] or { guid = guid }
      entry.item, entry.is_due = item, true
      entries[i], guids[i] = entry, guid
    end
    panel.entries = entries
    panel.why = why or panel.why

    local selection = table.concat(guids)
    local is_same, number = selection == panel.selection, 1
    panel.selection = selection
    if is_same then
      for i, entry in ipairs(entries) do
        if shown and entry.guid == shown.guid then
          number = i
        end
      end
    else
      panel.pending = nil
      -- the first one that has notes
      if #entries > 1 then
        for i, entry in ipairs(entries) do
          listen.read(entry)
          if entry.doc and not entry.no then
            number = i
            break
          end
        end
      end
    end

    -- jobs nobody needs any more are forgotten. The ear itself remembers what it has heard
    local needed = {}
    for _, entry in ipairs(entries) do
      if entry.sound then
        needed[entry.sound] = job_of[entry.sound]
      end
    end
    job_of = needed

    local selected, last = panel.selected, panel.last
    listen.show(number)
    if is_same and panel.is_ready() then
      panel.selected, panel.last = listen.find_again(selected, last)
    end
  end

  -- The notes that stand now where these were: selected, a set, and last, one of them
  function listen.find_again(selected, last)
    local notes = panel.current.notes
    local found, found_last = {}, nil
    for note in pairs(selected) do
      local number = E.at(notes, (note.a + note.b) / 2)
      if number then
        found[notes[number]] = true
        if note == last then
          found_last = notes[number]
        end
      end
    end
    return found, found_last
  end

  -- What is selected in REAPER now. Gives a text that changes when something else is to be drawn
  function listen.look()
    local current = panel.current
    if panel.work or panel.drag or U.edit then
      if current and R.there(current.doc) then
        return panel.signature or ""
      end
      if panel.work or panel.drag then
        panel.work, panel.drag, U.mouse.held = nil, nil, nil
      end
    end
    local signature = R.sign(panel.playhead())
    if signature ~= panel.signature then
      panel.signature = signature
      listen.gather()
    end
    return signature .. panel.serial
  end

  -- ---------------- Hearing ----------------
  -- the ear works for an entry until this time. Gives how far it is, 0 to 1
  local function hear(entry, till)
    if entry.is_due then
      listen.read(entry)
    end
    if entry.no or entry.is_ready then
      return 1
    end
    local job = entry.job
    while not job.done and not job.fault and r.time_precise() < till do
      job:step(max(SHORTEST_STEP, till - r.time_precise()))
    end
    if job.fault then
      entry.no = job.fault:gsub("%.?$", ".", 1)
      job_of[entry.sound] = nil
    elseif job.done then
      take_notes(entry)
    else
      return job.progress or 0
    end
    if entry == panel.entries[panel.shown] then
      listen.show(panel.shown)
    end
    return 1
  end

  -- works for about so many seconds: first for the shown entry, then for the others
  function listen.work(seconds)
    local entries, till = panel.entries, r.time_precise() + seconds
    local sum, waiting = 0, 0
    local function add(progress)
      sum = sum + progress
      if progress < 1 then
        waiting = waiting + 1
      end
    end
    if entries[panel.shown] then
      add(hear(entries[panel.shown], till))
    end
    for i, entry in ipairs(entries) do
      if i ~= panel.shown then
        if not entry.is_due and (entry.no or entry.is_ready) then
          add(1)
        elseif r.time_precise() < till then
          add(hear(entry, till))
        else
          add(entry.job and entry.job.progress or 0)
        end
      end
    end
    local percent = #entries > 0 and floor(100 * sum / #entries) or 100
    if percent ~= panel.percent then
      panel.percent, U.dirty = percent, true
    end
    panel.waiting = waiting
  end

  function listen.is_waiting()
    return panel.waiting > 0
  end

  -- The ear thinks these are several notes at once, the user knows better
  function listen.take_as_one_voice()
    for _, entry in ipairs(panel.entries) do
      if entry.is_refused then
        is_alone[entry.sound] = true
        listen.read(entry)
      end
    end
    listen.show(panel.shown)
  end

  -- nothing is taken along
  function listen.forget_all()
    job_of = {}
    panel.entries, panel.shown, panel.current = {}, 1, nil
    panel.selection, panel.signature, panel.selected = "", "", {}
  end

  return listen
end
