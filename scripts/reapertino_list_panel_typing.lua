-- Typing a number or a name in the list: after a double-click, Enter or Tab. Tab goes to the next
-- column, the arrow keys to the next line. A change counts for all selected lines. A part of
-- reapertino_panel_lists.lua.
--
-- panel.typing =
--   key             the column, see reapertino_list_panel_columns.lua
--   list, project, guid   where it began (guid: the take of an event)
--   is_gone         true: that is not shown any more, nothing is typed into another list
return function(panel)
  local r = reaper
  local U, Data, Rows, Edits = panel.ui, panel.data, panel.Rows, panel.Edits
  local Numbers, Columns = panel.Numbers, panel.Columns
  local Mouse, KEY = U.mouse, U.KEY
  local floor, max, min = math.floor, math.max, math.min
  local Typing = {}

  local FIELD = "cell" -- the name of the field for the toolkit
  local KEY_TAB = 9
  local LARGEST_DENOMINATOR = 64

  -- ---------------- What stands in the field at first ----------------

  local function has_note_name(row)
    return row.k == "note" or row.k == "poly"
  end

  local function join_parts(parts)
    return table.concat(parts, panel.as_time and ":" or " ")
  end

  -- "128.5", without zeros at the end
  local function tempo_text(bpm)
    local text = ("%.4f"):format(bpm)
    return (text:gsub("0+$", ""):gsub("%.$", ""))
  end

  -- what: see Columns.meaning
  local function text_of(row, what)
    if what == "t" then
      return join_parts(Numbers.position(Rows.start_of(row)))
    elseif what == "len" then
      return join_parts(Numbers.length(Rows.start_of(row), Rows.end_of(row)))
    elseif what == "num" and has_note_name(row) then
      return Data.note_name(Data.get(row, "num"))
    elseif what == "num" or what == "ch" or what == "val" or what == "info" then
      return tostring(Data.get(row, what))
    elseif what == "name" then
      return row.it and Data.region_name(row) or row.name
    elseif what == "bpm" then
      return tempo_text(row.bpm)
    elseif what == "clock" then
      return table.concat(Data.clock(row.t), ":")
    elseif what == "value" then
      return row.n .. "/" .. row.d
    elseif what == "bytes" then
      return Data.content(row)
    end
  end

  -- ---------------- What becomes of the text ----------------
  -- Each function gets the first line, the text, how (see Edits.change) and all lines. It returns a
  -- sentence when the text makes no sense.

  local function apply_position(row, text, how, rows)
    local q = Numbers.parse_position(text)
    if not q then
      return panel.as_time and "Type a time: hours:minutes:seconds:frames."
        or "Type bar, beat, division and tick, for example 5 3 1 1."
    end
    if row.k then
      local distance = Data.way(panel.events, row.t, q - Rows.start_of(row))
      local lowest, highest = Data.limits(panel.events, row, "t")
      Edits.change(rows, "t", distance, how)
      if row.t + distance < lowest or row.t + distance > highest then
        U.say("This place lies outside of the region: the event stays inside.", true)
      end
    elseif panel.page == "signature" then
      local bar = Data.bar_of(q)
      Edits.change(rows, "t", bar - row.m)
    else
      Edits.change(rows, "t", q - row.q, how)
    end
  end

  local function apply_clock(row, text, how, rows)
    local time = Data.from_clock(text)
    if not time then
      return "Type a time: hours:minutes:seconds:frames."
    end
    Edits.change(rows, "t", Data.qn(time) - row.q, how)
  end

  local function apply_length(row, text, how, rows)
    local end_q = Numbers.parse_length(Rows.start_of(row), text)
    if not end_q then
      return "Type bars, beats, divisions and ticks, for example 0 1 0 0."
    end
    if row.k then
      local end_tick = floor(Data.ticks(panel.events, end_q) + 0.5)
      Edits.change(rows, "len", end_tick - row.b, how)
    else
      Edits.change(rows, "len", end_q - row.e, how)
    end
  end

  -- a note as a name or a number, or any other number
  local function apply_event_number(row, text, how, rows)
    local value = has_note_name(row) and Data.note_number(text) or tonumber(text)
    if not value then
      return "Type a note, for example C#3, or a number from 0 to 127."
    end
    Edits.change(rows, "num", floor(value + 0.5) - Data.get(row, "num"), how)
  end

  local function apply_number(what)
    return function(row, text, how, rows)
      local value = tonumber(text)
      if not value then
        return "Type a number."
      end
      Edits.change(rows, what, floor(value + 0.5) - Data.get(row, what), how)
    end
  end

  local function apply_tempo(row, text, how, rows)
    local bpm = tonumber((text:gsub(",", ".")))
    if not bpm then
      return "Type a tempo, for example 128.5."
    end
    bpm = max(Data.SLOWEST, min(Data.FASTEST, bpm))
    Edits.change(rows, "bpm", bpm - row.bpm, how)
  end

  local function apply_name(row, text)
    if row.it then
      Edits.run("Rename region", function()
        return Data.name_region(row, text)
      end)
    else
      Edits.run("Rename marker", function()
        return Data.name_marker(row, text)
      end)
    end
  end

  local function apply_signature(_, text, _, rows)
    local numerator, denominator = text:match("^%s*(%d+)%s*[/ ]%s*(%d+)%s*$")
    numerator, denominator = tonumber(numerator), tonumber(denominator)
    local is_valid = numerator
      and numerator >= 1
      and denominator >= 1
      and denominator <= LARGEST_DENOMINATOR
      -- a power of two
      and denominator & (denominator - 1) == 0
    if not is_valid then
      return "Type a time signature, for example 7/8."
    end
    Edits.set_signature(rows, numerator, denominator)
  end

  local function apply_bytes(row, text)
    local message = Data.message_with_content(row, text)
    if not message then
      return "Type hexadecimal bytes from 00 to 7F, for example F0 7E 7F 09 01 F7."
    end
    if message ~= row.m then
      local edits = { [row] = { m = message } }
      Edits.lead_follows(row, edits)
      Edits.commit(row.k == "sysex" and "Edit SysEx" or "Edit text", edits)
    end
  end

  local APPLY = {
    t = apply_position,
    clock = apply_clock,
    len = apply_length,
    num = apply_event_number,
    ch = apply_number("ch"),
    val = apply_number("val"),
    info = apply_number("info"),
    bpm = apply_tempo,
    name = apply_name,
    value = apply_signature,
    bytes = apply_bytes,
  }

  -- Changes the lines as if the text was typed into the first one. rows: else the selected ones
  function Typing.apply(row, what, text, how, rows)
    local complaint = APPLY[what](row, text, how, rows or Rows.selected(row))
    if complaint then
      U.say(complaint, true)
    end
  end

  -- What is typed belongs to the lines of the beginning, whatever is chosen when it is finished.
  -- began: {what, rows, list, project, events (only for events)}
  local function finish(began, text)
    local events, rows = began.events, nil
    if began.project == r.EnumProjects(-1) then
      rows = events and began.rows or Data.current_rows(began.rows, began.list)
    end
    if not rows or events and not Data.alive(events) then
      U.say(Data.GONE, true)
      return
    end
    local shown_events, lead = panel.events, panel.lead
    if events then
      panel.events = events
    end
    Typing.apply(rows[1], began.what, text, Mouse.alt and "same" or nil, rows)
    if not events then
      return
    end
    if panel.events == events then
      -- nothing was changed and read again
      panel.events = shown_events
    end
    if not (panel.region and panel.region.item == events.item) then
      panel.lead = lead
    end
  end

  -- ---------------- The field ----------------

  -- The keys as they are with this key, not as in the last round.
  function Typing.read_modifiers()
    local state = floor(gfx.mouse_cap)
    Mouse.ctrl = state & 4 ~= 0
    Mouse.shift = state & 8 ~= 0
    Mouse.alt = state & 16 ~= 0
  end

  local function type_in_next_column()
    local _, position = Columns.find(panel.typing.key)
    U.finish(true)
    local row = panel.rows[panel.lead.index]
    if not row then
      return
    end
    local count = #panel.columns
    for i = 1, count do
      local step = Mouse.shift and -i or i
      local column = panel.columns[(position - 1 + step) % count + 1]
      if Columns.can_be_typed(row, Columns.meaning(row, column)) then
        Typing.begin(column.key)
        return
      end
    end
  end

  local function type_in_next_row(direction)
    local key = panel.typing.key
    U.finish(true)
    local index = panel.lead.index + direction
    if panel.rows[index] then
      Rows.set_lead(index)
      panel.anchor = index
      Rows.choose_only(index)
      Typing.begin(key)
    end
  end

  -- Keys that the field does not get. Returns true when it was one of them.
  local function on_key(key)
    Typing.read_modifiers()
    if key == KEY_TAB then
      type_in_next_column()
    elseif key == KEY.up then
      type_in_next_row(-1)
    elseif key == KEY.down then
      type_in_next_row(1)
    else
      return false
    end
    return true
  end

  -- Types in a column of the line of the keyboard, nothing when there is nothing to type.
  function Typing.begin(key)
    local row, column = panel.rows[panel.lead.index], Columns.find(key)
    if not row or not column then
      return
    end
    local what = Columns.meaning(row, column)
    if not Columns.can_be_typed(row, what) then
      return
    end
    Rows.reveal(panel.lead.index)
    local events = row.k and panel.events or nil
    local project = r.EnumProjects(-1)
    panel.typing = {
      key = column.key,
      list = panel.list(),
      project = project,
      guid = events and events.guid,
    }
    local began = {
      what = what,
      rows = Rows.selected(row),
      list = panel.list(),
      project = project,
      events = events,
    }
    local first_text
    U.type(FIELD, text_of(row, what), function(text)
      panel.typing = nil
      -- nothing typed: nothing rounded
      if text ~= first_text then
        finish(began, text)
      end
    end)
    first_text = U.edit.text
    U.edit.stop = function()
      panel.typing = nil
    end
    U.edit.keys = on_key
    U.keep = true
  end

  -- Is this the cell that is typed in?
  function Typing.is_typed(row, column)
    local typing = panel.typing
    return typing
      and not typing.is_gone
      and column.key == typing.key
      and U.edit
      and U.edit.id == FIELD
      and row == panel.rows[panel.lead.index]
  end

  -- The field must not go on in a line of another list. To be called before the list is drawn.
  function Typing.check()
    local typing = panel.typing
    if not typing or typing.is_gone or not U.edit then
      return
    end
    local events = panel.events
    local is_other_take = typing.guid and not (events and events.guid == typing.guid)
    if typing.list ~= panel.list() or typing.project ~= r.EnumProjects(-1) or is_other_take then
      typing.is_gone = true
      U.say(Data.GONE, true)
    end
  end

  return Typing
end
