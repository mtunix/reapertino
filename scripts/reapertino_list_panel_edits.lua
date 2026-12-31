-- What the list editors do with the selected lines: change, create, delete, copy, paste and the
-- functions of the menus. Every change is one undo step. A part of reapertino_panel_lists.lua; how
-- the project is changed is in reapertino_list_data.lua.
return function(panel)
  local r = reaper
  local U, Data, Rows = panel.ui, panel.data, panel.Rows
  local floor, max, min, abs = math.floor, math.max, math.min, math.abs
  local Edits = {}

  local SELECTED, MUTED = 1, 2 -- flags of an event
  local TICKS_PER_QUARTER = 960
  -- a new arrangement marker without a cycle is so many bars long
  local ARRANGEMENT_BARS = 8
  -- REAPER marks a colour as chosen by this bit
  local CUSTOM_COLOR = 0x1000000

  local clipboard -- copied events, as Data.copy gives them

  -- the undo steps of changed numbers of events
  local UNDO_NAMES = {
    t = "Move events",
    len = "Event length",
    ch = "Event channel",
    num = "Event number",
    val = "Event value",
    info = "Pitch bend",
  }

  -- ---------------- One undo step ----------------

  -- Runs change as one undo step and reads the list again. change returns false, perhaps with a
  -- sentence why not, or true and what the caller needs afterwards. Returns both.
  function Edits.run(undo_name, change)
    local ok, more
    U.change(undo_name, function()
      ok, more = change()
      return ok and true or false
    end)
    if type(more) == "string" then
      U.say(more, true)
    elseif ok then
      U.say()
    end
    Rows.load()
    return ok, more
  end

  -- Writes edits of events, see Data.commit.
  function Edits.commit(undo_name, edits)
    Edits.run(undo_name, function()
      local events = panel.events
      local selection = Rows.selection_now()
      local take, reason = Data.commit(events, edits)
      local region = panel.region
      if take and region and region.item == events.item then
        -- the take is a new one when the notes came out of a file
        if region.take == events.take or not Rows.is_take(region.take) then
          region.take = take
        end
        Rows.selection_edited(selection)
      end
      return take and true or false, reason
    end)
  end

  -- The line of the keyboard is the edited one, also when it goes to another place.
  function Edits.lead_follows(row, edits)
    local edit = edits[row]
    if not edit then
      return
    end
    local after = {
      k = row.k,
      t = edit.t or row.t,
      m = Data.message(row, edit),
    }
    panel.lead = { index = panel.lead.index, tick = after.t, id = Rows.id_of(after) }
  end

  -- Gives a new line the keyboard and selects it. Returns it, nil when there is none.
  local function choose_new(is_new)
    for i, row in ipairs(panel.rows) do
      if is_new(row) then
        Rows.set_lead(i)
        panel.anchor = i
        Rows.choose_only(i)
        return row
      end
    end
  end

  -- ---------------- Changing a number ----------------

  local function change_events(rows, what, distance, how)
    local edits = Data.plan(panel.events, rows, what, distance, how)
    if edits then
      Edits.lead_follows(rows[1], edits)
      Edits.commit(UNDO_NAMES[what], edits)
    end
    return edits ~= nil
  end

  local function change_regions(rows, what, distance, how)
    if what == "t" then
      Edits.run("Move regions", function()
        return Data.move_regions(rows, distance, how)
      end)
    else
      Edits.run("Region length", function()
        return Data.size_regions(rows, distance, how)
      end)
    end
  end

  local function change_markers(rows, what, distance, how)
    if what == "t" then
      Edits.run("Move markers", function()
        return Data.move_markers(rows, distance, how)
      end)
    else
      Edits.run("Marker length", function()
        return Data.size_markers(rows, distance, how)
      end)
    end
  end

  local function change_tempos(rows, what, distance, how)
    if what == "bpm" then
      Edits.run("Tempo", function()
        return Data.set_tempo(rows, distance, how)
      end)
      return
    end
    local ok, new_places = Edits.run("Move tempo changes", function()
      return Data.move_tempos(rows, distance, how)
    end)
    if ok then
      panel.picked.tempo = {}
      for _, q in ipairs(new_places) do
        panel.picked.tempo[Rows.id_of_tempo(q)] = true
      end
      panel.lead.id = Rows.id_of_tempo(max(1 / TICKS_PER_QUARTER, rows[1].q + distance))
      Rows.load()
    end
  end

  local function change_signatures(rows, what, distance)
    if what ~= "t" then
      return
    end
    local ok, new_bars = Edits.run("Move time signatures", function()
      return Data.move_signatures(rows, distance)
    end)
    if ok then
      panel.picked.signature = {}
      for _, bar in ipairs(new_bars) do
        panel.picked.signature[Rows.id_of_signature(bar)] = true
      end
      panel.lead.id = Rows.id_of_signature(rows[1].m + distance)
      Rows.load()
    end
  end

  -- Changes one number of these lines. what: see Columns.meaning. distance: for the first line, in
  -- the unit of the column. how: nil = all keep their distance and stop together, "past" = each
  -- stops at its own limit, "same" = all get the value of the first.
  function Edits.change(rows, what, distance, how)
    local row = rows[1]
    if row.k then
      if not change_events(rows, what, distance, how) then
        return
      end
    elseif row.it then
      change_regions(rows, what, distance, how)
    elseif row.id then
      change_markers(rows, what, distance, how)
    elseif panel.page == "tempo" then
      change_tempos(rows, what, distance, how)
    else
      change_signatures(rows, what, distance)
    end
    Rows.reveal(panel.lead.index)
  end

  function Edits.set_signature(rows, numerator, denominator)
    Edits.run("Time signature", function()
      return Data.set_signature(rows, numerator, denominator)
    end)
  end

  function Edits.set_curve(rows, is_ramp)
    Edits.run("Tempo curve", function()
      return Data.set_curve(rows, is_ramp)
    end)
  end

  -- ---------------- Deleting ----------------

  local function delete_events(rows, undo_name)
    local edits = {}
    for _, row in ipairs(rows) do
      edits[row] = { del = true }
    end
    Edits.commit(undo_name, edits)
  end

  local function delete_signatures(rows)
    local signatures = {}
    for _, row in ipairs(rows) do
      if not row.is_key then
        signatures[#signatures + 1] = row
      end
    end
    if #signatures == 0 then
      U.say("A project always has a key.")
      return
    end
    Edits.run("Delete time signatures", function()
      return Data.delete_signatures(signatures)
    end)
  end

  -- undo_name: for events, when it is not "Delete events"
  function Edits.delete(undo_name)
    local rows, list = Rows.selected(), panel.list()
    if #rows == 0 then
      return
    end
    local index = panel.lead.index
    if list == "events" then
      delete_events(rows, undo_name or "Delete events")
    elseif list == "regions" then
      Edits.run("Delete regions", function()
        return Data.delete_regions(rows)
      end)
    elseif list == "marker" then
      Edits.run("Delete markers", function()
        return Data.delete_markers(rows)
      end)
    elseif list == "tempo" then
      Edits.run("Delete tempo changes", function()
        return Data.delete_tempos(rows)
      end)
    else
      delete_signatures(rows)
    end
    if panel.picked[panel.page] then
      panel.picked[panel.page] = {}
    end
    -- the next line gets the keyboard
    if #panel.rows > 0 then
      Rows.set_lead(min(index, #panel.rows))
    end
  end

  -- ---------------- Creating ----------------

  function Edits.playhead()
    if r.GetPlayState() & 1 == 1 then
      return r.GetPlayPosition()
    end
    return r.GetCursorPosition()
  end

  -- The playhead as a tick of the open region. nil when it is not inside, then the panel says so.
  local function tick_of_playhead()
    local tick = Data.playhead(panel.events, Edits.playhead())
    if not tick then
      U.say("The playhead is not inside this region.", true)
    end
    return tick
  end

  local function create_event()
    local tick = tick_of_playhead()
    if not tick then
      return
    end
    local kind = panel.new_event_kind
    local new_row = Data.new(panel.events, kind, tick)
    local edits = { [new_row] = {} }
    for _, row in ipairs(panel.events.rows) do
      if row.f & SELECTED ~= 0 then
        edits[row] = { f = row.f & ~SELECTED }
      end
    end
    -- else it could not be seen
    panel.hidden[kind] = false
    Edits.commit("Create event", edits)
    choose_new(function(row)
      return Rows.is_selected(row) and row.t == new_row.t and row.k == new_row.k
    end)
  end

  -- Start and end of a new arrangement marker: the cycle, or eight bars.
  local function arrangement_range(q)
    local start, finish = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
    if finish > start then
      return Data.qn(start), Data.qn(finish)
    end
    local bar = Data.bar_of(q)
    return (Data.bar_info(bar)), (Data.bar_info(bar + ARRANGEMENT_BARS))
  end

  local function nearest_bar_line(q)
    local _, start, finish = Data.bar_of(q)
    if q - start < finish - q then
      return start
    end
    return finish
  end

  -- exact: at the playhead, not on the nearest bar line
  local function create_marker(exact)
    local q = Data.qn(Edits.playhead())
    if not exact then
      q = nearest_bar_line(q)
    end
    local end_q
    if panel.new_marker_kind == "area" then
      q, end_q = arrangement_range(q)
    end
    local id = Edits.run("Create marker", function()
      return Data.new_marker(q, end_q)
    end)
    if id then
      choose_new(function(row)
        return row.id == id
      end)
      panel.Typing.begin("name")
    end
  end

  local function create_tempo()
    local q = Data.qn(Edits.playhead())
    -- on a whole tick
    q = floor(q * TICKS_PER_QUARTER + 0.5) / TICKS_PER_QUARTER
    local ok = Edits.run("Create tempo change", function()
      return Data.new_tempo(q)
    end)
    if ok then
      choose_new(function(row)
        return abs(row.q - q) < 1e-4
      end)
    end
  end

  local function create_signature()
    local ok, bars = Edits.run("Create time signature", function()
      return Data.new_signature(Data.qn(Edits.playhead()))
    end)
    if ok then
      choose_new(function(row)
        return not row.is_key and row.m == bars[1]
      end)
    end
  end

  -- What the button + does. exact_marker: at the playhead, not on the nearest bar line
  function Edits.create(exact_marker)
    local list = panel.list()
    if list == "regions" then
      U.say("Events belong to a MIDI region. Open one: double-click it in this list.")
    elseif list == "events" then
      create_event()
    elseif list == "marker" then
      create_marker(exact_marker)
    elseif list == "tempo" then
      create_tempo()
    else
      create_signature()
    end
  end

  -- ---------------- Copy and paste ----------------

  -- Returns true when something was copied.
  function Edits.copy()
    if panel.list() ~= "events" then
      return false
    end
    local rows = Rows.selected()
    if #rows == 0 then
      return false
    end
    clipboard = Data.copy(panel.events, rows)
    return true
  end

  function Edits.cut()
    if Edits.copy() then
      Edits.delete("Cut events")
    end
  end

  function Edits.can_paste()
    return clipboard ~= nil
  end

  local function paste_at(q)
    if panel.list() ~= "events" then
      U.say("Open a MIDI region first: events are pasted into it.")
      return
    end
    if not clipboard then
      U.say("Nothing to paste: copy events first.")
      return
    end
    local edits, left_out = Data.paste(panel.events, clipboard, q)
    if left_out == #clipboard then
      U.say("There is no place for them in this region: it ends before.", true)
      return
    end
    Edits.commit("Paste events", edits)
    Rows.lead_to_selection()
    if left_out > 0 then
      U.say(
        left_out .. " of " .. #clipboard .. " events lie outside of the region and were left out.",
        true
      )
    end
  end

  function Edits.paste_at_playhead()
    paste_at(Data.qn(Edits.playhead()))
  end

  function Edits.paste_at_original_position()
    paste_at(clipboard.from)
  end

  -- ---------------- Functions of the menus ----------------

  -- The first selected line goes there, the others keep their distance.
  function Edits.move_to_playhead()
    local rows, list = Rows.selected(), panel.list()
    if #rows == 0 or list == "signature" then
      return
    end
    if list == "events" then
      local tick = tick_of_playhead()
      if tick then
        Edits.change(rows, "t", floor(tick + 0.5) - rows[1].t)
      end
    else
      Edits.change(rows, "t", Data.qn(Edits.playhead()) - rows[1].q)
    end
  end

  -- Nothing selected: all notes. Not the controllers, their curves would become steps.
  function Edits.quantize()
    if panel.list() ~= "events" then
      return
    end
    local rows = Rows.selected()
    if #rows == 0 then
      for _, row in ipairs(panel.rows) do
        if row.k == "note" then
          rows[#rows + 1] = row
        end
      end
    end
    local edits, staying = Data.grid(panel.events, rows, panel.grid)
    if next(edits) then
      Edits.lead_follows(panel.rows[panel.lead.index], edits)
      Edits.commit("Quantize events", edits)
      Rows.reveal(panel.lead.index)
    end
    if staying > 0 then
      local count = staying == 1 and " event stays" or " events stay"
      U.say(staying .. count .. ": the next step of the grid is the end of the region.")
    end
  end

  -- The selected notes, so many half tones up.
  function Edits.transpose(half_tones)
    if panel.list() ~= "events" then
      return
    end
    local notes = {}
    for _, row in ipairs(Rows.selected()) do
      if row.k == "note" then
        notes[#notes + 1] = row
      end
    end
    if #notes > 0 then
      Edits.change(notes, "num", half_tones)
    end
  end

  function Edits.delete_duplicates()
    local rows = Rows.selected()
    if #rows == 0 then
      rows = panel.rows
    end
    local edits = Data.doubles(panel.events, rows)
    if next(edits) then
      Edits.commit("Delete duplicates", edits)
    else
      U.say("There are no duplicates.")
    end
  end

  function Edits.mute(rows, is_muted)
    local list = panel.list()
    if list == "regions" then
      Edits.run("Mute regions", function()
        return Data.mute_regions(rows, is_muted and 1 or 0)
      end)
    elseif list == "events" then
      local edits = {}
      for _, row in ipairs(rows) do
        local flags = row.f & ~MUTED
        if is_muted then
          flags = flags | MUTED
        end
        if flags ~= row.f then
          edits[row] = { f = flags }
        end
      end
      if next(edits) then
        Edits.commit("Mute events", edits)
      end
    end
  end

  -- color: as REAPER keeps it, 0 for the colour of the theme
  function Edits.color_markers(rows, color)
    Edits.run("Marker colour", function()
      return Data.color_markers(rows, color)
    end)
  end

  -- Asks for a colour for the selected markers.
  function Edits.choose_marker_color()
    local rows = Rows.selected(panel.rows[panel.lead.index])
    local ok, color = r.GR_SelectColor(r.GetMainHwnd(), rows[1].color & 0xFFFFFF)
    if ok ~= 0 then
      Edits.color_markers(rows, color | CUSTOM_COLOR)
    end
  end

  function Edits.set_cycle_to_marker()
    local row = Rows.selected()[1]
    local finish = row.area and row.end_position or row.e and Data.time(row.e)
    if finish then
      r.GetSet_LoopTimeRange2(0, true, true, row.position, finish, false)
      r.SetProjExtState(0, "ReaPertino", "skip_cycle", "") -- no Skip Cycle, see reapertino_core_skip.lua
      r.GetSetRepeatEx(0, 1)
      r.UpdateTimeline()
    end
  end

  -- ---------------- Selecting ----------------

  function Edits.select_all()
    Rows.choose_where(function()
      return true
    end)
  end

  function Edits.invert_selection()
    Rows.choose_where(function(row)
      return not Rows.is_selected(row)
    end)
  end

  -- The events of the same kind and number as the one with the keyboard; programs with the same
  -- value.
  function Edits.select_equal()
    local lead = panel.rows[panel.lead.index]
    if not (lead and lead.k) then
      return
    end
    Rows.choose_where(function(row)
      return row.k == lead.k
        and Data.get(row, "num") == Data.get(lead, "num")
        and (lead.k ~= "prog" or lead.m == row.m)
    end)
  end

  return Edits
end
