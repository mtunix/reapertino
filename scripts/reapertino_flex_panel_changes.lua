-- Changes of the Flex panel: from the first move of the mouse to the undo step. And the look at
-- what is selected in REAPER, because a change belongs to the regions it began on: these stay on the
-- screen until it is written. A part of reapertino_panel_flex.lua.
--
-- A drag:      begin, then preview for each move, then commit (or cancel).
-- A command:   changes.once for the points of the shown entry, changes.every for all entries.
local r = reaper

local THIS_PROJECT = -1
local ITEMS_CHANGED = 4 -- a flag for the undo step

-- What an entry that was never flexed takes over from the shown one
local TAKEN_OVER = { "grid", "swing", "strength", "leave", "sense", "feel" }
local ALL_SETTINGS =
  { "on", "quantize", "grid", "swing", "strength", "leave", "sense", "sound", "feel" }
-- who changes one of these wants to hear it: Quantize goes on
local NEEDS_QUANTIZE = { grid = true, strength = true, leave = true, swing = true }

return function(panel)
  local U, F = panel.ui, panel.engine
  local M = U.mouse
  local regions, listen = panel.Regions, panel.Listen
  local copy, is_alive = panel.copy, panel.is_alive
  local changes = {}

  changes.NEEDS_QUANTIZE = NEEDS_QUANTIZE

  -- ---------------- Small steps ----------------
  -- back to how it was when the work began, or before a point was added that is still dragged
  local function restore(work)
    local before = work.before_adding or work
    panel.doc.set, panel.doc.hand = copy(before.set), copy(before.hand)
    listen.forget_hits()
    listen.refresh()
  end

  -- all settings and all that was done by hand, to see whether there is something to write
  local function text_of(set, hand)
    local words = {}
    for i, name in ipairs(ALL_SETTINGS) do
      words[i] = tostring(set[name])
    end
    for _, entry in ipairs(hand) do
      words[#words + 1] = ("%.6f %s %s %s"):format(
        entry.t,
        entry.to and ("%.6f"):format(entry.to) or "-",
        tostring(entry.gone or false),
        tostring(entry.own or false)
      )
    end
    return table.concat(words, "|")
  end

  -- was none of these regions flexed before?
  function changes.is_untouched(doc)
    for _, member in ipairs(doc.members) do
      if member.memory then
        return false
      end
    end
    return true
  end

  -- says which entries were not changed. left_out: a list of {name, why}
  local function say_left_out(left_out)
    local first = left_out[1]
    if not first then
      return
    end
    local count, all = #left_out, #panel.entries
    if all == 1 then
      U.say(first.why, true, 6)
    elseif count == 1 then
      U.say(('Left out: "%s". %s'):format(first.name, first.why), true, 10)
    else
      local text = 'Left out: %d of %d, the first is "%s". %s'
      U.say(text:format(count, all, first.name, first.why), true, 10)
    end
  end

  -- Does something with each entry, as one undo step. fn(doc, plan, entry) gives true, false for
  -- nothing to do, or false and why not. plan only for the shown one. True when none was left out
  function changes.each(name, fn)
    local left_out, is_done = {}, false
    U.change(name, function()
      for i, entry in ipairs(panel.entries) do
        local is_shown = i == panel.shown
        local doc = is_shown and panel.doc or entry.doc
        local ok, why = false, entry.no or F.blocked(doc)
        if not why then
          ok, why = fn(doc, is_shown and panel.plan or nil, entry)
        end
        if why then
          left_out[#left_out + 1] = { name = entry.name, why = why }
        elseif ok then
          is_done = true
        end
      end
      return is_done
    end, ITEMS_CHANGED)
    panel.signature = nil
    say_left_out(left_out)
    return #left_out == 0
  end

  -- ---------------- Writing ----------------
  -- the ear or the engine still need time, so the change is done later
  local function put_off(work)
    restore(work)
    panel.pending = {
      id = work,
      name = "the new setting",
      fn = function()
        changes.every(work.name, work.fn, work.options)
      end,
      sounds = listen.all_sounds(),
    }
  end

  local function write_shown(work)
    local ok, why
    U.change(work.name, function()
      ok, why = F.write(panel.doc, panel.plan)
      return ok
    end, ITEMS_CHANGED)
    if not ok and why then
      restore(work)
      U.say(why, true, 6)
    end
    panel.signature = nil
  end

  local function write_all(work)
    local options, shown_set = work.options or {}, panel.doc.set
    if work.shut then
      restore(work)
    end
    changes.each(work.name, function(doc, plan, entry)
      if plan then
        return F.write(doc, plan)
      end
      if options.skip and options.skip(doc) then
        return false
      end
      if options.takes_over and changes.is_untouched(doc) then
        for _, name in ipairs(TAKEN_OVER) do
          doc.set[name] = shown_set[name]
        end
      end
      local was_on = doc.set.on
      doc.set.on = true
      work.fn(doc, was_on)
      return F.write(doc, F.plan(doc, listen.hits_of(doc, entry.lanes)))
    end)
  end

  -- writes what is shown now, as one undo step
  function changes.commit()
    local work, doc = panel.work, panel.doc
    panel.work = nil
    if not work or not doc then
      return
    end
    U.dirty = true
    local before = work.before_adding or work
    local is_same = text_of(before.set, before.hand) == text_of(doc.set, doc.hand)
    -- a command may do something for the other entries
    local is_for_others = work.is_command and #panel.entries > 1
    if not work.is_changed or is_same and not is_for_others then
      restore(work)
      return
    end
    if work.fn and not work.is_command and (not listen.read_others() or panel.comparing) then
      put_off(work)
    elseif not work.fn or #panel.entries == 1 then
      write_shown(work)
    else
      write_all(work)
    end
  end

  -- What the arrow keys moved waits a moment, so that many presses are one undo step. Writes it now
  function changes.flush()
    if panel.work and panel.work.nudged then
      changes.commit()
    end
  end

  -- ---------------- A change that is shown but not written ----------------
  -- is_wide: for all entries. Then it does not matter that the shown one is locked
  function changes.begin(name, is_wide)
    changes.flush()
    local doc = panel.doc
    if panel.work or not panel.is_ready or not doc or is_wide and panel.waiting > 0 then
      return false
    end
    local why = F.blocked(doc)
    if why and not (is_wide and #panel.entries > 1) then
      U.say(why, true, 6)
      return false
    end
    panel.work =
      { name = name, set = copy(doc.set), hand = copy(doc.hand), is_wide = is_wide, shut = why }
    return true
  end

  -- Shows fn(doc, was_on) done to what there was when the work began. Whoever changes something
  -- wants to hear it: Flex goes on.
  -- moves_points: fn needs work.plan, a plan that belongs to this copy of what was done by hand
  function changes.preview(fn, moves_points)
    local doc, work = panel.doc, panel.work
    doc.set, doc.hand = copy(work.set), copy(work.hand)
    doc.set.on = true
    if moves_points then
      work.plan = F.plan(doc, panel.hits)
    end
    fn(doc, work.set.on)
    work.is_changed = true
    if work.is_wide then
      work.fn = fn
    end
    if work.shut then
      U.dirty = true
    else
      listen.refresh()
    end
  end

  function changes.cancel()
    local work = panel.work
    panel.work, panel.drag = nil, nil
    if work and panel.doc then
      restore(work)
    end
    M.held = nil
    U.dirty = true
  end

  -- ---------------- The project ----------------
  -- does it in the project it belongs to: another tab may be in front by now
  function changes.in_own_project(fn)
    local front, own = r.EnumProjects(THIS_PROJECT, ""), panel.project
    if not own or own == front then
      return fn()
    end
    if not r.ValidatePtr(own, "ReaProject*") then
      return
    end
    r.PreventUIRefresh(1)
    r.SelectProjectInstance(own)
    local ok, fault = xpcall(fn, debug.traceback)
    r.SelectProjectInstance(front)
    r.PreventUIRefresh(-1)
    if not ok then
      error(fault, 0)
    end
  end

  -- ends whatever the user is doing: it counts
  function changes.settle()
    if U.edit or panel.work then
      changes.in_own_project(function()
        if U.edit then
          U.finish(true)
        end
        if panel.work then
          changes.commit()
        end
      end)
    end
    panel.drag, M.held = nil, nil
  end

  -- and here it does not count
  local function drop_everything()
    if U.edit then
      U.finish(false)
    end
    panel.work, panel.drag, M.held = nil, nil, nil
  end

  -- Another project is in front, or another file was opened in the same tab. Two versions of a song
  -- have regions with the same GUID, and REAPER even gives them the same addresses: so nothing is
  -- taken along, above all no command that waits
  function changes.leave_project(reason)
    listen.drop_pending(reason)
    panel.Notes.drop(reason)
    drop_everything()
    listen.forget_all()
  end

  -- Does one of these functions when another project is in front, or another file in the same tab
  local file_name
  function changes.watch_project(on_other_project, on_other_file)
    local front, new_name = r.EnumProjects(THIS_PROJECT, "")
    local old_name = file_name
    file_name = new_name
    if panel.project and panel.project ~= front then
      on_other_project()
    elseif panel.project and new_name ~= old_name and old_name ~= "" then
      -- when the old name was empty it was only saved for the first time
      on_other_file()
    end
    panel.project = front
  end

  -- ---------------- What is selected in REAPER ----------------
  -- are the shown regions still there, and as they were?
  local function is_shown_unchanged()
    for _, member in ipairs(panel.doc.members) do
      local is_there = is_alive(member.it, "MediaItem*")
        and is_alive(member.tk, "MediaItem_Take*")
        and r.GetActiveTake(member.it) == member.tk
      if not is_there then
        return false
      end
    end
    return regions.signature(panel.entries[panel.shown].set) == panel.signature
  end

  -- Looks at the project and shows what is selected there. Gives a text with all that is shown: when
  -- it changes the window is drawn again. is_command: see regions.find
  function changes.look(is_command)
    changes.watch_project(function()
      changes.settle()
      changes.leave_project("Another project came to the front")
    end, function()
      changes.leave_project("Another project file was opened")
    end)

    -- while the user is doing something these regions stay, unless somebody takes them away or
    -- changes them
    if (panel.work or panel.drag or U.edit) and panel.doc then
      if is_shown_unchanged() then
        return panel.signature .. panel.serial
      end
      drop_everything()
    end

    local sets, why = regions.find(is_command)
    if sets ~= panel.sets or not sets then
      listen.gather(sets)
      if not panel.doc then
        panel.signature = nil
      end
    end
    local signature = why
    if sets then
      signature = regions.signature(panel.entries[panel.shown].set)
    end
    if signature ~= panel.signature then
      listen.show(why, signature)
    end
    return (panel.signature or "") .. panel.serial
  end

  -- The regions that are selected at this moment. A command must not wait for the next look at the
  -- project: it would change those of before. keeps_nudge: more presses of the arrow keys belong to
  -- the same undo step
  function changes.look_now(keeps_nudge)
    if panel.is_drawing then
      return
    end
    if panel.project ~= r.EnumProjects(THIS_PROJECT, "") then
      changes.look(true)
      return
    end
    local work = panel.work
    if U.edit or work and not work.nudged then
      return
    end
    if work then
      local shown = panel.entries[panel.shown]
      if
        keeps_nudge
        and regions.find(true) == panel.sets
        and shown
        and regions.signature(shown.set) == panel.signature
      then
        return
      end
      changes.flush()
    end
    changes.look(true)
  end

  -- Asks the engine whether there are several players. True when it sorts them otherwise now
  function changes.sort_players()
    if not listen.ask_for_players() then
      return false
    end
    listen.gather(panel.sets)
    panel.signature = nil
    changes.look()
    return true
  end

  -- ---------------- Commands ----------------
  -- a command for the points of the shown entry. fn: see preview
  function changes.once(name, fn, moves_points)
    changes.look_now()
    if changes.begin(name) then
      changes.preview(fn, moves_points)
      changes.commit()
    end
  end

  -- has everything been heard and sorted?
  local function is_all_heard()
    if not listen.read_others() then
      return false
    end
    if changes.sort_players() and not listen.read_others() then
      return false
    end
    return not panel.comparing
  end

  -- While the ear is busy a command waits, and is done as soon as all is heard. Given again it is
  -- taken back. True when it has to wait, or cannot be done. id: anything that is the same for the
  -- same command; name: for "Listening ..., then <name>"
  function changes.must_wait_for_ear(id, name, fn)
    if not panel.doc then
      return false
    end
    if is_all_heard() then
      return false
    end
    if not panel.doc then
      return true
    end
    if #panel.entries == 1 then
      local why = F.blocked(panel.doc)
      if why then
        U.say(why, true, 6)
        return true
      end
    end
    local is_again = panel.pending and panel.pending.id == id
    panel.pending = nil
    if not is_again then
      panel.pending = { id = id, name = name, fn = fn, sounds = listen.all_sounds() }
    end
    U.dirty = true
    return true
  end

  -- a command for all entries. fn(doc, was_on) changes doc.set or doc.hand. options:
  --   takes_over   entries that were never flexed get the settings of the shown one
  --   skip(doc)    true: it is nothing for this one
  function changes.every(name, fn, options)
    changes.look_now()
    local must_wait = changes.must_wait_for_ear(fn, "the new setting", function()
      changes.every(name, fn, options)
    end)
    if must_wait then
      return
    end
    if changes.begin(name, true) then
      panel.work.options, panel.work.is_command = options, true
      changes.preview(fn)
      changes.commit()
    end
  end

  -- sets one of the settings (memory.defaults in reapertino_flex_memory.lua) for all entries
  function changes.set(setting, value, name)
    changes.every(name, function(doc)
      doc.set[setting] = value
      if NEEDS_QUANTIZE[setting] then
        doc.set.quantize = true
      end
    end, { takes_over = NEEDS_QUANTIZE[setting] })
  end

  -- Is this switch ("on" or "quantize") on for all entries? One that cannot be changed does not
  -- count, or the button would never switch off
  function changes.is_on(switch)
    local count = 0
    for i, entry in ipairs(panel.entries) do
      local doc = i == panel.shown and panel.doc or entry.doc
      if doc and not entry.shut then
        count = count + 1
        if not (doc.set.on and doc.set[switch]) then
          return false
        end
      end
    end
    local doc = panel.doc
    return count > 0 or doc ~= nil and doc.set.on and doc.set[switch]
  end

  -- a field to type in. fn(text) when it is done
  function changes.type_in(id, text, fn)
    U.type(id, text, function(typed)
      changes.in_own_project(function()
        fn(typed)
      end)
    end)
  end

  return changes
end
