-- The lines of the list editors: reads them, selects them, and follows what happens in REAPER. A
-- part of reapertino_panel_lists.lua.
--
-- The event list shows the regions of the project, or the events of one region. It follows the
-- arrange window and the piano roll: a MIDI region that is selected there opens itself, the arrow
-- goes back to the regions. Selecting works in both directions.
return function(panel)
  local r = reaper
  local U, Data = panel.ui, panel.data
  local Mouse = U.mouse
  local floor, max, min = math.floor, math.max, math.min
  local Rows = {}

  local SELECTED, MUTED = 1, 2 -- flags of an event
  local UNDO_ITEMS = 4 -- what REAPER keeps for an undo step: only the items
  -- REAPER needs a while to make the hash of a large region: not in every round
  local HASH_INTERVAL = 0.12
  -- how long the arrow keys have to rest before a selection goes over to the piano roll
  local SELECTION_REST = 0.5
  -- of the selected items only so many are looked at, to find the new one
  local MOST_ITEMS = 200

  -- What the panel has seen or done last, so that it only follows what somebody else does.
  local own_selection -- of events, see below
  local seen_items -- the selection of regions
  local seen_item_set = {} -- its first items: {[text of the item] = true}
  local seen_ruler_markers = "" -- the ids of the markers that are selected in the ruler
  local seen_editor_take
  local seen_project

  local function is_item(item)
    return item and r.ValidatePtr2(0, item, "MediaItem*")
  end
  Rows.is_item = is_item

  local function is_take(take)
    return take and r.ValidatePtr2(0, take, "MediaItem_Take*")
  end
  Rows.is_take = is_take

  local function current_project()
    return (r.EnumProjects(-1))
  end

  -- ---------------- One line ----------------

  function Rows.id_of_tempo(q)
    return ("%.5f"):format(q)
  end

  function Rows.id_of_signature(bar)
    return "m" .. bar
  end

  -- How a line is found again after the list was read once more.
  function Rows.id_of(row)
    if row.k then
      return row.t .. row.k .. row.m
    elseif row.it then
      return tostring(row.it)
    elseif row.id then
      return row.id
    elseif row.is_key then
      return "key"
    elseif panel.page == "signature" then
      return Rows.id_of_signature(row.m)
    end
    return Rows.id_of_tempo(row.q)
  end
  local id_of = Rows.id_of

  function Rows.is_selected(row)
    if row.k then
      return row.f & SELECTED ~= 0
    elseif row.it then
      return is_item(row.it) and r.IsMediaItemSelected(row.it)
    end
    return panel.picked[panel.page][id_of(row)]
  end
  local is_selected = Rows.is_selected

  function Rows.is_muted(row)
    if row.k then
      return row.f & MUTED ~= 0
    end
    return row.it and is_item(row.it) and r.GetMediaItemInfo_Value(row.it, "B_MUTE") == 1
  end

  -- Start and end in quarter notes. An event without a length has no end.
  function Rows.start_of(row)
    if row.k then
      return Data.q(panel.events, row.t)
    end
    return row.q
  end

  function Rows.end_of(row)
    if row.k then
      return row.b and Data.q(panel.events, row.b)
    end
    return row.e
  end

  -- ---------------- Scrolling and the line of the keyboard ----------------

  function Rows.clamp_scroll(first)
    return max(0, min(#panel.rows - panel.visible_rows, first))
  end

  function Rows.scroll()
    return panel.scroll[panel.list()] or 0
  end

  function Rows.scroll_to(first)
    panel.scroll[panel.list()] = Rows.clamp_scroll(first)
  end

  -- Scrolls until a line can be seen.
  function Rows.reveal(index, in_the_middle)
    local first = Rows.scroll()
    local margin = in_the_middle and panel.visible_rows // 2 or 0
    if index <= first then
      first = index - 1 - margin
    elseif index > first + panel.visible_rows then
      first = index - panel.visible_rows + margin
    end
    Rows.scroll_to(first)
  end

  -- Gives a line the keyboard.
  function Rows.set_lead(index)
    local row = panel.rows[index]
    panel.lead = { index = index, id = id_of(row), tick = row.k and row.t }
    Rows.reveal(index)
  end

  -- The first selected line gets the keyboard.
  function Rows.lead_to_selection()
    for i, row in ipairs(panel.rows) do
      if is_selected(row) then
        Rows.set_lead(i)
        panel.anchor = i
        return
      end
    end
  end

  -- After reading: the same line has the keyboard as before, a selected one when there are several.
  -- When it is gone, the one that is at its place now.
  local function find_lead_again()
    local lead, rows = panel.lead, panel.rows
    local found
    if lead.id and rows[lead.index] and id_of(rows[lead.index]) == lead.id then
      found = lead.index
    elseif lead.id then
      for i, row in ipairs(rows) do
        if (not lead.tick or row.t == lead.tick) and id_of(row) == lead.id then
          found = i
          if is_selected(row) then
            break
          end
        end
      end
    end
    lead.index = max(1, min(#rows, found or lead.index or 1))
    if not found then
      local row = rows[lead.index]
      lead.id = row and id_of(row)
      lead.tick = row and row.k and row.t
    end
    panel.anchor = max(1, min(#rows, panel.anchor))
  end

  -- ---------------- The selection of events ----------------
  -- It stays in this list, so that looking around changes nothing in the project. own_selection =
  --   item     the region it belongs to
  --   sets     what was selected after and before the last edit, see selection_of
  --   edited   true: the next reading brings the selection after the edit
  -- While a piano roll shows the region the selection is the same in both. There each new one is an
  -- undo step (a click on a note as well), so it goes over only when the arrow keys rest or the
  -- mouse leaves for the piano roll:
  --   editor_set         what is selected in the piano roll until then
  --   time, mouse_x, mouse_y  when it was chosen, and where the mouse was

  local function is_shown_in_editor(take)
    local editor = r.MIDIEditor_GetActive()
    if not editor then
      return false
    end
    if not r.MIDIEditor_EnumTakes then
      return r.MIDIEditor_GetTake(editor) == take
    end
    for i = 0, 999 do
      local shown = r.MIDIEditor_EnumTakes(editor, i, false)
      if not shown then
        return false
      elseif shown == take then
        return true
      end
    end
    return false
  end

  -- {counts = {[id] = how many events with this id are selected}, total}
  local function selection_of(events)
    local counts, total = {}, 0
    for _, row in ipairs(events.rows) do
      if row.f & SELECTED ~= 0 then
        local id = id_of(row)
        counts[id] = (counts[id] or 0) + 1
        total = total + 1
      end
    end
    return { counts = counts, total = total }
  end

  local function is_same_selection(a, b)
    if a.total ~= b.total then
      return false
    end
    for id, count in pairs(a.counts) do
      if b.counts[id] ~= count then
        return false
      end
    end
    return true
  end

  -- {[row] = true} for the events of a selection, nil when they are not all there.
  local function rows_of_selection(selection, rows)
    local left, wanted, found = {}, {}, 0
    for id, count in pairs(selection.counts) do
      left[id] = count
    end
    for _, row in ipairs(rows) do
      local id = id_of(row)
      if (left[id] or 0) > 0 then
        left[id] = left[id] - 1
        wanted[row] = true
        found = found + 1
      end
    end
    if found == selection.total then
      return wanted
    end
  end

  -- Selects again what was selected before the events were read. After Undo it is the selection of
  -- before the edit.
  local function restore_selection()
    if not own_selection or panel.drag then
      return
    end
    local events, region = panel.events, panel.region
    local changed_in_editor = is_shown_in_editor(region.take)
      and not (
        own_selection.editor_set
        and is_same_selection(own_selection.editor_set, selection_of(events))
      )
    if own_selection.item ~= region.item or changed_in_editor then
      own_selection = nil
      return
    end
    local sets = own_selection.sets
    if own_selection.edited then
      own_selection.edited = nil
      table.insert(sets, 1, selection_of(events))
      sets[3] = nil
      return
    end
    local may_be_empty = false
    for _, selection in ipairs(sets) do
      if selection.total == 0 then
        may_be_empty = true
      else
        local wanted = rows_of_selection(selection, events.rows)
        if wanted then
          Data.select(events, wanted, true)
          return
        end
      end
    end
    if may_be_empty then
      Data.select(events, {}, true)
    end
  end

  -- To be called when an edit was written. before: what Rows.selection_now gave before it.
  function Rows.selection_edited(before)
    own_selection = { item = panel.region.item, sets = { before }, edited = true }
  end

  function Rows.selection_now()
    return selection_of(panel.events)
  end

  -- Brings the selection into the piano roll, one undo step.
  function Rows.pass_selection_to_editor()
    if not (own_selection and own_selection.editor_set and panel.events) or panel.drag then
      return
    end
    local x, y = r.GetMousePosition()
    local mouse_rests = x == own_selection.mouse_x and y == own_selection.mouse_y
    if r.time_precise() - own_selection.time < SELECTION_REST and (Mouse.on or mouse_rests) then
      return
    end
    if select(2, r.MIDI_GetAllEvts(panel.region.take, "")) ~= panel.events.project_text then
      Rows.load()
    end
    if own_selection and own_selection.editor_set then
      own_selection = nil
      if panel.events.text ~= panel.events.project_text then
        U.change("Select events", function()
          return Data.write_selection(panel.events)
        end)
        panel.contents = nil
      end
    end
  end

  -- ---------------- Selecting ----------------

  -- A text for the selection of regions: their number and some of them.
  local function item_selection_key()
    local count = r.CountSelectedMediaItems(0)
    if count == 0 then
      return "0"
    end
    local key = { count }
    for _, i in ipairs({ 0, count // 3, count // 2, count - 1 }) do
      key[#key + 1] = tostring(r.GetSelectedMediaItem(0, i))
    end
    return table.concat(key, " ")
  end

  local function select_events(wanted)
    local editor_set
    if is_shown_in_editor(panel.region.take) then
      editor_set = own_selection and own_selection.editor_set or selection_of(panel.events)
    end
    if Data.select(panel.events, wanted, true) then
      own_selection = {
        item = panel.region.item,
        sets = { selection_of(panel.events) },
        editor_set = editor_set,
        time = r.time_precise(),
      }
      own_selection.mouse_x, own_selection.mouse_y = r.GetMousePosition()
    end
  end

  -- When selecting is an undo step in REAPER's settings, it is one here too. Otherwise Undo after an
  -- edit takes the selection back as well, the list shows regions again, and the next Delete hits a
  -- region
  local function selecting_is_undo_step()
    local _, undo_mask = r.get_config_var_string("undomask")
    return (math.tointeger(tonumber(undo_mask)) or 0) & 1 == 1
  end

  local function select_regions(wanted)
    r.PreventUIRefresh(1)
    local first = next(wanted)
    if first and is_item(first.it) then
      panel.keep_piano_roll_following(first.it)
    end
    r.SelectAllMediaItems(0, false)
    for row in pairs(wanted) do
      if is_item(row.it) then
        r.SetMediaItemSelected(row.it, true)
      end
    end
    r.PreventUIRefresh(-1)
    r.UpdateArrange()
    local key = item_selection_key()
    if key ~= seen_items and selecting_is_undo_step() then
      r.Undo_OnStateChangeEx2(0, "Change media item selection", UNDO_ITEMS, -1)
    end
    seen_items = key
  end

  -- Selects exactly these lines: {[row] = true}.
  function Rows.choose(wanted)
    local list = panel.list()
    if list == "events" then
      select_events(wanted)
    elseif list == "regions" then
      select_regions(wanted)
    else
      panel.picked[panel.page] = {}
      for row in pairs(wanted) do
        panel.picked[panel.page][id_of(row)] = true
      end
    end
    U.dirty = true
  end

  function Rows.choose_only(index)
    Rows.choose({ [panel.rows[index]] = true })
  end

  -- Selects from the anchor to this line.
  function Rows.choose_range(index)
    local wanted = {}
    for i = min(panel.anchor, index), max(panel.anchor, index) do
      wanted[panel.rows[i]] = true
    end
    Rows.choose(wanted)
  end

  function Rows.choose_where(is_wanted)
    local wanted = {}
    for _, row in ipairs(panel.rows) do
      if is_wanted(row) then
        wanted[row] = true
      end
    end
    Rows.choose(wanted)
  end

  -- The selected lines. first: this one stands in front, also when it is not selected.
  function Rows.selected(first)
    local list = {}
    if first then
      list[1] = first
    end
    for _, row in ipairs(panel.rows) do
      if row ~= first and is_selected(row) then
        list[#list + 1] = row
      end
    end
    return list
  end

  function Rows.is_nothing_selected()
    for _, row in ipairs(panel.rows) do
      if is_selected(row) then
        return false
      end
    end
    return true
  end

  -- ---------------- What the lines are made of ----------------

  local region_hash, next_hash_time = "", 0

  local function add_events_key(add)
    local item, take = panel.region.item, panel.region.take
    local now = r.time_precise()
    if now >= next_hash_time then
      next_hash_time = now + HASH_INTERVAL
      region_hash = select(2, r.MIDI_GetHash(take, false)) .. tostring(take)
    end
    add(region_hash)
    for _, name in ipairs({ "D_POSITION", "D_LENGTH", "B_LOOPSRC", "C_LOCK" }) do
      add(r.GetMediaItemInfo_Value(item, name))
    end
    add(r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE"))
    add(r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"))
  end

  local function add_regions_key(add)
    add(item_selection_key())
    add(r.CountMediaItems(0))
    if panel.selected_tracks_only then
      add(r.CountSelectedTracks(0))
      add(r.GetSelectedTrack(0, 0))
    end
  end

  local function add_markers_key(add)
    for i = 0, r.GetNumRegionsOrMarkers(0) - 1 do
      local marker = r.GetRegionOrMarker(0, i, "")
      if r.GetRegionOrMarkerInfo_Value(0, marker, "B_UISEL") == 1 then
        add(i)
      end
    end
  end

  -- A text that changes with everything the list shows.
  function Rows.contents_now()
    local list, key = panel.list(), {}
    local function add(value)
      key[#key + 1] = tostring(value)
    end
    add(current_project())
    add(r.GetProjectStateChangeCount(0))
    add(panel.as_time)
    add(panel.relative_position)
    add(list)
    if list == "events" then
      add_events_key(add)
    elseif list == "regions" then
      add_regions_key(add)
    elseif list == "marker" then
      add_markers_key(add)
    else
      add(r.Master_GetTempo())
      add(Data.key())
    end
    return table.concat(key, " ")
  end

  -- ---------------- Reading ----------------

  local function read_events()
    local events = panel.events
    restore_selection()
    events.start_q = Data.qn(events.position)
    local rows = {}
    for _, row in ipairs(events.rows) do
      if not panel.hidden[row.k] then
        rows[#rows + 1] = row
      end
    end
    return rows
  end

  -- A marker that is selected in the ruler gets selected here. Not the other way round: it would
  -- cost Redo, as with the events.
  local function read_markers()
    local rows = Data.markers()
    local ids, picked = "", {}
    for _, row in ipairs(rows) do
      if row.selected then
        ids = ids .. row.id
        picked[row.id] = true
      end
    end
    if ids ~= seen_ruler_markers then
      seen_ruler_markers = ids
      if ids ~= "" then
        panel.picked.marker = picked
      end
    end
    return rows
  end

  -- The key of the project stands below the first signature.
  local function read_signatures()
    local rows = Data.signatures()
    table.insert(rows, 2, { is_key = true, q = 0, t = 0, m = 0, first = true })
    return rows
  end

  -- How many digits bars, beats and divisions need up to the last line.
  local function count_digits()
    local last_row = panel.rows[#panel.rows]
    local last_q = last_row and Rows.start_of(last_row) or 0
    local digits = { bar = #tostring(Data.place(last_q)[1]), beat = 1, division = 1 }
    for _, signature in ipairs(Data.signatures()) do
      if signature.n > 9 then
        digits.beat = 2
      end
      -- a beat of a whole note has sixteen divisions
      if signature.d == 1 then
        digits.division = 2
      end
    end
    return digits
  end

  function Rows.load()
    next_hash_time = 0
    local list = panel.list()
    panel.events = nil
    if list == "events" then
      panel.events = is_take(panel.region.take) and Data.read(panel.region.take) or nil
      if not panel.events then
        panel.region = nil
        list = "regions"
      end
    end
    if list == "events" then
      panel.rows = read_events()
    elseif list == "regions" then
      panel.rows = Data.regions(panel.selected_tracks_only)
    elseif list == "marker" then
      panel.rows = read_markers()
    elseif list == "tempo" then
      panel.rows = Data.tempos()
    else
      panel.rows = read_signatures()
    end
    panel.digits = count_digits()
    find_lead_again()
    Rows.scroll_to(Rows.scroll())
    panel.contents = Rows.contents_now()
    U.dirty = true
  end

  -- ---------------- Which list ----------------

  -- take: else the active one
  function Rows.open_region(item, take)
    take = take or Data.midi_take(item)
    if not take then
      U.say("This region has no notes: only MIDI regions have events.")
      return
    end
    panel.region = { item = item, take = take }
    panel.page = "event"
    panel.lead, panel.anchor = { index = 1 }, 1
    panel.scroll.events = 0
    Rows.load()
    Rows.lead_to_selection()
  end

  -- From the events back to the regions.
  function Rows.close_region()
    local item = panel.region and panel.region.item
    panel.region, panel.events = nil, nil
    seen_items = item_selection_key()
    panel.lead = { index = 1, id = tostring(item) }
    Rows.load()
    Rows.reveal(panel.lead.index, true)
  end

  function Rows.show_page(page)
    if page == panel.page or not panel.is_page(page) then
      return
    end
    if U.edit then
      U.finish(true)
    end
    panel.page = page
    panel.save_setting("page", page)
    panel.lead, panel.anchor = { index = 1 }, 1
    Rows.load()
  end

  -- ---------------- Following REAPER ----------------

  local function forget_project()
    panel.picked = { marker = {}, tempo = {}, signature = {} }
    panel.lead, panel.anchor = { index = 1 }, 1
    panel.scroll = {}
    panel.region, panel.events = nil, nil
    panel.contents = nil
    own_selection = nil
    seen_ruler_markers = ""
    seen_items, seen_item_set = nil, {}
  end

  -- Another project, in another tab or in this one: nothing of the old one is chosen in it.
  local function check_project()
    local project, file = r.EnumProjects(-1)
    local track = r.GetTrack(0, 0)
    local track_guid = track and r.GetTrackGUID(track) or ""
    local old = seen_project
    if old and project == old.project and file == old.file and track_guid == old.track_guid then
      return
    end
    seen_project = { project = project, file = file, track = track, track_guid = track_guid }
    if not old then
      return
    end
    -- with another track at the top it is still the same one as long as the old top track is there,
    -- and so it is after its first Save
    local old_track_is_there = old.track
      and r.ValidatePtr2(0, old.track, "MediaTrack*")
      and r.GetTrackGUID(old.track) == old.track_guid
    local is_same = project == old.project
      and (file == old.file or old.file == "")
      and (track_guid == old.track_guid or old_track_is_there)
    if not is_same then
      forget_project()
    end
  end

  -- The open region may have been deleted, or have got another take by Undo.
  local function check_region()
    local region = panel.region
    if not region then
      return
    end
    local is_there = is_item(region.item)
      and is_take(region.take)
      and r.GetMediaItemTake_Item(region.take) == region.item
    if is_there then
      return
    end
    local take = is_item(region.item) and Data.midi_take(region.item)
    if take then
      region.take = take
    else
      panel.region, seen_items = nil, nil
    end
    panel.contents = nil
  end

  -- Returns true when a note editor shows another region now, and this list with it.
  local function follow_editor()
    local editor = r.MIDIEditor_GetActive()
    local take = editor and r.MIDIEditor_GetTake(editor)
    if not is_take(take) then
      take = nil
    end
    if take == seen_editor_take then
      return false
    end
    seen_editor_take = take
    if take and panel.page == "event" then
      seen_items = item_selection_key()
      Rows.open_region(r.GetMediaItemTake_Item(take), take)
      return true
    end
    return false
  end

  -- Another take of the region is heard now.
  local function follow_active_take()
    local region = panel.region
    if
      not region
      or region.take == seen_editor_take
      or r.GetActiveTake(region.item) == region.take
    then
      return
    end
    local take = Data.midi_take(region.item)
    if take then
      region.take = take
      own_selection = nil
      panel.contents = nil
    else
      seen_items = item_selection_key()
      panel.region, panel.events = nil, nil
      Rows.load()
    end
  end

  -- The item that is selected since the last look, else the last selected one. nil: none is
  -- selected.
  local function newest_selected_item()
    local count = r.CountSelectedMediaItems(0)
    local newest
    local items = {}
    for i = 0, min(count, MOST_ITEMS) - 1 do
      local item = r.GetSelectedMediaItem(0, i)
      items[tostring(item)] = true
      if not seen_item_set[tostring(item)] then
        newest = item
      end
    end
    seen_item_set = items
    if not newest and count > 0 then
      newest = r.GetSelectedMediaItem(0, count - 1)
    end
    return newest
  end

  local function follow_selected_items()
    local key = item_selection_key()
    if key == seen_items then
      return
    end
    seen_items = key
    local item = newest_selected_item()
    local take = item and Data.midi_take(item)
    if panel.page ~= "event" then
      -- for later, when the page comes back
      panel.region = take and { item = r.GetMediaItemTake_Item(take), take = take } or nil
    elseif not take then
      panel.region, panel.events = nil, nil
      if item then
        panel.lead = { index = 1, id = tostring(item) }
      end
      Rows.load()
      if item then
        Rows.reveal(panel.lead.index, true)
      end
    elseif not panel.region or panel.region.item ~= item then
      Rows.open_region(item)
    end
  end

  -- A region was chosen in the arrange window, or a note editor shows another one.
  function Rows.follow_reaper()
    check_project()
    check_region()
    if follow_editor() then
      return
    end
    follow_active_take()
    follow_selected_items()
  end

  -- How many lines stand before the playhead, nil when it is not in the open region.
  function Rows.count_before(time)
    local field = "position"
    -- a line at the playhead counts
    local limit = time + 1e-6
    if panel.list() == "events" then
      local tick = panel.events and Data.playhead(panel.events, time)
      if not tick then
        return
      end
      field = "t"
      limit = tick + 0.01
    elseif panel.page == "tempo" or panel.page == "signature" then
      field = "t"
    end
    local low, high = 0, #panel.rows
    while low < high do
      local middle = (low + high + 1) // 2
      if (panel.rows[middle][field] or 0) <= limit then
        low = middle
      else
        high = middle - 1
      end
    end
    return low
  end

  return Rows
end
