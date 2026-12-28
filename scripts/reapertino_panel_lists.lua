-- List Editors: Event, Marker, Tempo and Signature as lists of exact numbers, as in Logic. What
-- they show and how it is changed: reapertino_list_data.lua. This file is only
-- the window, drawn with reapertino_ui.lua.
--
-- The event list shows the regions of the project, or the events of one region. It follows the
-- arrange window and the piano roll: a MIDI region that is selected there
-- opens itself, the arrow goes back to the regions. Selecting works in both directions.
-- Numbers are dragged up and down, each part by itself, or typed after a double-click; Tab goes to
-- the next one. A change counts for all selected lines and is one undo step.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local E = dofile(HERE .. "reapertino_list_data.lua")
local C, M, px = U.c, U.mouse, U.px
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
U.em = true
local DARK = U.look.variant == "dark13"
local EXT = "ReaPertino"
local function setting(name, v)
  if v ~= nil then
    r.SetExtState(EXT, "lists_" .. name, tostring(v), true)
  end
  return r.GetExtState(EXT, "lists_" .. name)
end
local PAGES = {
  { "event", "Event" },
  { "marker", "Marker" },
  { "tempo", "Tempo" },
  { "signature", "Signature" },
}
local function known(p)
  for _, q in ipairs(PAGES) do
    if q[1] == p then
      return true
    end
  end
end
local page = setting("page")
if not known(page) then
  page = "event"
end
local follow = setting("follow") ~= "0" -- the list goes along with the playhead
local only, as_time, absolute, relative, bands =
  setting("tracks") == "1",
  setting("time") == "1",
  setting("absolute") == "1",
  setting("relative") == "1",
  setting("filters") ~= "0"
-- kind, its name on a wide and a narrow button, in the status column, on a very narrow button
local KINDS = {
  { "note", "Notes", "Notes", "Note", "Notes" },
  { "prog", "Progr. Change", "Program", "Program", "Program" },
  { "bend", "Pitch Bend", "Pitch Bend", "PitchBd", "Bend" },
  { "ctrl", "Controller", "Controller", "Control", "Control" },
  { "touch", "Aftertouch", "Aftertouch", "A-Touch", "Touch" },
  { "poly", "Poly Aftertouch", "Poly Touch", "P-Touch", "Poly" },
  { "sysex", "Syst. Exclusive", "SysEx", "SysEx", "SysEx" },
  { "text", "Additional Info", "Text", "Text", "Text" },
}
local NAME, hidden = {}, {}
for _, q in ipairs(KINDS) do
  NAME[q[1]] = q[4]
  hidden[q[1]] = setting("hide"):find(q[1], 1, true) ~= nil
end
local create = { event = setting("create"), marker = "marker" }
if not NAME[create.event] then
  create.event = "note"
end
local grid = tonumber(setting("grid")) or 0.25

-- what is shown
-- ---------------------------------------------------------------------------------------------------------------------------
-- the lines; the events of the open region (E.read); {it, tk}
local rows, O, open = {}, nil, nil
-- first line shown, per list; chosen tempos and signatures; the line of the keyboard {i, id}
local pos, picked, lead, anchor = {}, { marker = {}, tempo = {}, signature = {} }, { i = 1 }, 1
-- how many lines fit; the playhead stands after this line; what the lines were made of
local shown, line, seen = 1, nil, nil
local clip -- copied events
-- of bar, beat, division: more only when the project needs them
local bars, digits = 1, { 3, 1, 1 }
local D, T -- what is dragged; what is typed: {key = column}
local function kind()
  return page ~= "event" and page or open and "events" or "regions"
end
local function item_ok(it)
  return it and r.ValidatePtr2(0, it, "MediaItem*")
end
local function take_ok(tk)
  return tk and r.ValidatePtr2(0, tk, "MediaItem_Take*")
end
-- how a line is found again after the list was read once more
local function id(x)
  if x.k then
    return x.t .. x.k .. x.m
  elseif x.it then
    return tostring(x.it)
  elseif x.id then
    return x.id
  elseif x.key then
    return "key"
  elseif page == "signature" then
    return "m" .. x.m
  end
  return ("%.5f"):format(x.q)
end
local function is_sel(x)
  if x.k then
    return x.f & 1 == 1
  elseif x.it then
    return item_ok(x.it) and r.IsMediaItemSelected(x.it)
  end
  return picked[page][id(x)]
end
local function limit(p)
  return max(0, min(#rows - shown, p))
end
local function reveal(i, middle)
  local k = kind()
  local p = pos[k] or 0
  if i <= p then
    p = i - 1 - (middle and shown // 2 or 0)
  elseif i > p + shown then
    p = i - shown + (middle and shown // 2 or 0)
  end
  pos[k] = limit(p)
end
local function item_key() -- which regions are selected
  local n = r.CountSelectedMediaItems(0)
  if n == 0 then
    return "0"
  end
  local s = { n }
  for _, i in ipairs({ 0, n // 3, n // 2, n - 1 }) do
    s[#s + 1] = tostring(r.GetSelectedMediaItem(0, i))
  end
  return table.concat(s, " ")
end
-- The selection of events stays in this list, so that looking around changes nothing: mine = {it,
-- sets}, what was selected after and before the last edit. While a piano roll
-- shows the region it is the same in both. There each new one is an undo step (a click on a note as
-- well), so it goes over only when the arrow keys rest or the mouse leaves for
-- the piano roll: mine.base is what is selected there until then, mine.at when it was chosen,
-- mine.mx, mine.my where the mouse was
local mine
local function in_editor(tk)
  local ed = r.MIDIEditor_GetActive()
  if not ed then
    return false
  end
  if not r.MIDIEditor_EnumTakes then
    return r.MIDIEditor_GetTake(ed) == tk
  end
  for i = 0, 999 do
    local t = r.MIDIEditor_EnumTakes(ed, i, false)
    if not t then
      return false
    elseif t == tk then
      return true
    end
  end
end
local function set_of(o)
  local s, n = {}, 0
  for _, x in ipairs(o.rows) do
    if x.f & 1 == 1 then
      local d = id(x)
      s[d] = (s[d] or 0) + 1
      n = n + 1
    end
  end
  return { s, n }
end
local function equal_sets(a, b)
  if a[2] ~= b[2] then
    return false
  end
  for d, c in pairs(a[1]) do
    if b[1][d] ~= c then
      return false
    end
  end
  return true
end
local function recall()
  if not mine or D then
    return
  elseif
    mine.it ~= open.it
    or in_editor(open.tk) and not (mine.base and equal_sets(mine.base, set_of(O)))
  then
    mine = nil
    return
  end
  if mine.edited then
    mine.edited = nil
    table.insert(mine.sets, 1, set_of(O))
    mine.sets[3] = nil
    return
  end
  local none = false
  for _, s in ipairs(mine.sets) do
    if s[2] == 0 then
      none = true
    else
      local left, want, n = {}, {}, 0
      for d, c in pairs(s[1]) do
        left[d] = c
      end
      for _, x in ipairs(O.rows) do
        local d = id(x)
        if (left[d] or 0) > 0 then
          left[d] = left[d] - 1
          want[x] = true
          n = n + 1
        end
      end
      if n == s[2] then
        E.select(O, want, true)
        return
      end
    end
  end
  if none then
    E.select(O, {}, true)
  end
end
local hash, hash_at = "", 0
-- a text that changes with everything the list shows
local function watch()
  local k, s =
    kind(),
    {
      tostring(r.EnumProjects(-1)),
      r.GetProjectStateChangeCount(0),
      tostring(as_time),
      tostring(relative),
    }
  local function add(v)
    s[#s + 1] = tostring(v)
  end
  add(k)
  if k == "events" then
    local now = r.time_precise()
    if now >= hash_at then
      hash_at = now + 0.12
      hash = select(2, r.MIDI_GetHash(open.tk, false)) .. tostring(open.tk)
    end
    add(hash)
    for _, v in ipairs({ "D_POSITION", "D_LENGTH", "B_LOOPSRC", "C_LOCK" }) do
      add(r.GetMediaItemInfo_Value(open.it, v))
    end
    add(r.GetMediaItemTakeInfo_Value(open.tk, "D_PLAYRATE"))
    add(r.GetMediaItemTakeInfo_Value(open.tk, "D_STARTOFFS"))
  elseif k == "regions" then
    add(item_key())
    add(r.CountMediaItems(0))
    if only then
      add(r.CountSelectedTracks(0))
      add(r.GetSelectedTrack(0, 0))
    end
  elseif k == "marker" then
    for i = 0, r.GetNumRegionsOrMarkers(0) - 1 do
      local m = r.GetRegionOrMarker(0, i, "")
      if r.GetRegionOrMarkerInfo_Value(0, m, "B_UISEL") == 1 then
        add(i)
      end
    end
  else
    add(r.Master_GetTempo())
    add(E.key())
  end
  return table.concat(s, " ")
end
local ruler = ""
local function load()
  local k = kind()
  hash_at = 0
  if k == "events" then
    O = take_ok(open.tk) and E.read(open.tk) or nil
    if not O then
      open = nil
      return load()
    end
    recall()
    O.q0 = E.qn(O.at)
    rows = {}
    for _, n in ipairs(O.rows) do
      if not hidden[n.k] then
        rows[#rows + 1] = n
      end
    end
  elseif k == "regions" then
    rows = E.regions(only)
  -- a marker chosen in the ruler is chosen here. Not the other way round: it would cost Redo, as
  -- with the events
  elseif k == "marker" then
    rows = E.markers()
    local s, w = "", {}
    for _, x in ipairs(rows) do
      if x.sel then
        s = s .. x.id
        w[x.id] = true
      end
    end
    if s ~= ruler then
      ruler = s
      if s ~= "" then
        picked.marker = w
      end
    end
  elseif k == "tempo" then
    rows = E.tempos()
  else
    rows = E.signatures()
    table.insert(rows, 2, { key = true, q = 0, t = 0, m = 0, first = true })
  end
  if k ~= "events" then
    O = nil
  end
  -- an empty region has no last line
  local last = 0
  for _, x in ipairs({ rows[#rows] or {} }) do
    last = x.q or O and x.t and E.q(O, x.t) or 0
  end
  local b, dv = 1, 1
  for _, x in ipairs(E.signatures()) do
    if x.n > 9 then
      b = 2
    end
    if x.d == 1 then
      dv = 2
    end
  end
  bars = #tostring(E.place(last)[1])
  digits = { max(3, bars), b, dv }
  -- the line of the keyboard
  local found
  if lead.id and rows[lead.i] and id(rows[lead.i]) == lead.id then
    found = lead.i
  end
  if lead.id and not found then
    for i, x in ipairs(rows) do
      if (not lead.t or x.t == lead.t) and id(x) == lead.id then
        found = i
        if is_sel(x) then
          break
        end
      end
    end
  end
  lead.i = max(1, min(#rows, found or lead.i or 1))
  if not found then
    lead.id = rows[lead.i] and id(rows[lead.i])
    lead.t = rows[lead.i] and rows[lead.i].k and rows[lead.i].t
  end
  anchor = max(1, min(#rows, anchor))
  pos[k] = limit(pos[k] or 0)
  seen = watch()
  U.dirty = true
end
local function to_lead(i)
  lead = { i = i, id = id(rows[i]), t = rows[i].k and rows[i].t }
  reveal(i)
end
local own_items -- the selection of regions as this list has made it
local function choose(set) -- set: {[line] = true}
  local k = kind()
  if k == "events" then
    local base = in_editor(open.tk) and (mine and mine.base or set_of(O)) or nil
    if E.select(O, set, true) then
      mine = { it = open.it, sets = { set_of(O) }, base = base, at = r.time_precise() }
      mine.mx, mine.my = r.GetMousePosition()
    end
  elseif k == "regions" then
    r.PreventUIRefresh(1)
    r.SelectAllMediaItems(0, false)
    for x in pairs(set) do
      if item_ok(x.it) then
        r.SetMediaItemSelected(x.it, true)
      end
    end
    r.PreventUIRefresh(-1)
    r.UpdateArrange()
    own_items = item_key()
  else
    picked[page] = {}
    for x in pairs(set) do
      picked[page][id(x)] = true
    end
  end
  U.dirty = true
end
local function hand_over() -- the selection into the piano roll, one undo step
  if not (mine and mine.base and open and O) or D then
    return
  end
  local x, y = r.GetMousePosition()
  if r.time_precise() - mine.at < 0.5 and (M.on or x == mine.mx and y == mine.my) then
    return
  end
  if select(2, r.MIDI_GetAllEvts(open.tk, "")) ~= O.was then
    load()
  end
  if mine and mine.base then
    mine = nil
    if O.text ~= O.was then
      U.change("Select events", function()
        return E.pass(O)
      end)
      seen = nil
    end
  end
end
local function chosen(first) -- the selected lines, first in front
  local o = {}
  if first then
    o[1] = first
  end
  for _, x in ipairs(rows) do
    if x ~= first and is_sel(x) then
      o[#o + 1] = x
    end
  end
  return o
end
local function open_region(it, tk)
  tk = tk or E.midi(it)
  if not tk then
    U.say("This region has no notes: only MIDI regions have events.")
    return
  end
  open = { it = it, tk = tk }
  page = "event"
  lead, anchor = { i = 1 }, 1
  pos.events = 0
  load()
  for i, x in ipairs(rows) do
    if is_sel(x) then
      to_lead(i)
      anchor = i
      break
    end
  end
end
local function up()
  local it = open and open.it
  open, O = nil, nil
  own_items = item_key()
  lead = { i = 1, id = tostring(it) }
  load()
  reveal(lead.i, true)
end
local function show(p)
  if p == page or not known(p) then
    return
  end
  if U.edit then
    U.finish(true)
  end
  page = p
  setting("page", p)
  lead, anchor = { i = 1 }, 1
  load()
end
local ed_take, before = nil, {}
local project -- which one the list shows
-- a region was chosen in the arrange window, or a note editor shows another one
local function look_around()
  -- another project, in another tab or in this one: nothing of the old one is chosen in it
  local p, f = r.EnumProjects(-1)
  local t = r.GetTrack(0, 0)
  local g, o = t and r.GetTrackGUID(t) or "", project
  -- with another track at the top it is still the same one as long as the old top track is there,
  -- and so it is after its first Save
  if not o or p ~= o.p or f ~= o.f or g ~= o.g then
    project = { p = p, f = f, t = t, g = g }
    if
      o
      and not (
        p == o.p
        and (f == o.f or o.f == "")
        and (
          g == o.g or o.t and r.ValidatePtr2(0, o.t, "MediaTrack*") and r.GetTrackGUID(o.t) == o.g
        )
      )
    then
      picked, mine, ruler, lead, anchor, pos =
        { marker = {}, tempo = {}, signature = {} }, nil, "", { i = 1 }, 1, {}
      open, O, own_items, before, seen = nil, nil, nil, {}, nil
    end
  end
  if
    open
    and not (item_ok(open.it) and take_ok(open.tk) and r.GetMediaItemTake_Item(open.tk) == open.it)
  then
    local tk = item_ok(open.it) and E.midi(open.it)
    if tk then
      open.tk = tk
    else
      open, own_items = nil, nil
    end
    seen = nil
  end
  local ed = r.MIDIEditor_GetActive()
  local tk = ed and r.MIDIEditor_GetTake(ed)
  if not take_ok(tk) then
    tk = nil
  end
  if tk ~= ed_take then
    ed_take = tk
    if tk and page == "event" then
      own_items = item_key()
      open_region(r.GetMediaItemTake_Item(tk), tk)
      return
    end
  end
  -- another take is heard now
  if open and open.tk ~= ed_take and r.GetActiveTake(open.it) ~= open.tk then
    local t = E.midi(open.it)
    if t then
      open.tk, mine, seen = t, nil, nil
    else
      own_items = item_key()
      open, O, seen = nil, nil, nil
      load()
    end
  end
  local key = item_key()
  if key == own_items then
    return
  end
  own_items = key
  local n = r.CountSelectedMediaItems(0)
  local now, new = {}, nil
  for i = 0, min(n, 200) - 1 do
    local it = r.GetSelectedMediaItem(0, i)
    now[tostring(it)] = true
    if not before[tostring(it)] then
      new = it
    end
  end
  before = now
  if page ~= "event" then
    if n == 0 then
      open = nil
    else
      open = nil
      local t = E.midi(new or r.GetSelectedMediaItem(0, n - 1))
      if t then
        open = { it = r.GetMediaItemTake_Item(t), tk = t }
      end
    end
    return
  end
  new = new or n > 0 and r.GetSelectedMediaItem(0, n - 1) or nil
  if new and (not open or open.it ~= new) and E.midi(new) then
    open_region(new)
  elseif not new or not E.midi(new) then
    if open then
      open, O = nil, nil
    end
    if new then
      lead = { i = 1, id = tostring(new) }
    end
    seen = nil
    load()
    if new then
      reveal(lead.i, true)
    end
  end
end

-- changes
-- ---------------------------------------------------------------------------------------------------------------------------------
-- one undo step, or a word why not. fn returns false, or true and what is needed afterwards
local function act(name, fn)
  local ok, more
  U.change(name, function()
    ok, more = fn()
    return ok and true or false
  end)
  if type(more) == "string" then
    U.say(more, true)
  elseif ok then
    U.say()
  end
  load()
  return ok, more
end
local function commit(new)
  return function()
    local o = O
    local was = set_of(o)
    local tk, why = E.commit(o, new)
    if tk and open and open.it == o.it then
      if open.tk == o.tk or not take_ok(open.tk) then
        open.tk = tk
      end
      mine = { it = open.it, sets = { was }, edited = true }
    end
    return tk and true or false, why
  end
end
-- the line of the keyboard is the edited one, also when it has gone to another place
local function after(x, new)
  local e = new and new[x]
  if e then
    lead = { i = lead.i, t = e.t or x.t }
    local y = {}
    for k, v in pairs(x) do
      y[k] = v
    end
    y.t, y.m = lead.t, E.message(x, e)
    lead.id = id(y)
  end
end
local LABEL = {
  t = "Move events",
  len = "Event length",
  ch = "Event channel",
  num = "Event number",
  val = "Event value",
  info = "Pitch bend",
}
-- changes a column of all selected lines by d (for the first of list), in the unit of the column. how: see E.plan
local function change(list, key, d, how)
  local x, ok, more = list[1], nil, nil
  local k = x.k and "events" or x.it and "regions" or x.id and "marker" or page
  if k == "events" then
    local new = E.plan(O, list, key, d, how)
    if not new then
      return
    end
    after(x, new)
    act(LABEL[key], commit(new))
  elseif k == "regions" then
    act(key == "t" and "Move regions" or "Region length", function()
      return (key == "t" and E.move_regions or E.size_regions)(list, d, how)
    end)
  elseif k == "marker" then
    act(key == "t" and "Move markers" or "Marker length", function()
      return (key == "t" and E.move_markers or E.size_markers)(list, d, how)
    end)
  elseif k == "tempo" then
    local i0 = lead.i
    if key == "bpm" then
      act("Tempo", function()
        return E.set_tempo(list, d, how)
      end)
    else
      ok, more = act("Move tempo changes", function()
        return E.move_tempos(list, d, how)
      end)
      if ok then
        picked.tempo = {}
        for _, q in ipairs(more) do
          picked.tempo[("%.5f"):format(q)] = true
        end
        lead.id = ("%.5f"):format(max(1 / 960, x.q + d))
        load()
      end
    end
  elseif key == "t" then
    ok, more = act("Move time signatures", function()
      return E.move_signatures(list, d)
    end)
    if ok then
      picked.signature = {}
      for _, m in ipairs(more) do
        picked.signature["m" .. m] = true
      end
      lead.id = "m" .. x.m + d
      load()
    end
  end
  reveal(lead.i)
end
local function remove(name)
  local l, k = chosen(), kind()
  if #l == 0 then
    return
  end
  local i = lead.i
  if k == "events" then
    local new = {}
    for _, n in ipairs(l) do
      new[n] = { del = true }
    end
    act(type(name) == "string" and name or "Delete events", commit(new))
  elseif k == "regions" then
    act("Delete regions", function()
      return E.delete_regions(l)
    end)
  elseif k == "marker" then
    act("Delete markers", function()
      return E.delete_markers(l)
    end)
  elseif k == "tempo" then
    act("Delete tempo changes", function()
      return E.delete_tempos(l)
    end)
  else
    for n = #l, 1, -1 do
      if l[n].key then
        table.remove(l, n)
      end
    end
    if #l > 0 then
      act("Delete time signatures", function()
        return E.delete_signatures(l)
      end)
    else
      U.say("A project always has a key.")
    end
  end
  picked[page] = picked[page] and {}
  if #rows > 0 then
    lead = { i = min(i, #rows) }
    to_lead(lead.i)
  end
end
local function playhead()
  return r.GetPlayState() & 1 == 1 and r.GetPlayPosition() or r.GetCursorPosition()
end
local begin
local function pick_new(want)
  for i, x in ipairs(rows) do
    if want(x) then
      to_lead(i)
      anchor = i
      choose({ [x] = true })
      return x
    end
  end
end
local function add(exact)
  local k, at = kind(), playhead()
  local q = E.qn(at)
  if k == "regions" then
    U.say("Events belong to a MIDI region. Open one: double-click it in this list.")
    return
  elseif k == "events" then
    local t = E.playhead(O, at)
    if not t then
      U.say("The playhead is not inside this region.", true)
      return
    end
    local n = E.new(O, create.event, t)
    local new = { [n] = {} }
    for _, x in ipairs(O.rows) do
      if x.f & 1 == 1 then
        new[x] = { f = x.f & ~1 }
      end
    end
    if hidden[create.event] then
      hidden[create.event] = false
    end
    act("Create event", commit(new))
    pick_new(function(x)
      return x.f & 1 == 1 and x.t == n.t and x.k == n.k
    end)
  elseif k == "marker" then
    if not exact then
      local m, a, b = E.bar_of(q)
      q = q - a < b - q and a or b
    end
    local to
    if create.marker == "area" then
      local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
      if b > a then
        q, to = E.qn(a), E.qn(b)
      else
        local m = E.bar_of(q)
        local _, x = r.TimeMap_GetMeasureInfo(0, m)
        local _, y = r.TimeMap_GetMeasureInfo(0, m + 8)
        q, to = x, y
      end
    end
    local ok, new
    ok = act("Create marker", function()
      new, ok = E.new_marker(q, to)
      return new, ok
    end)
    if new then
      pick_new(function(x)
        return x.id == new
      end)
      begin("name")
    end
  elseif k == "tempo" then
    q = floor(q * 960 + 0.5) / 960
    if act("Create tempo change", function()
      return E.new_tempo(q)
    end) then
      pick_new(function(x)
        return abs(x.q - q) < 1e-4
      end)
    end
  else
    local ok, more = act("Create time signature", function()
      return E.new_signature(q)
    end)
    if ok then
      pick_new(function(x)
        return not x.key and x.m == more[1]
      end)
    end
  end
end
local function copy()
  if kind() ~= "events" then
    return
  end
  local l = chosen()
  if #l > 0 then
    clip = E.copy(O, l)
  end
  return #l > 0
end
local function paste(q)
  if kind() ~= "events" then
    U.say("Open a MIDI region first: events are pasted into it.")
    return
  end
  if not clip then
    U.say("Nothing to paste: copy events first.")
    return
  end
  local new, out = E.paste(O, clip, q)
  if #clip == out then
    U.say("There is no place for them in this region: it ends before.", true)
    return
  end
  act("Paste events", commit(new))
  for i, x in ipairs(rows) do
    if is_sel(x) then
      to_lead(i)
      anchor = i
      break
    end
  end
  if out > 0 then
    U.say(out .. " of " .. #clip .. " events lie outside of the region and were left out.", true)
  end
end
-- the first selected one goes there, the others keep their distance
local function to_playhead()
  local l, k = chosen(), kind()
  if #l == 0 or k == "signature" then
    return
  end
  if k == "events" then
    local t = E.playhead(O, playhead())
    if not t then
      U.say("The playhead is not inside this region.", true)
      return
    end
    change(l, "t", floor(t + 0.5) - l[1].t)
  else
    change(l, "t", E.qn(playhead()) - l[1].q)
  end
end
-- nothing selected: all notes. Not the controllers, their curves would become steps
local function quantize()
  if kind() ~= "events" then
    return
  end
  local l = chosen()
  if #l == 0 then
    for _, n in ipairs(rows) do
      if n.k == "note" then
        l[#l + 1] = n
      end
    end
  end
  local new, out = E.grid(O, l, grid)
  if next(new) then
    after(rows[lead.i], new)
    act("Quantize events", commit(new))
    reveal(lead.i)
  end
  if out > 0 then
    U.say(
      out
        .. (out == 1 and " event stays" or " events stay")
        .. ": the next step of the grid is the end of the region."
    )
  end
end
local function octave(d)
  local l = {}
  for _, n in ipairs(kind() == "events" and chosen() or {}) do
    if n.k == "note" then
      l[#l + 1] = n
    end
  end
  if #l > 0 then
    change(l, "num", d)
  end
end
local function mute(list, v)
  local k = kind()
  if k == "regions" then
    act("Mute regions", function()
      return E.mute_regions(list, v and 1 or 0)
    end)
    return
  elseif k ~= "events" then
    return
  end
  local new = {}
  for _, n in ipairs(list) do
    local f = n.f & ~2 | (v and 2 or 0)
    if f ~= n.f then
      new[n] = { f = f }
    end
  end
  if next(new) then
    act("Mute events", commit(new))
  end
end
local function is_mute(x)
  if x.k then
    return x.f & 2 == 2
  end
  return x.it and item_ok(x.it) and r.GetMediaItemInfo_Value(x.it, "B_MUTE") == 1
end
local function select_all()
  local s = {}
  for _, x in ipairs(rows) do
    s[x] = true
  end
  choose(s)
end
local function invert()
  local s = {}
  for _, x in ipairs(rows) do
    if not is_sel(x) then
      s[x] = true
    end
  end
  choose(s)
end
local function equal()
  local a, s = rows[lead.i], {}
  if not (a and a.k) then
    return
  end
  for _, x in ipairs(rows) do
    if x.k == a.k and E.get(x, "num") == E.get(a, "num") and (a.k ~= "prog" or a.m == x.m) then
      s[x] = true
    end
  end
  choose(s)
end
local function color() -- a colour for the selected markers
  local l = chosen(rows[lead.i])
  local ok, c = r.GR_SelectColor(r.GetMainHwnd(), l[1].c & 0xFFFFFF)
  if ok ~= 0 then
    act("Marker colour", function()
      return E.color_markers(l, c | 0x1000000)
    end)
  end
end

-- places and lengths in the parts that are shown
-- -----------------------------------------------------------------------------------------------
local CLOCK = { 3600, 60, 1, 1 / 30, 1 / 2400 }
local function clock_units()
  local f = r.TimeMap_curFrameRate(0)
  if f > 0 then
    CLOCK[4], CLOCK[5] = 1 / f, 1 / f / 80
  end
  return CLOCK
end
local function pos_parts(q) -- {numbers}, {size of each}, "bar" or "clock"
  if as_time then
    return E.clock(E.time(q)), clock_units(), "clock"
  end
  if relative and O and q >= O.q0 - 1e-6 then
    local p, u = E.length(O.q0, q)
    for i = 1, 4 do
      p[i] = p[i] + 1
    end
    return p, u, "bar"
  end
  local p, u = E.place(q)
  return p, u, "bar"
end
local function pos_step(q, part, n)
  if as_time then
    return E.qn(max(0, E.time(q) + n * clock_units()[part]))
  elseif part == 1 and not (relative and O) then
    return E.step(q, 1, n)
  end
  local _, u = pos_parts(q)
  return q + n * u[part]
end
local function pos_typed(s)
  if as_time then
    local t = E.from_clock(s)
    return t and E.qn(t)
  end
  local p = E.numbers(s)
  if not p then
    return
  end
  if relative and O then
    for i = 1, 4 do
      p[i] = (p[i] or 1) - 1
    end
    return O.q0 + E.from_length(O.q0, p)
  end
  return E.from_place(p)
end
local function len_parts(a, b)
  if absolute then
    return pos_parts(b)
  elseif as_time then
    return E.clock(E.time(b) - E.time(a), true), clock_units(), "clock"
  end
  local p, u = E.length(a, b)
  return p, u, "bar"
end
local function len_step(a, b, part, n)
  if absolute then
    return pos_step(b, part, n)
  elseif as_time then
    return E.qn(E.time(b) + n * clock_units()[part])
  end
  local _, u = E.length(a, b)
  return b + n * u[part]
end
local function len_typed(a, s)
  if absolute then
    return pos_typed(s)
  elseif as_time then
    local t = E.from_clock(s, true)
    return t and E.qn(E.time(a) + t)
  end
  local p = E.numbers(s)
  return p and a + E.from_length(a, p)
end
local function q_of(x)
  return x.k and E.q(O, x.t) or x.q
end
local function e_of(x)
  return x.k and (x.b and E.q(O, x.b)) or x.e
end

-- columns
-- ---------------------------------------------------------------------------------------------------------------------------------
-- each column: {key, title, x, w, how it is drawn}. The first plan that fits is taken: a narrow
-- panel leaves out what can be missed
local ROW, HEAD, BAR = 20, 21, 10
-- width of a figure and of a point: all figures stand below each other
local dw, dot = nil, nil
local measured
local function measure()
  if measured == U.k then
    return
  end
  measured = U.k
  dw = 0
  for i = 0, 9 do
    dw = max(dw, U.width(tostring(i), 11))
  end
  dot = max(U.width(".", 11), U.width(":", 11))
end
-- {right edge of each number, its left edge}, whole width. short: fewer figures for the bars, of a
-- length
local function slots(style, short, tight)
  local n = style == "clock" and { short and 1 or 2, 2, 2, 2, 2 }
    or { short or digits[1], digits[2], digits[3], 3 }
  local o, x = {}, 0
  for i, k in ipairs(n) do
    if i > 1 then
      x = x + dot + (tight and 0 or px(style == "clock" and 1 or 2))
    end
    o[i] = { x + k * dw, x }
    x = x + k * dw
  end
  return o, x
end
local S = {} -- the slots of the drawn list
local function columns(w)
  measure()
  digits[1] = max(w < px(250) and 2 or 3, bars)
  local k, pad = kind(), px(4)
  local style = as_time and "clock" or "bar"
  local plan
  local ps, pw = slots(style)
  local ls, lw = slots(style, k == "events" and not absolute and (as_time or 2) or nil)
  S = { t = ps, len = ls, tw = pw, lw = lw }
  local P, L = pw + 2 * pad, lw + 2 * pad
  if k == "events" then
    local st, gl, ch, num, val, m =
      U.width("Program", 11) + pad,
      px(18),
      2 * dw + pad + px(3),
      max(U.width("G#-2", 11), 3 * dw) + pad + px(2),
      3 * dw + 2 * pad,
      px(17)
    local s1, w1 = slots(style, not absolute and 1 or nil)
    for i, p in ipairs({
      { m, st, ch, L },
      { 0, st, ch, L },
      { 0, st - px(1), ch - px(2), L - px(3), pos = px(2) },
      { 0, gl, ch, L },
      { 0, gl, 0, L },
      { 0, gl, 0, w1 + 2 * pad, true },
      "tight",
      { 0, gl, 0, 0 },
    }) do
      -- the figures closer together, and if that is not enough no length
      if p == "tight" then
        local a, b
        S.t, S.tw = slots(style, nil, true)
        a, b = slots(style, not absolute and 1 or nil, true)
        P = S.tw + 2 * pad
        p = { 0, gl, 0, b + 2 * pad }
        S.len, S.lw = a, b
      end
      plan = p
      if p[5] then
        S.len, S.lw = s1, w1
      end
      if p[1] + P - (p.pos or 0) + p[2] + p[3] + num + val + p[4] <= w then
        break
      end
    end
    P = P - (plan.pos or 0)
    local m, st, ch, L = table.unpack(plan)
    local over = max(0, w - (m + P + st + ch + num + val + L))
    local g = min(over // 6, px(16))
    local a = over > 0 and g or 0
    plan = {}
    if m > 0 then
      plan[1] = { "mute", "M", m, "mute" }
    end
    plan[#plan + 1] = { "t", "Position", P + a, "pos" }
    plan[#plan + 1] =
      { "kind", st > gl and "Status" or "", st + a, st > gl and "status" or "glyph" }
    if ch > 0 then
      plan[#plan + 1] = { "ch", "Ch", ch + a // 2, "num" }
    end
    plan[#plan + 1] = { "num", "Num", num + a, "num" }
    plan[#plan + 1] = { "val", "Val", L > 0 and val + a or nil, "num" }
    if L > 0 then
      plan[#plan + 1] = { "len", "Length/Info", nil, "len", most = L + px(26) }
    end
  elseif k == "regions" then
    local tr = U.w / U.k >= 460 and px(110) or 2 * dw + 2 * pad
    local rest = w - P - L - px(17)
    plan = {}
    if rest - tr > px(110) then
      plan[1] = { "mute", "M", px(17), "mute" }
      rest = rest - px(17)
    end
    plan[#plan + 1] = { "t", "Position", P, "pos" }
    local track = rest - tr >= px(58)
    if track then
      rest = rest - tr
    end
    plan[#plan + 1] = { "name", "Name", rest, "name" }
    if track then
      plan[#plan + 1] = { "track", tr > px(60) and "Track" or "Trk", tr, "track" }
    end
    plan[#plan + 1] = { "len", "Length", L, "len" }
    plan[#plan + 1] = { "go", "", nil, "go" }
  elseif k == "marker" then
    plan = {
      { "color", "", px(17), "color" },
      { "t", "Position", P, "pos" },
      { "name", U.w / U.k >= 280 and "Marker Name" or "Name", w - px(17) - P - L, "name" },
      { "len", "Length", nil, "len" },
    }
  elseif k == "tempo" then
    local bw, cw = 3 * dw + dot + 4 * dw + 2 * pad, px(24)
    local cs, c = slots("clock")
    local rest = w - P - bw
    S.clock = cs
    S.cw = c
    if rest < cw + c + 2 * pad then
      cs, c = slots("clock", true)
      S.clock, S.cw, S.short = cs, c, true
    end
    if rest < cw + c + 2 * pad then
      cw = 0
    end
    -- closer together
    if rest < c + 2 * pad then
      S.t, S.tw = slots(style, nil, true)
      cs, c = slots("clock", true, true)
      S.clock, S.cw = cs, c
      P = S.tw + 2 * pad
      rest = w - P - bw
    end
    plan = { { "t", "Position", P, "pos" }, { "bpm", "Tempo", bw, "bpm" } }
    if cw > 0 then
      plan[3] = { "curve", "", cw, "curve" }
    end
    if rest < c + 2 * pad then
      plan[#plan + 1] = { "curve", "", nil, "curve" }
    else
      plan[#plan + 1] = {
        "clock",
        rest >= px(130) and "SMPTE Position" or "SMPTE",
        nil,
        "clock",
        most = c + 2 * pad + px(30),
      }
    end
  else
    plan = {
      { "t", "Position", P, "pos" },
      { "type", "Type", px(52), "type" },
      { "value", "Value", nil, "value", most = px(130) },
    }
  end
  -- c[3] is the place now, c[5] the width
  local x = 0
  for _, c in ipairs(plan) do
    c[3], c[5] = x, c[3] or w - x
    x = x + c[5]
    c.key, c.title, c.how, c.x, c.w = c[1], c[2], c[4], c[3], c[5]
  end
  return plan
end
local EDIT = {
  t = true,
  len = true,
  ch = true,
  num = true,
  val = true,
  info = true,
  name = true,
  bpm = true,
  clock = true,
  value = true,
  bytes = true,
}
-- the column under the mouse means something else for some kinds: the last one is the value of a
-- bend, the bytes of a SysEx message
local function meaning(x, c)
  local k = c.key
  if x.k then
    if k == "len" then
      return x.k == "note" and "len"
        or x.k == "bend" and "info"
        or (x.k == "sysex" or x.k == "text") and "bytes"
        or x.k == "ctrl" and "control"
        or nil
    end
    if (k == "ch" or k == "num" or k == "val") and not E.get(x, k) then
      return
    end
  elseif k == "len" and not x.e or x.id and k == "len" and not x.area then
    return
  elseif x.key and k == "t" or x.first and k == "t" and page == "signature" then
    return
  end
  return k
end

-- figures
-- ---------------------------------------------------------------------------------------------------------------------------------
local function num(s, right, y, h, c) -- figures of one width, from the right
  s = tostring(s)
  for i = #s, 1, -1 do
    local z = s:sub(i, i)
    if z:find("%d") then
      U.text(z, right - dw, y, dw, h, 11, c, "c")
      right = right - dw
    else
      local w = z == "." and dot or U.width(z, 11)
      U.text(z, right - w, y, w + 1, h, 11, c)
      right = right - w
    end
  end
end
local function parts(p, style, sl, x, y, h, c, hot)
  for i, s in ipairs(sl) do
    if hot == i then
      U.box(x + s[2] - px(1), y + px(2), s[1] - s[2] + px(2), h - px(4), px(3), C.hover, 0.14)
    end
    num(style == "clock" and i > 1 and i < 5 and ("%2d"):format(p[i]) or p[i], x + s[1], y, h, c)
    if i < #sl then
      U.text(style == "clock" and i < 4 and ":" or ".", x + s[1], y, dot + px(1), h, 11, c)
    end
  end
end
local function part_at(sl, x, mx)
  for i = #sl, 2, -1 do
    if mx >= x + (sl[i][2] + sl[i - 1][1]) // 2 then
      return i
    end
  end
  return 1
end
-- where the numbers of a column stand
-- a last column does not spread over a wide window
local function wide(c)
  return min(c.w, c.most or c.w)
end
local function pos_x(c)
  return c.x + c.w - px(4) - S.tw
end
local function len_x(c)
  return c.x + wide(c) - px(4) - S.lw
end
local function clock_x(c)
  return c.x + wide(c) - px(4) - S.cw
end
local function part_of(x, c, mx)
  local k = meaning(x, c)
  if k == "t" then
    return part_at(S.t, pos_x(c), mx)
  elseif k == "len" then
    return part_at(S.len, len_x(c), mx)
  elseif k == "bpm" then
    return mx >= c.x + c.w - px(4) - 4 * dw - dot // 2 and 2 or 1
  elseif k == "value" then
    return 1
  end
  return 1
end

-- typing
-- ----------------------------------------------------------------------------------------------------------------------------------
local cols, modifiers = {}, nil
local function column(key)
  for i, c in ipairs(cols) do
    if c.key == key then
      return c, i
    end
  end
end
local function text_of(x, key) -- what stands in the line that is typed in
  if key == "t" then
    return table.concat((pos_parts(q_of(x))), as_time and ":" or " ")
  elseif key == "len" then
    return table.concat((len_parts(q_of(x), e_of(x))), as_time and ":" or " ")
  elseif key == "ch" or key == "val" or key == "info" then
    return tostring(E.get(x, key))
  elseif key == "num" then
    return (x.k == "note" or x.k == "poly") and E.note_name(E.get(x, "num"))
      or tostring(E.get(x, "num"))
  elseif key == "name" then
    return x.it and E.region_name(x) or x.name
  elseif key == "bpm" then
    return (("%.4f"):format(x.bpm):gsub("0+$", ""):gsub("%.$", ""))
  elseif key == "clock" then
    return table.concat(E.clock(x.t), ":")
  elseif key == "value" then
    return x.n .. "/" .. x.d
  elseif key == "bytes" then
    return x.k == "sysex" and E.hex(x.m) or x.m:sub(3)
  end
end
local function typed(x, key, s, how, list)
  local v
  list = list or chosen(x)
  local function wrong(t)
    U.say(t, true)
  end
  if key == "t" then
    v = pos_typed(s)
    if not v then
      return wrong(
        as_time and "Type a time: hours:minutes:seconds:frames."
          or "Type bar, beat, division and tick, for example 5 3 1 1."
      )
    end
    if x.k then
      local d = E.way(O, x.t, v - q_of(x))
      local lo, hi = E.limits(O, x, "t")
      change(list, "t", d, how)
      if x.t + d < lo or x.t + d > hi then
        U.say("This place lies outside of the region: the event stays inside.", true)
      end
    elseif page == "signature" then
      change(list, "t", (E.bar_of(v)) - x.m)
    else
      change(list, "t", v - x.q, how)
    end
  elseif key == "clock" then
    v = E.from_clock(s)
    if not v then
      return wrong("Type a time: hours:minutes:seconds:frames.")
    end
    change(list, "t", E.qn(v) - x.q, how)
  elseif key == "len" then
    v = len_typed(q_of(x), s)
    if not v then
      return wrong("Type bars, beats, divisions and ticks, for example 0 1 0 0.")
    end
    if x.k then
      change(list, "len", floor(E.ticks(O, v) + 0.5) - x.b, how)
    else
      change(list, "len", v - x.e, how)
    end
  elseif key == "ch" or key == "val" or key == "info" or key == "num" then
    v = key == "num" and (x.k == "note" or x.k == "poly") and E.note_number(s) or tonumber(s)
    if not v then
      return wrong(
        key == "num" and "Type a note, for example C#3, or a number from 0 to 127."
          or "Type a number."
      )
    end
    change(list, key, floor(v + 0.5) - E.get(x, key), how)
  elseif key == "bpm" then
    v = tonumber((s:gsub(",", ".")))
    if not v then
      return wrong("Type a tempo, for example 128.5.")
    end
    change(list, "bpm", max(E.SLOW, min(E.FAST, v)) - x.bpm, how)
  elseif key == "name" then
    if x.it then
      act("Rename region", function()
        return E.name_region(x, s)
      end)
    else
      act("Rename marker", function()
        return E.name_marker(x, s)
      end)
    end
  elseif key == "value" then
    local n, d = s:match("^%s*(%d+)%s*[/ ]%s*(%d+)%s*$")
    n, d = tonumber(n), tonumber(d)
    if not n or n < 1 or d < 1 or d > 64 or d & d - 1 ~= 0 then
      return wrong("Type a time signature, for example 7/8.")
    end
    act("Time signature", function()
      return E.set_signature(list, n, d)
    end)
  elseif key == "bytes" then
    local m
    if x.k == "sysex" then
      m = E.from_hex(s)
      if not m then
        return wrong("Type hexadecimal bytes from 00 to 7F, for example F0 7E 7F 09 01 F7.")
      end
    else
      m = x.m:sub(1, 2) .. s
    end
    if m ~= x.m then
      after(x, { [x] = { m = m } })
      act(x.k == "sysex" and "Edit SysEx" or "Edit text", commit({ [x] = { m = m } }))
    end
  end
end
function begin(key) -- types in a column of the line of the keyboard
  local x = rows[lead.i]
  if not x then
    return
  end
  local c = key and column(key) or cols[1]
  if not c then
    return
  end
  local k = meaning(x, c)
  if not k or not EDIT[k] or k == "value" and x.key then
    return
  end
  reveal(lead.i)
  T = { key = c.key, kind = kind(), project = r.EnumProjects(-1), guid = x.k and O.guid }
  -- what is typed belongs to these lines, whatever is chosen when it is finished
  local project, list, o, what = r.EnumProjects(-1), chosen(x), x.k and O, kind()
  U.type("cell", text_of(x, k), function(s)
    T = nil
    local l = project == r.EnumProjects(-1) and (o and list or E.again(list, what))
    if not l or o and not E.alive(o) then
      U.say(E.GONE, true)
      return
    end
    local now, i = O, lead
    if o then
      O = o
    end
    typed(l[1], k, s, M.alt and "same" or nil, l)
    if o and O == o then
      O = now
    end
    if not (open and o and open.it == o.it) and o then
      lead = i
    end
  end)
  U.edit.stop = function()
    T = nil
  end
  U.keep = true
  -- nothing typed: nothing rounded
  local was = U.edit.text
  local done = U.edit.done
  U.edit.done = function(s)
    if s == was then
      T = nil
    else
      done(s)
    end
  end
  U.edit.keys = function(c)
    modifiers()
    if c == 9 then
      local at = select(2, column(T.key))
      U.finish(true)
      local y = rows[lead.i]
      if not y then
        return true
      end
      for n = 1, #cols do
        local z = cols[(at - 1 + (M.shift and -n or n)) % #cols + 1]
        local k = meaning(y, z)
        if k and EDIT[k] and not (k == "value" and y.key) then
          begin(z.key)
          break
        end
      end
      return true
    elseif c == U.KEY.up or c == U.KEY.down then
      local key = T.key
      U.finish(true)
      local i = lead.i + (c == U.KEY.up and -1 or 1)
      if rows[i] then
        to_lead(i)
        anchor = i
        choose({ [rows[i]] = true })
        begin(key)
      end
      return true
    end
  end
end

-- dragging
-- --------------------------------------------------------------------------------------------------------------------------------
-- D = {row, rows, key, part, n (steps), d (way), how, o (the events before)}. The list shows where
-- it goes, the project changes once, when the mouse lets go: what somebody else
-- does in the meantime, also Undo, stays whole
local function start_drag(x, c, part)
  local k = meaning(x, c)
  if
    not k
    or k == "name"
    or k == "clock"
    or k == "control"
    or k == "bytes"
    or not EDIT[k]
    or k == "value" and x.key
  then
    return
  end
  D = {
    row = x,
    key = k,
    part = part,
    n = 0,
    d = 0,
    o = x.k and O or nil,
    page = kind(),
    project = r.EnumProjects(-1),
  }
  D.rows = chosen(x)
end
local function cancel(why)
  if not D then
    return
  end
  D = nil
  M.held = nil
  load()
  if why then
    U.say(why, true)
  end
end
local function drag_d(n) -- the way of the first line after n steps
  local x, k = D.row, D.key
  if k == "t" then
    if page == "signature" then
      return n
    end
    if x.k then
      local q = E.q(D.o, x.t)
      return E.way(D.o, x.t, pos_step(q, D.part, n) - q)
    end
    return pos_step(x.q, D.part, n) - x.q
  elseif k == "len" then
    local a, b = q_of(x), e_of(x)
    local v = len_step(a, b, D.part, n)
    if x.k then
      return E.way(D.o, x.b, v - b)
    end
    return v - b
  elseif k == "bpm" then
    return n * (D.part == 1 and 1 or 0.01)
  end
  return n
end
local function drag(dy)
  local fine = M.shift and not M.alt
  local tick = (D.key == "t" or D.key == "len") and D.part >= (as_time and 5 or 4)
    or D.key == "bpm" and D.part == 2
  local n = floor(
    -dy
        / U.k
        * (D.key == "info" and (fine and 1 or 32) or tick and (fine and 0.25 or 1) or (D.key == "t" or D.key == "len" or D.key == "value") and 0.15 or fine and 0.1 or 0.5)
      + 0.5
  )
  local how = M.alt and (M.shift and "same" or "past") or nil
  if n == D.n and how == D.how then
    return
  end
  D.n, D.how, U.dirty = n, how, true
  D.d = drag_d(n)
  if D.o then
    if E.locked(D.o.it) then
      cancel("This region is locked. Take the tick from Lock Time Position first.")
      return
    end
    local new
    new, D.way = E.plan(D.o, D.rows, D.key, D.d, how)
    if not new then
      D.way = 0
    end
  elseif not how then -- all stop together
    for _, x in ipairs(D.rows) do
      if D.key == "bpm" then
        D.d = D.d < 0 and max(D.d, min(0, E.SLOW - x.bpm)) or min(D.d, max(0, E.FAST - x.bpm))
      elseif D.key == "len" and x.e then
        D.d = max(D.d, min(0, 1 / 960 - (x.e - x.q)))
      elseif D.key == "t" then
        D.d = max(D.d, page == "signature" and 1 - x.m or -x.q)
      elseif D.key == "value" then
        D.d = max(D.d, 1 - x.n)
      end
    end
  end
end
local function drop() -- the button went up: one undo step
  local g = D
  D = nil
  if g.n == 0 or g.d == 0 then
    return
  end
  local l = g.o and g.rows or E.again(g.rows, g.page)
  if not l then
    load()
    U.say(E.GONE, true)
    return
  end
  -- stopped at its limit: nothing done
  if g.o then
    O = g.o
    change(l, g.key, g.d, g.how)
    if O == g.o then
      load()
    end
  elseif g.key == "value" then
    act("Time signature", function()
      return E.set_signature(l, l[1].n + g.d)
    end)
  else
    change(l, g.key, g.d, g.how)
  end
end
local in_drag = {}
local function way(x, key)
  if D and D.key == key and (x == D.row or in_drag[x]) then
    local d = D.way or D.d
    if D.how == "same" and x ~= D.row and not D.o then
      if key == "t" then
        d = D.row.q + d - x.q
      elseif key == "bpm" then
        d = D.row.bpm + d - x.bpm
      end
    end
    return d
  end
  return 0
end

-- mouse in the list
-- ---------------------------------------------------------------------------------------------------------------------------
local function controllers(x, mx, my)
  local m, now = {}, E.get(x, "num")
  local all = {}
  for _, n in ipairs({ 1, 2, 4, 5, 7, 10, 11, 64, 65, 66, 67, 71, 72, 73, 74, 75, 91, 93 }) do
    m[#m + 1] = {
      n .. "  " .. (E.CONTROL[n] or ""),
      function()
        change(chosen(x), "num", n - now, "same")
      end,
      on = n == now,
    }
  end
  for a = 0, 127, 16 do
    local l = {}
    for n = a, a + 15 do
      l[#l + 1] = {
        n .. (E.CONTROL[n] and "  " .. E.CONTROL[n] or ""),
        function()
          change(chosen(x), "num", n - now, "same")
        end,
        on = n == now,
      }
    end
    all[#all + 1] = { a .. " to " .. a + 15, sub = l }
  end
  m[#m + 1] = { "-" }
  m[#m + 1] = { "All Controllers", sub = all }
  U.menu(m, mx, my)
end
local function values(x, mx, my) -- time signatures or keys
  local m = {}
  if x.key then
    for i, k in ipairs(E.KEYS) do
      if i == 13 then
        m[#m + 1] = { "-" }
      end
      m[#m + 1] = {
        k,
        function()
          E.set_key(i)
          load()
        end,
        on = i == E.key(),
      }
    end
  else
    for _, q in ipairs({
      "2/4",
      "3/4",
      "4/4",
      "5/4",
      "6/4",
      "7/4",
      "-",
      "3/8",
      "5/8",
      "6/8",
      "7/8",
      "9/8",
      "12/8",
      "-",
      "2/2",
      "3/2",
      "7/16",
    }) do
      if q == "-" then
        m[#m + 1] = { "-" }
      else
        m[#m + 1] = {
          q,
          function()
            typed(x, "value", q)
          end,
          on = q == x.n .. "/" .. x.d,
        }
      end
    end
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Other...",
      function()
        begin("value")
      end,
    }
  end
  U.menu(m, mx, my)
end
local function curves(x, mx, my)
  U.menu(
    {
      {
        "Step: the tempo changes at once",
        function()
          act("Tempo curve", function()
            return E.set_curve(chosen(x), false)
          end)
        end,
        on = not x.line,
        off = not x.i,
      },
      {
        "Ramp: slowly to the next tempo",
        function()
          act("Tempo curve", function()
            return E.set_curve(chosen(x), true)
          end)
        end,
        on = x.line,
        off = not x.i,
      },
    },
    mx,
    my
  )
end
local edit_menu
local function press(x, i, c, a, mx)
  U.keep = true
  local k = c and meaning(x, c)
  if M.ctrl and not M.shift then
    local s = {}
    for _, y in ipairs(rows) do
      if is_sel(y) then
        s[y] = true
      end
    end
    s[x] = not s[x] or nil
    choose(s)
    lead.i = i
    to_lead(i)
    anchor = i
    if not s[x] then
      return
    end
  elseif M.shift and not M.alt then
    local s = {}
    for j = min(anchor, i), max(anchor, i) do
      s[rows[j]] = true
    end
    choose(s)
    to_lead(i)
  else
    if not is_sel(x) then
      choose({ [x] = true })
    end
    anchor = i
    to_lead(i)
  end
  x = rows[lead.i] or x
  if a.double then
    M.held = nil
    D = nil
    if M.ctrl or M.shift then
      return
    end
    if kind() == "regions" and k ~= "t" and k ~= "len" then
      if x.midi then
        open_region(x.it)
      else
        U.say("This is an audio region: only MIDI regions have events.")
      end
    elseif k == "color" then
      color()
    elseif k then
      choose({ [x] = true })
      begin(c.key)
    end
    return
  end
  if k and not M.ctrl then
    start_drag(x, c, part_of(x, c, mx))
  end
end
local function release(x, c, mx, my) -- a click without a drag
  if M.ctrl or M.shift then
    return
  end
  if x then
    local k = c and meaning(x, c)
    if k == "mute" then
      mute(chosen(x), not is_mute(x))
      return
    elseif k == "go" and x.midi then
      M.last_id = ""
      open_region(x.it)
      return
    elseif k == "control" and mx >= c.x + wide(c) - px(18) and mx < c.x + wide(c) then
      controllers(x, mx, my)
      return
    elseif k == "value" and (x.key or mx >= c.x + wide(c) - px(22)) then
      values(x, mx, my)
      return
    elseif k == "curve" then
      curves(x, mx, my)
      return
    elseif k == "color" then
      M.last_id = ""
      U.menu(
        {
          { "Colour...", color },
          {
            "Default Colour",
            function()
              act("Marker colour", function()
                return E.color_markers(chosen(x), 0)
              end)
            end,
            off = not x.own,
          },
        },
        mx,
        my
      )
      return
    end
    if #chosen() > 1 then
      choose({ [x] = true })
    end
    if page == "marker" then
      r.SetEditCurPos2(0, x.at, true, true)
    end
  else
    choose({})
  end
end

-- keyboard
-- --------------------------------------------------------------------------------------------------------------------------------
local function move(d)
  if #rows == 0 then
    return
  end
  local i = d == "first" and 1
    or d == "last" and #rows
    or max(1, min(#rows, lead.i + (is_sel(rows[lead.i]) and d or 0)))
  if M.shift then
    local s = {}
    for j = min(anchor, i), max(anchor, i) do
      s[rows[j]] = true
    end
    choose(s)
  else
    choose({ [rows[i]] = true })
    anchor = i
  end
  to_lead(i)
end
-- as they are with this key, not as in the last round
function modifiers()
  local cap = floor(gfx.mouse_cap)
  M.ctrl, M.shift, M.alt = cap & 4 ~= 0, cap & 8 ~= 0, cap & 16 ~= 0
end
local function key(c)
  local K = U.KEY
  modifiers()
  if D and c == K.escape then
    M.held = nil
    cancel()
    return true
  end
  if M.ctrl or c < 27 and c ~= 8 and c ~= 9 and c ~= 13 then
    if M.alt or M.shift then
      return false
    end
    if c == 1 then
      select_all()
    elseif c == 3 and kind() == "events" then
      copy()
    elseif c == 24 and kind() == "events" then
      if copy() then
        remove("Cut events")
      end
    elseif c == 22 and kind() == "events" then
      paste(E.qn(playhead()))
    elseif c == 9 then
      return true
    else
      return false
    end
    return true
  end
  if M.alt then
    return false
  end
  if c == K.up then
    move(-1)
  elseif c == K.down then
    move(1)
  elseif c == K.pageup then
    move(-max(1, shown - 1))
  elseif c == K.pagedown then
    move(max(1, shown - 1))
  elseif c == 1752132965 then
    move("first")
  elseif c == 6647396 then
    move("last")
  elseif c == 8 or c == K.delete then
    remove()
  elseif c == K.enter then
    local x = rows[lead.i]
    if x and kind() == "regions" and x.midi then
      open_region(x.it)
    else
      begin("t")
      if not U.edit then
        begin(page == "signature" and "value" or "bpm")
      end
    end
  elseif c == 9 then
    begin("t")
    if not U.edit then
      begin(page == "signature" and "value" or "bpm")
    end
  elseif c == K.right and kind() == "regions" then
    local x = rows[lead.i]
    if x and x.midi then
      open_region(x.it)
    end
  elseif c == K.left and kind() == "events" then
    up()
  elseif c == K.escape and U.said() then
    U.say()
  else
    return false
  end
  return true
end

-- drawing
-- ---------------------------------------------------------------------------------------------------------------------------------
local BW, BH = 27, DARK and 19 or 18
-- how: true lit, "off" cannot be used
local function button(name, x, y, w, icon, text, tip, how)
  local off, h = how == "off", px(BH)
  local a = U.hit(name, x, y, w, h, tip)
  U.box(x, y, w, h, px(5), off and C.b_dead or how and C.on or C.b_button)
  if not off and a.over then
    U.box(x, y, w, h, px(5), C.hover, a.held and 0.16 or 0.07)
  end
  if icon then
    U.icon(icon, x, y, w, h, off and 0.4 or 0.87)
  elseif text then
    U.text(
      text,
      x + px(4),
      y,
      w - px(8),
      h,
      11,
      off and C.b_small or how and C.on_text or C.b_text,
      "c"
    )
  end
  if off then
    return { over = a.over }
  end
  return a
end
local function pop(name, x, y, w, text, tip, off) -- a pop-up menu
  local h = px(BH)
  local a = U.hit(name, x, y, w, h, tip)
  U.box(x, y, w, h, px(5), off and C.b_dead or C.b_button)
  if a.over and not off then
    U.box(x, y, w, h, px(5), C.hover, a.held and 0.16 or 0.07)
  end
  U.text(text, x + px(9), y, w - px(27), h, 11, off and C.b_small or C.b_text)
  U.icon("updown", x + w - px(17), y, px(10), h, off and 0.3 or 0.8)
  if off then
    return {}
  end
  return a
end
local function band(y, h, c, line)
  U.rect(0, y, U.w, h, c or C.b_head)
  if line then
    U.rect(0, y + h - 1, U.w, 1, line)
  end
  return y + h
end
local function tabs(y)
  local x, w, h, by = px(8), U.w - px(16), px(BH), y + px(6)
  local tw = min(w, px(4 * 75))
  x = (U.w - tw) // 2
  band(y, px(32), nil, C.b_line)
  U.box(x, by, tw, h, px(6), C.le_tab)
  local at = { [0] = x }
  local all, big = 0, 0
  for _, q in ipairs(PAGES) do
    local n = U.width(q[2], 11)
    all = all + n
    big = max(big, n)
  end
  -- narrow: as wide as their words
  for i, q in ipairs(PAGES) do
    at[i] = big + px(12) <= tw // 4 and x + tw * i // 4
      or i == 4 and x + tw
      or at[i - 1] + U.width(q[2], 11) + (tw - all) // 4
  end
  for i, q in ipairs(PAGES) do
    local on = q[1] == page
    local a = U.hit("tab_" .. q[1], at[i - 1], by, at[i] - at[i - 1], h)
    if on then
      U.box(at[i - 1], by, at[i] - at[i - 1], h, px(6), C.on)
    elseif a.over then
      U.box(at[i - 1], by, at[i] - at[i - 1], h, px(6), C.hover, 0.06)
    end
    if i > 1 and not on and PAGES[i - 1][1] ~= page then
      U.rect(at[i - 1], by + px(4), 1, h - px(8), C.le_split)
    end
    U.text(
      q[2],
      at[i - 1] + px(2),
      by,
      at[i] - at[i - 1] - px(4),
      h,
      11,
      on and C.on_text or C.b_text,
      "c"
    )
    if a.press then
      M.held = nil
      show(q[1])
    end
  end
  return y + px(32)
end
local function command(name)
  return function()
    r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_" .. name), 0)
  end
end
local function no_selection()
  for _, x in ipairs(rows) do
    if is_sel(x) then
      return false
    end
  end
  return true
end
function edit_menu()
  local k, none = kind(), no_selection()
  local ev = k == "events"
  local m = {
    {
      "Undo",
      function()
        r.Undo_DoUndo2(0)
        load()
      end,
      off = not r.Undo_CanUndo2(0),
    },
    {
      "Redo",
      function()
        r.Undo_DoRedo2(0)
        load()
      end,
      off = not r.Undo_CanRedo2(0),
    },
    { "-" },
  }
  if ev then
    m[#m + 1] = {
      "Cut",
      function()
        copy()
        remove("Cut events")
      end,
      off = none,
    }
    m[#m + 1] = { "Copy", copy, off = none }
    m[#m + 1] = {
      "Paste at Playhead",
      function()
        paste(E.qn(playhead()))
      end,
      off = not clip,
    }
    m[#m + 1] = {
      "Paste at Original Position",
      function()
        paste(clip.from)
      end,
      off = not clip,
    }
  end
  m[#m + 1] = { "Delete", remove, off = none }
  m[#m + 1] = { "-" }
  m[#m + 1] = { "Select All", select_all, off = #rows == 0 }
  m[#m + 1] = { "Invert Selection", invert, off = #rows == 0 }
  if ev then
    m[#m + 1] = { "Select Equal Events", equal, off = none }
  end
  if ev or k == "regions" then
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Mute",
      function()
        mute(chosen(), true)
      end,
      off = none,
    }
    m[#m + 1] = {
      "Unmute",
      function()
        mute(chosen(), false)
      end,
      off = none,
    }
  end
  if k == "marker" then
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Rename",
      function()
        begin("name")
      end,
      off = none,
    }
    m[#m + 1] = { "Colour...", color, off = none }
  end
  return m
end
local function functions_menu()
  local k, none = kind(), no_selection()
  local m
  if page == "event" then
    local ev = k == "events"
    m = {
      { "Move to Playhead", to_playhead, off = none },
      { "-" },
      { "Quantize", quantize, off = not ev },
      {
        "Octave Up",
        function()
          octave(12)
        end,
        off = not ev or none,
      },
      {
        "Octave Down",
        function()
          octave(-12)
        end,
        off = not ev or none,
      },
      { "-" },
      {
        "Delete Duplicates",
        function()
          local l = chosen()
          local new = E.doubles(O, #l > 0 and l or rows)
          if next(new) then
            act("Delete duplicates", commit(new))
          else
            U.say("There are no duplicates.")
          end
        end,
        off = not ev,
      },
    }
  elseif page == "marker" then
    m = {
      {
        "Create at Playhead",
        function()
          create.marker = "marker"
          add(true)
        end,
      },
      {
        "Create at the Nearest Bar Line",
        function()
          create.marker = "marker"
          add()
        end,
      },
      {
        "Create Arrangement Marker",
        function()
          create.marker = "area"
          add()
        end,
      },
      { "-" },
      { "Move to Playhead", to_playhead, off = none },
      {
        "Set Cycle to Marker",
        function()
          local x = chosen()[1]
          local e = x.area and x.to or x.e and E.time(x.e)
          if e then
            r.GetSet_LoopTimeRange2(0, true, true, x.at, e, false)
            r.GetSetRepeatEx(0, 1)
            r.UpdateTimeline()
          end
        end,
        off = none,
      },
      { "-" },
      { "REAPER's Region/Marker Manager", command("MARKER_LIST") },
    }
  elseif page == "tempo" then
    local x = rows[lead.i]
    m = {
      {
        "Ramp to the Next Tempo",
        function()
          act("Tempo curve", function()
            return E.set_curve(chosen(), true)
          end)
        end,
        off = none or not (x and x.i),
      },
      {
        "Tempo Changes at Once",
        function()
          act("Tempo curve", function()
            return E.set_curve(chosen(), false)
          end)
        end,
        off = none or not (x and x.i),
      },
      { "-" },
      { "Move to Playhead", to_playhead, off = none },
      { "-" },
      {
        "Tempo Track",
        function()
          r.Main_OnCommand(41046, 0)
        end,
        on = r.GetToggleCommandState(41046) == 1,
      },
      {
        "REAPER's Tempo Dialog...",
        function()
          r.EditTempoTimeSigMarker(0, x.i)
        end,
        off = not (x and x.i),
      },
    }
  else
    local x = rows[lead.i]
    m = {
      {
        "Tempo Track",
        function()
          r.Main_OnCommand(41046, 0)
        end,
        on = r.GetToggleCommandState(41046) == 1,
      },
      {
        "REAPER's Tempo Dialog...",
        function()
          r.EditTempoTimeSigMarker(0, x.i)
        end,
        off = not (x and x.i),
      },
    }
  end
  return m
end
local function show_all()
  for _, q in ipairs(KINDS) do
    hidden[q[1]] = false
  end
  setting("hide", "")
  seen = nil
  U.dirty = true
end
local function flip(name, v)
  setting(name, v and "1" or "0")
  seen = nil
  return v
end
local function view_menu()
  local m = {}
  if page == "event" then
    m = {
      {
        "Regions of the Selected Tracks Only",
        function()
          only = flip("tracks", not only)
        end,
        on = only,
      },
      { "-" },
    }
  end
  m[#m + 1] = {
    "Position and Length as Time",
    function()
      as_time = flip("time", not as_time)
    end,
    on = as_time,
  }
  if page == "event" then
    m[#m + 1] = {
      "Length as Absolute Position",
      function()
        absolute = flip("absolute", not absolute)
      end,
      on = absolute,
    }
    m[#m + 1] = {
      "Relative Position",
      function()
        relative = flip("relative", not relative)
      end,
      on = relative,
    }
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Filter Buttons",
      function()
        bands = flip("filters", not bands)
      end,
      on = bands,
    }
    m[#m + 1] = { "Show All Events", show_all }
  end
  m[#m + 1] = { "-" }
  m[#m + 1] = {
    "Follow the Playhead",
    function()
      follow = flip("follow", not follow)
    end,
    on = follow,
  }
  return m
end
local function menus(y)
  local h, by = px(BH), y + px(6)
  band(y, px(32), nil, C.le_edge)
  local x = px(8)
  if page == "event" then
    if
      button(
        "up",
        x,
        by,
        px(BW),
        "le_up",
        nil,
        "Up to the regions of the project",
        not open and "off"
      ).click
    then
      up()
    end
    x = x + px(BW + 6)
  end
  local l = {
    { "Edit", edit_menu },
    { page == "event" and "Functions" or "Options", functions_menu },
    { "View", view_menu },
  }
  local room = U.w - px(8 + BW + 6) - x
  local tw = 0
  for _, q in ipairs(l) do
    tw = tw + U.width(q[1], 11)
  end
  local extra = min(px(25), (room - tw) // 3)
  local arrows = extra >= px(22)
  if not arrows then
    extra = max(px(6), min(px(16), extra))
  end
  U.box(x, by, tw + 3 * extra, h, px(5), C.b_button)
  for i, q in ipairs(l) do
    local w = U.width(q[1], 11) + extra
    local a = U.hit("menu_" .. i, x, by, w, h)
    if a.over then
      U.box(x, by, w, h, px(5), C.hover, 0.07)
    end
    if i > 1 then
      U.rect(x, by + px(4), 1, h - px(8), C.le_split)
    end
    U.text(
      q[1],
      x + (arrows and px(7) or 0),
      by,
      arrows and w or w,
      h,
      11,
      C.b_text,
      not arrows and "c" or nil
    )
    if arrows then
      U.icon("b_chev", x + w - px(15), by, px(8), h, 0.8)
    end
    if a.press then
      M.held = nil
      if U.edit then
        U.finish(true)
      end
      U.menu(q[2](), x, by + h)
    end
    x = x + w
  end
  if
    button(
      "follow",
      x + px(6),
      by,
      px(BW),
      "le_catch",
      nil,
      "The list follows the playhead",
      follow
    ).click
  then
    follow = flip("follow", not follow)
  end
  return y + px(32)
end
local function filters(y)
  local h = px(51)
  band(y, h, C.le_band, C.le_edge)
  local g, w = px(5), U.w - px(16)
  local fits = { true, true, true }
  for j = 2, 3 do
    for _, q in ipairs(KINDS) do
      if U.width(q[j], 10) > (w + g) // 4 - g - px(7) then
        fits[j] = false
      end
    end
  end
  for i, q in ipairs(KINDS) do
    local n = (i - 1) % 4
    local x0, x1 = px(8) + (w + g) * n // 4, px(8) + (w + g) * (n + 1) // 4 - g
    local by, bh = y + px(6) + (i > 4 and px(22) or 0), px(16)
    local on = not hidden[q[1]]
    local a =
      U.hit("filter_" .. q[1], x0, by, x1 - x0, bh, q[1] == "text" and "Texts and lyrics" or q[2])
    U.box(x0, by, x1 - x0, bh, px(5), on and C.on or C.b_button)
    if a.over then
      U.box(x0, by, x1 - x0, bh, px(5), C.hover, 0.08)
    end
    local s = q[5]
    for j = 3, 2, -1 do
      if fits[j] then
        s = q[j]
      end
    end
    U.text(s, x0 + px(2), by, x1 - x0 - px(4), bh, 10, on and C.on_text or C.b_text, "c")
    if a.click then
      hidden[q[1]] = on
      local l = {}
      for _, z in ipairs(KINDS) do
        if hidden[z[1]] then
          l[#l + 1] = z[1]
        end
      end
      setting("hide", table.concat(l, " "))
      if open then
        load()
      end
      U.dirty = true
    end
  end
  return y + h
end
-- no room for the filter buttons, or they are switched off: what is missing in the list has to be
-- said
local function filtered(y)
  local n = 0
  for _, q in ipairs(KINDS) do
    if hidden[q[1]] then
      n = n + 1
    end
  end
  if n == 0 then
    return y
  end
  local h, w = px(22), U.width("Show All", 10) + px(16)
  band(y, h, C.le_band, C.le_edge)
  U.text(
    n .. (n == 1 and " kind of event is hidden" or " kinds of events are hidden"),
    px(10),
    y,
    U.w - w - px(22),
    h - 1,
    10,
    C.b_path
  )
  local a = U.hit("show_all", U.w - px(8) - w, y + px(3), w, px(15))
  U.box(U.w - px(8) - w, y + px(3), w, px(15), px(5), C.b_button)
  if a.over then
    U.box(U.w - px(8) - w, y + px(3), w, px(15), px(5), C.hover, 0.08)
  end
  U.text("Show All", U.w - px(8) - w, y + px(3), w, px(15), 10, C.b_text, "c")
  if a.click then
    show_all()
  end
  return y + h
end
local function makers(y) -- the button that creates, the kind, the grid
  local h, by = px(32), y + px(6)
  band(y, h)
  local x = px(8)
  local inside = kind() ~= "regions"
  local what = page == "event" and "Create an event at the playhead"
    or page == "marker" and "Create a marker at the playhead, on the nearest bar line"
    or page == "tempo" and "Create a tempo change at the playhead"
    or "Create a time signature at the bar of the playhead"
  if button("create", x, by, px(BW), "b_plus", nil, what, not inside and "off").click then
    add()
  end
  x = x + px(BW + 6)
  local function kinds(l, now, fn)
    local m = {}
    for _, q in ipairs(l) do
      m[#m + 1] = {
        q[2],
        function()
          fn(q[1])
        end,
        on = q[1] == now,
      }
    end
    return m
  end
  if page == "event" then
    local w = min(px(104), (U.w - px(16 + 2 * BW + 18)) // 2)
    local s
    for _, q in ipairs(KINDS) do
      if q[1] == create.event then
        s = U.width(q[2], 11) <= w - px(27) and q[2] or q[3]
      end
    end
    if create.event == "text" then
      s = "Text"
    end
    if pop("create_kind", x, by, w, s, "What + creates", not inside).press then
      M.held = nil
      local l = {}
      for i, q in ipairs(KINDS) do
        l[i] = { q[1], q[1] == "text" and "Text" or q[2] }
      end
      U.menu(
        kinds(l, create.event, function(v)
          create.event = v
          setting("create", v)
        end),
        x,
        by + px(BH)
      )
    end
    local qx = U.w - px(8 + BW)
    if
      button(
        "quantize",
        qx,
        by,
        px(BW),
        nil,
        "Q",
        "Quantize the selected events, or all",
        not inside and "off"
      ).click
    then
      quantize()
    end
    local name, gl = "", {}
    for _, g in ipairs(E.grids()) do
      if g[2] > 0 then
        gl[#gl + 1] = { g[2], g[1] }
        if abs(g[2] - grid) < 1e-6 then
          name = g[1]
        end
      end
    end
    local gw = min(px(118), qx - px(6) - (x + w + px(6)))
    local gx = qx - px(6) - gw
    local lw = U.width("Quantize:", 11)
    if gx - x - w > lw + px(14) then
      U.text("Quantize:", gx - lw - px(6), by, lw + 2, px(BH), 11, C.le_title)
    end
    if U.width(name, 11) > gw - px(27) then
      name = name:gsub(" Note", ""):gsub("Triplet %((.-)%)", "T"):gsub(" T$", "T")
    end
    if pop("grid", gx, by, gw, name, "The grid for Q", not inside).press then
      M.held = nil
      U.menu(
        kinds(gl, grid, function(v)
          grid = v
          setting("grid", v)
        end),
        gx,
        by + px(BH)
      )
    end
  elseif page == "marker" then
    local l = { { "marker", "Marker" }, { "area", "Arrangement Marker" } }
    local w = min(px(150), U.w - x - px(8))
    if
      pop(
        "create_kind",
        x,
        by,
        w,
        create.marker == "area" and l[2][2] or l[1][2],
        "What + creates. An arrangement marker takes the length of the cycle, or eight bars"
      ).press
    then
      M.held = nil
      U.menu(
        kinds(l, create.marker, function(v)
          create.marker = v
          U.dirty = true
        end),
        x,
        by + px(BH)
      )
    end
  end
  return y + h
end
local function head(y, w)
  local h = px(HEAD)
  U.rect(0, y, U.w, h, C.b_list)
  U.rect(0, y + h - 1, U.w, 1, C.le_under)
  for i, c in ipairs(cols) do
    if i > 1 then
      U.rect(c.x, y + px(4), 1, h - px(8), C.le_sep)
    end
    U.text(
      c.title,
      c.x + px(2),
      y,
      (c.most and min(c.w, c.most) or c.w) - px(3),
      h - 1,
      10,
      C.le_title,
      "c"
    )
  end
  return y + h
end
local function cell(x, c, y, h, ink, hot) -- hot: the part under the mouse, or true
  local k, cx, w = meaning(x, c), c.x, c.w
  if
    T
    and not T.gone
    and c.key == T.key
    and U.edit
    and U.edit.id == "cell"
    and x == rows[lead.i]
  then
    local tx, tw = cx + px(2), w - px(4)
    if (k == "t" or k == "len") and tw < px(74) then
      tx = max(px(2), cx + w - px(78))
      tw = px(76)
    end
    U.box(tx, y + 1, tw, h - 2, px(3), C.b_field)
    U.typing(
      "cell",
      tx + px(3),
      y,
      tw - px(6),
      h,
      11,
      C.text,
      k ~= "name" and k ~= "bytes" and "r" or nil
    )
    return
  end
  local how = c.how
  if how == "pos" then
    if x.key or x.first and page == "signature" then
      return
    end
    local q = q_of(x)
    if page == "signature" and D and D.key == "t" and way(x, "t") ~= 0 then
      q = E.step(q, 1, way(x, "t"))
    else
      local d = way(x, "t")
      q = x.k and d ~= 0 and E.q(O, x.t + d) or q + (x.k and 0 or d)
    end
    local p, _, style = pos_parts(max(q, x.k and q or 0))
    parts(p, style, S.t, pos_x(c), y, h, x.first and page == "tempo" and C.le_quiet or ink, hot)
  elseif how == "len" then
    if k == "len" or x.e or x.id then
      if x.id and not x.e then
        U.text("∞", cx, y, len_x(c) + S.len[3][1] + px(4) - cx, h, 12, C.le_quiet, "r")
        return
      end
      local d = way(x, "len")
      local e = x.k and E.q(O, x.b + d + way(x, "t")) or x.e + d + way(x, "t")
      local q = x.k and E.q(O, x.t + way(x, "t")) or x.q + way(x, "t")
      local p, _, style = len_parts(q, e)
      parts(p, style, S.len, len_x(c), y, h, k == "len" and ink or C.le_quiet, k == "len" and hot)
    elseif k == "info" then
      U.text("=", cx + px(4), y, px(10), h, 11, C.le_title)
      if hot then
        U.box(len_x(c) + S.lw - px(40), y + px(2), px(41), h - px(4), px(3), C.hover, 0.14)
      end
      num(E.get(x, "info") + way(x, "info"), len_x(c) + S.lw, y, h, ink)
    elseif k == "bytes" then
      U.text(text_of(x, "bytes"), cx + px(4), y, w - px(8), h, 11, ink)
    elseif k == "control" then
      w = wide(c)
      local s = E.CONTROL[E.get(x, "num") + way(x, "num")] or ""
      local room = U.width(s, 11) <= w - px(20)
      U.text(s, cx + px(4), y, w - ((hot or room) and px(20) or px(5)), h, 11, ink)
      if hot or room then
        U.icon("updown", cx + w - px(15), y, px(10), h, hot and 1 or 0.45)
      end
    elseif x.k == "prog" then
      local s = "Program " .. E.get(x, "val") + 1
      U.text(
        U.width(s, 11) <= w - px(7) and s or "= " .. E.get(x, "val") + 1,
        cx + px(4),
        y,
        w - px(8),
        h,
        11,
        C.le_quiet
      )
    end
  elseif how == "num" then
    if not k then
      return
    end
    local v = E.get(x, k)
    local d = way(x, k)
    if d ~= 0 then
      local lo, hi = E.limits(O, x, k)
      v = max(lo, min(hi, v + d))
    end
    if hot then
      U.box(cx + px(2), y + px(2), w - px(4), h - px(4), px(3), C.hover, 0.14)
    end
    if k == "num" and (x.k == "note" or x.k == "poly") then
      U.text(E.note_name(v), cx, y, w - px(5), h, 11, ink, "r")
    else
      num(v, cx + w - px(5), y, h, ink)
    end
  elseif how == "status" then
    U.text(NAME[x.k], cx + px(3), y, w - px(3), h, 11, ink)
  elseif how == "glyph" then
    U.icon("le_" .. x.k, cx, y, w, h, ink == C.le_quiet and 0.45 or 0.9)
  elseif how == "mute" then
    local on = is_mute(x)
    if on then
      U.box(cx + px(2), y + px(3), px(13), h - px(6), px(3), C.mute)
      U.text("M", cx + px(2), y, px(13), h, 9, { 20, 20, 20 }, "c")
    elseif hot then
      U.text("M", cx + px(2), y, px(13), h, 9, C.le_quiet, "c")
    end
  elseif how == "name" then
    local s = x.it and E.region_name(x) or x.name
    U.text(
      s ~= "" and s or x.id and (x.area and "Arrangement " or "Marker ") .. x.n or "No name",
      cx + px(5),
      y,
      w - px(8),
      h,
      11,
      s ~= "" and ink or C.le_quiet
    )
  elseif how == "track" then
    local t = r.ValidatePtr2(0, x.track, "MediaTrack*")
    if not t then
      return
    end
    if w > px(60) then
      local _, n = r.GetSetMediaTrackInfo_String(x.track, "P_NAME", "", false)
      U.text(x.tn .. "  " .. n, cx + px(6), y, w - px(8), h, 11, ink)
    else
      num(x.tn, cx + w - px(6), y, h, ink)
    end
  elseif how == "go" then
    if x.midi then
      U.icon("le_go", cx, y, w, h, hot and 1 or 0.45)
    end
  elseif how == "color" then
    local a, b, g = r.ColorFromNative(x.c & 0xFFFFFF)
    if x.area then
      U.box(cx + px(4), y + px(5), px(10), h - px(10), px(2), { a, b, g })
    else
      U.box(cx + px(7), y + px(4), px(4), h - px(8), px(2), { a, b, g })
    end
  elseif how == "bpm" then
    local v = max(E.SLOW, min(E.FAST, x.bpm + way(x, "bpm")))
    local r0 = cx + w - px(4)
    if hot then
      local a = hot == 1 and r0 - 4 * dw - dot - 3 * dw or r0 - 4 * dw
      U.box(
        a - px(1),
        y + px(2),
        (hot == 1 and 3 or 4) * dw + px(2),
        h - px(4),
        px(3),
        C.hover,
        0.14
      )
    end
    num(("%.4f"):format(v), r0, y, h, ink)
  elseif how == "curve" then
    U.icon(x.line and "le_ramp" or "le_step", cx, y, w, h, hot and 1 or x.line and 0.9 or 0.4)
  elseif how == "clock" then
    local d = way(x, "t")
    local p = E.clock(d ~= 0 and E.time(max(0, x.q + d)) or x.t)
    parts(p, "clock", S.clock, clock_x(c), y, h, ink)
  elseif how == "type" then
    U.text(x.key and "Key" or "Time", cx + px(5), y, w - px(6), h, 11, ink)
  elseif how == "value" then
    if hot and not x.key then
      U.box(cx + px(3), y + px(2), wide(c) - px(24), h - px(4), px(3), C.hover, 0.10)
    end
    if x.key then
      U.text(E.KEYS[E.key()], cx + px(8), y, w - px(28), h, 11, ink)
    else
      local n = max(1, x.n + way(x, "value"))
      num(n, cx + px(8) + max(2, #tostring(n)) * dw, y, h, ink)
      U.text("/" .. x.d, cx + px(10) + max(2, #tostring(n)) * dw, y, px(34), h, 11, ink)
    end
    U.icon("updown", cx + wide(c) - px(17), y, px(10), h, 0.6)
  end
end
local grip
local function list(y, h)
  local w, rh, k = U.w - px(BAR), px(ROW), kind()
  shown = max(1, h // rh)
  local n = #rows
  local a = U.hit("list", 0, y, w, h)
  if M.wheel ~= 0 and U.inside(0, y, U.w, h) then
    pos[k] = limit((pos[k] or 0) - 3 * (M.wheel > 0 and 1 or -1) * max(1, abs(M.wheel) // 120))
    M.wheel = 0
  end
  pos[k] = limit(pos[k] or 0)
  local p = pos[k]
  local over = (a.over or a.press) and (M.y - y) // rh + 1 + p or 0
  local mc
  for _, c in ipairs(cols) do
    if M.x >= c.x and M.x < c.x + c.w then
      mc = c
    end
  end
  if a.press or a.right then
    if U.edit then
      U.finish(true)
    end
    if over > #rows then
      over = 0
    end
    if a.press then
      if rows[over] then
        press(rows[over], over, mc, a, M.x)
      end
    elseif rows[over] then
      if not is_sel(rows[over]) then
        choose({ [rows[over]] = true })
        to_lead(over)
        anchor = over
      end
      U.keep = true
      U.menu(edit_menu())
    end
  elseif a.held and a.moved and D then
    drag(a.dy)
  end
  if a.release then
    if D and D.n ~= 0 then
      drop()
    else
      D = nil
      if a.click then
        release(rows[over], mc, M.x, M.y)
      end
    end
  end
  -- what was just done may have changed the list
  p, n = pos[kind()] or 0, #rows
  in_drag = {}
  if D then
    for _, x in ipairs(D.rows) do
      in_drag[x] = true
    end
  end
  U.clip(0, y, w, h)
  for i = 0, h // rh do
    local ry, x = y + i * rh, rows[p + i + 1]
    local sel = x and is_sel(x)
    U.rect(
      0,
      ry,
      U.w,
      min(rh, y + h - ry),
      sel and C.le_pick or (p + i) % 2 == 0 and C.row_a or C.row_b
    )
    if x then
      local ink = x.k and (not E.heard(O, x.t) or x.f & 2 == 2) and C.le_quiet
        or not x.k and is_mute(x) and C.le_quiet
        or C.le_value
      if sel and ink == C.le_quiet then
        ink = C.b_path
      end
      for _, c in ipairs(cols) do
        local hot = D
            and x == D.row
            and (c.key == D.key or D.key == "info" and c.key == "len")
            and D.part
          or not D and not U.edit and over == p + i + 1 and mc == c and a.over and meaning(x, c) and part_of(
            x,
            c,
            M.x
          )
          or nil
        cell(x, c, ry, rh, ink, hot)
      end
    end
  end
  if line and line >= p and line <= p + shown then
    U.rect(0, max(y, y + (line - p) * rh - 1), U.w, max(1, px(1)), { 255, 255, 255 })
  end
  U.clip()
  if n == 0 then
    local t = k == "events"
        and (#O.rows > 0 and "All events of this region are filtered out." or "No events in this region. + creates one at the playhead.")
      or k == "regions" and (only and "No regions on the selected tracks." or "No regions in this project.")
      or "No markers. + creates one at the playhead."
    for i, l in ipairs(U.wrap(t, 11, U.w - px(40), 4)) do
      U.text(l, px(20), y + px(14) + (i - 1) * px(16), U.w - px(40), px(16), 11, C.b_hint, "c")
    end
  end
  if n > shown then
    local bx, bw = U.w - px(BAR), px(BAR)
    local bh = max(px(24), floor(h * shown / n))
    local room, span = h - bh, n - shown
    local b = U.hit("bar", bx, y, bw, h)
    local function where()
      return y + floor(room * pos[k] / span + 0.5)
    end
    if b.press then
      if M.y < where() or M.y >= where() + bh then
        pos[k] = limit(floor((M.y - y - bh / 2) / max(1, room) * span + 0.5))
        U.dirty = true
      end
      grip = pos[k]
    elseif b.held and grip then
      pos[k] = limit(floor(grip + b.dy / max(1, room) * span + 0.5))
      if pos[k] ~= p then
        U.dirty = true
      end
    end
    local tw = px(5)
    U.box(
      bx + (bw - tw) // 2,
      where() + px(1),
      tw,
      bh - px(2),
      px(2.5),
      b.held and C.b_path or b.over and C.b_mark or C.b_thumb
    )
  end
end
local function foot()
  local h = px(DARK and 33 or 27)
  local y = U.h - h
  U.rect(0, y, U.w, h, C.b_foot)
  U.rect(0, y, U.w, 1, C.b_line)
  local n, sel = #rows, 0
  if kind() == "regions" and not only then
    sel = r.CountSelectedMediaItems(0)
  else
    for _, x in ipairs(rows) do
      if is_sel(x) then
        sel = sel + 1
      end
    end
  end
  local word = ({ regions = "Region", marker = "Marker" })[kind()] or "Event"
  local s = (sel > 1 and sel .. " of " or "") .. n .. " " .. word .. (n == 1 and "" or "s")
  local w = U.text(s, px(8), y + 1, U.w - px(16), h - 1, 11, C.b_path, "r")
  if kind() == "events" and item_ok(open.it) then
    local t = E.region_name({ it = open.it, tk = open.tk })
    U.text(t ~= "" and t or "No name", px(8), y + 1, U.w - px(28) - w, h - 1, 11, C.b_path)
  end
  return h
end
local function draw()
  -- a click anywhere in the panel leaves it the keyboard: after a filter button, Ctrl+A and Delete
  -- are for the list, never for the regions
  if M.pressed then
    U.keep = true
  end
  gfx.setcursor(0)
  -- the field must not go on in a line of another list
  if
    T
    and not T.gone
    and U.edit
    and (
      T.kind ~= kind()
      or T.project ~= r.EnumProjects(-1)
      or T.guid and not (O and O.guid == T.guid)
    )
  then
    T.gone = true
    U.say(E.GONE, true)
  end
  if D and (D.page ~= kind() or D.project ~= r.EnumProjects(-1) or not M.held) then
    cancel()
  end
  -- Undo while the mouse is down
  if D and D.o and not E.alive(D.o) then
    cancel(E.GONE)
  end
  if not seen then
    load()
  end
  local low = U.h < px(330)
  local y = tabs(0)
  y = menus(y)
  if page == "event" and bands and not low then
    y = filters(y)
  elseif kind() == "events" then
    y = filtered(y)
  end
  y = makers(y)
  if not seen then
    load()
  end
  local fh = px(DARK and 33 or 27)
  if U.h < px(230) then
    fh = 0
  end
  U.note_hit(U.h - fh)
  cols = columns(U.w - px(BAR))
  y = head(y)
  local h = U.h - fh - y
  if h > 0 then
    list(y, h)
  end
  if fh > 0 then
    foot()
  end
  U.note_draw()
  if not seen then
    U.dirty = true
  end
end

-- what goes on elsewhere
-- --------------------------------------------------------------------------------------------------------------------
local function where_line() -- how many lines stand before the playhead
  local at = playhead()
  local k = "at"
  if kind() == "events" then
    if not O then
      return
    end
    at = E.playhead(O, at)
    if not at then
      return
    end
    k = "t"
    at = at + 0.01
  elseif page == "tempo" or page == "signature" then
    k = "t"
    at = at + 1e-6
  else
    at = at + 1e-6
  end
  local a, b = 0, #rows
  while a < b do
    local m = (a + b + 1) // 2
    if (rows[m][k] or 0) <= at then
      a = m
    else
      b = m - 1
    end
  end
  return a
end
local was_line, rest = nil, 0
local function signature()
  local now = r.time_precise()
  if D and D.project ~= r.EnumProjects(-1) then
    cancel()
  end
  -- a long list is not read again and again while faders move
  if not D then
    look_around()
    hand_over()
    if (not seen or now >= rest) and seen ~= watch() then
      load()
      rest = r.time_precise()
      rest = rest + 6 * (rest - now)
    end
  end
  line = where_line()
  local play = r.GetPlayState() & 1
  if line ~= was_line then
    if follow and play == 1 and line and line > 0 and not D and not U.edit and line ~= was_line then
      reveal(line, line > (pos[kind()] or 0) + shown or line <= (pos[kind()] or 0))
    end
    was_line = line
  end
  return (seen or "") .. " " .. tostring(line)
end
local function step()
  local p = r.GetExtState("ReaPertinoLive", "ListsPage")
  if p == "" then
    return
  end
  r.DeleteExtState("ReaPertinoLive", "ListsPage", false)
  show(p)
  U.focus()
  U.keep = true
  U.dirty = true
end
load()
U.run({
  name = "lists",
  title = "List Editors",
  command = "LISTS",
  w = 300,
  h = 900,
  dock = 2,
  draw = draw,
  signature = signature,
  key = key,
  step = step,
})
