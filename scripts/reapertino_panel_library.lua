-- The library: choose a sound and the selected track plays it, as in Logic. In dark13 it looks like
-- the browser of Logic 13: search, views, columns with the kinds
-- and their sounds or one list with filters. In classic like the library of Logic 11 and 12. The
-- view "Loops" is the loop browser: it plays loops in the tempo of the
-- project and puts them there with a double click or by dragging. Drawn with reapertino_ui.lua.
--
-- Which sounds there are, how they are sorted and how they get into their plug-in:
-- reapertino_sounds.lua; the same for loops: reapertino_loop_browser.lua. This file is only the
-- window.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local S = dofile(HERE .. "reapertino_sounds.lua")
local I = dofile(HERE .. "reapertino_track_icons.lua")
local B = loadfile(HERE .. "reapertino_loop_browser.lua")(S)
local P = S.plugins
local C, M, px = U.c, U.mouse, U.px
local floor, max, min = math.floor, math.max, math.min
local EXT = "ReaPertino"
local function setting(name, v)
  if v ~= nil then
    r.SetExtState(EXT, "library_" .. name, tostring(v), true)
  end
  return r.GetExtState(EXT, "library_" .. name)
end
local function alive(t)
  return t and r.ValidatePtr2(0, t, "MediaTrack*")
end
local function track_name(t)
  if t == r.GetMasterTrack(0) then
    return "Stereo Out"
  end
  local _, n = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  return n ~= "" and n or "Track " .. floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER"))
end

U.em = true -- letters as large as in the inspector and the mixer
-- the browser of Logic 13; else the library of Logic 11 and 12
local DARK = U.look.variant == "dark13"
local function flag(name, default)
  local v = setting(name)
  if v == "" then
    return default
  end
  return v == "1"
end
-- "loc": one folder of the user
local page = setting("page")
if page ~= "fx" and page ~= "all" then
  page = "sounds"
end
local place_dir -- that folder
-- follow the selected track; a click loads; columns or one list
local link, replace, columns = flag("link", true), flag("replace", true), flag("columns", true)
local compact, attributes = flag("compact", true), flag("attributes", false)
local sort, down = setting("sort"), flag("down", false)
if sort ~= "name" and sort ~= "type" and sort ~= "fav" then
  sort = "relevance"
end
-- how much of the width the first of two columns takes
local share = min(0.7, max(0.3, tonumber(setting("split")) or 0.47))
-- the text searched for; filters: cat (kind), plug (plug-in), fav, mine; for loops: kind, type,
-- key, near (related keys too), tempo
local query, F = "", {}
-- the loops: only loops or one-shots (or both), their own order, a click plays, the table with key, bars and tempo
local what, loop_sort, loop_down =
  setting("loops_what"), setting("loops_sort"), flag("loops_down", false)
if not ({ name = 1, type = 1, fav = 1, tempo = 1, bars = 1, key = 1 })[loop_sort] then
  loop_sort = "relevance"
end
local listen, tabled, loudness =
  flag("loops_listen", true),
  flag("loops_attributes", not DARK),
  min(1, max(0, tonumber(setting("loops_volume")) or 0.8))
B.opt.tempo, B.opt.key, B.opt.volume =
  flag("loops_tempo", true), flag("loops_key", false), loudness * loudness
-- what is chosen in each view: path = folders from the first column on, key = the sound, pos =
-- first row that is shown in each column, first = columns that are
-- scrolled away at the left, col = column with the arrow keys
local V = {
  sounds = { path = { "piano" }, pos = {}, first = 0, col = 1 },
  fx = { path = { P.CATEGORIES[2] }, pos = {}, first = 0, col = 1 },
  all = { path = {}, pos = {}, first = 0, col = 1 },
  loc = { path = {}, pos = {}, first = 0, col = 1 },
  loops = { path = {}, pos = {}, first = 0, col = 1 },
}
local flat_pos = 0
-- the track that is shown; its sound: {id, name, setting}
local track, cur = nil, {}

-- messages
-- ------------------------------------------------------------------------------------------------------------------
local say = U.say

-- what the lists hold
-- ---------------------------------------------------------------------------------------------------------
-- An entry: a sound of reapertino_sounds.lua, {file = ...} for a channel strip setting, {fx = ...}
-- for an effect; each with id, name, right (the small text).
-- A row of a column: {key, title, e (nil: a folder)}
local settings, effects = {}, {}
local function read_settings()
  settings = {}
  local function add(l, folder)
    for _, e in ipairs(l) do
      if e.sub then
        settings[#settings + 1] =
          { folder = folder .. "/" .. e.name, title = e.name, above = folder }
        add(e.sub, folder .. "/" .. e.name)
      else
        settings[#settings + 1] = {
          id = "setting|" .. e.file,
          name = e.name,
          file = e.file,
          folder = folder,
          right = folder:match("[^/]+$") or "",
          low = S.fold(e.file .. " channel strip setting"),
        }
      end
    end
  end
  add(P.settings(), "")
end
local function read_effects()
  effects = {}
  for _, e in ipairs(P.all()) do
    if not e.instrument then
      local v = e.kind == "JS" and "JSFX" or e.vendor
      effects[#effects + 1] = {
        id = "fx|" .. e.name .. "|" .. (e.ident or ""),
        name = e.short:gsub("^.*/", ""),
        fx = e,
        right = v,
        cat = e.category,
        low = S.fold(e.short .. " " .. v .. " " .. e.category),
        js = e.kind == "JS",
      }
    end
  end
  table.sort(effects, function(a, b)
    if a.js ~= b.js then
      return b.js
    end
    local x, y = a.name:lower(), b.name:lower()
    if x ~= y then
      return x < y
    end
    return a.id < b.id
  end)
end
-- as they are shown, made again when their key changes. cols: rows of each column; items: the one
-- list; at: id -> place in it; apart: id -> what tells it from others of its name; found: the kinds
-- and plug-ins that the filters leave
local made, cols, items, at, apart, found = nil, {}, {}, {}, {}, {}
local changes = 0 -- counts what is not in the key
local function filtered()
  return F.cat or F.plug or F.fav or F.mine or F.kind or F.type or F.key or F.tempo
end
local function searching()
  return query:find("%S") ~= nil
end
local function flat()
  return not columns
    or page == "all"
    or page == "loc"
    or page == "loops"
    or searching()
    or filtered() ~= nil and filtered() ~= false
end
local function own(e) -- the user's: a setting, or in one of his folders
  if e.file then
    return true
  end
  if not e.path then
    return false
  end
  for _, d in ipairs(S.folders()) do
    if e.path:sub(1, #d + 1) == d .. "/" then
      return true
    end
  end
  return false
end
local function type_of(e)
  return e.au and B.type_of(e)
    or e.fx and e.right
    or e.file and "Channel Strip Setting"
    or S.plug_name(e)
end
local function in_kind(k, e)
  if e.fx then
    return e.cat == k:match("^fx:(.*)")
  end
  return not e.file and S.inside(k, e)
end
local function pool() -- everything in this view
  local o = {}
  local function files()
    for _, e in ipairs(settings) do
      if e.file then
        o[#o + 1] = e
      end
    end
  end
  if page == "fx" then
    return effects
  end
  if page == "loc" then
    local d = (place_dir or "") .. "/"
    for _, e in ipairs(S.list) do
      if e.path and e.path:sub(1, #d) == d then
        o[#o + 1] = e
      end
    end
    table.move(B.select("", { dir = place_dir }), 1, #B.list, #o + 1, o)
    return o
  end
  files()
  table.move(S.list, 1, #S.list, #o + 1, o)
  if page == "all" then
    table.move(effects, 1, #effects, #o + 1, o)
    local l = B.select("", {})
    table.move(l, 1, #l, #o + 1, o)
  end
  return o
end
-- tempos to choose from; near: what still sounds good in the tempo of the project
local TEMPOS = {
  { "near", "Near the Project Tempo" },
  { "slow", "Below 90 bpm", 30, 89 },
  { "mid", "90 to 109 bpm", 90, 109 },
  { "fast", "110 to 129 bpm", 110, 129 },
  { "very", "130 bpm and More", 130, 400 },
}
local function project_tempo()
  return floor(B.project_tempo(B.playhead()) * 10 + 0.5) / 10
end
local function loop_list()
  local lo, hi
  for _, q in ipairs(TEMPOS) do
    if q[1] == F.tempo then
      lo, hi = q[3], q[4]
    end
  end
  if F.tempo == "near" then
    local v = project_tempo()
    lo, hi = v * 0.88, v * 1.12
  end
  local l
  l, found = B.select(
    query,
    {
      what = what ~= "" and what or nil,
      type = F.type,
      kind = F.kind,
      key = F.key,
      near = F.near,
      low = lo,
      high = hi,
      fav = F.fav,
    },
    loop_sort,
    loop_down
  )
  if F.mine then
    local o = {}
    for _, e in ipairs(l) do
      if own(e) then
        o[#o + 1] = e
      end
    end
    l = o
  end
  return l
end
local function one_list()
  if page == "loops" then
    return loop_list()
  end
  local fav = S.favorites()
  local l = pool()
  if F.fav or F.mine then
    local o = {}
    for _, e in ipairs(l) do
      if (not F.fav or fav[e.id]) and (not F.mine or own(e)) then
        o[#o + 1] = e
      end
    end
    l = o
  end
  l = S.search(l, query)
  found = {}
  if page ~= "sounds" then
    local o = F.type and {} or l
    for _, e in ipairs(l) do
      if e.au then
        local k = B.type_of(e)
        found[k] = true
        if k == F.type then
          o[#o + 1] = e
        end
      end
    end
    l = o
  end
  local o = F.plug and {} or l
  for _, e in ipairs(l) do
    if not e.fx and not e.file and not e.au then
      local k = S.plug_name(e)
      if e.kind ~= "plugin" then
        found["plug:" .. k] = true
      end
      if k == F.plug then
        o[#o + 1] = e
      end
    end
  end
  l = o
  for _, e in ipairs(l) do
    if e.cat then
      local k = e.fx and "fx:" .. e.cat or e.cat
      found[k] = true
      local up = not e.fx and S.category[k].parent
      if up then
        found[up] = true
      end
    end
  end
  if F.cat then
    local o = {}
    for _, e in ipairs(l) do
      if e.cat and in_kind(F.cat, e) then
        o[#o + 1] = e
      end
    end
    l = o
  end
  if sort ~= "relevance" then
    local o, k, loops = {}, {}, {}
    for _, e in ipairs(l) do
      if e.au then
        loops[#loops + 1] = e
        loops[e] = true
      else
        o[#o + 1] = e
      end
    end
    l, o = o, {}
    for i, e in ipairs(l) do
      local n = e.name:lower()
      o[i] = e
      k[e] = {
        sort == "type" and type_of(e):lower() or sort == "fav" and (fav[e.id] and "0" or "1") or n,
        n,
        i,
      }
    end
    table.sort(o, function(a, b)
      local x, y = k[a], k[b]
      if x[1] ~= y[1] then
        if down then
          return x[1] > y[1]
        end
        return x[1] < y[1]
      end
      if x[2] ~= y[2] then
        if down and sort == "name" then
          return x[2] > y[2]
        end
        return x[2] < y[2]
      end
      return x[3] < y[3]
    end)
    l = o
    -- there may be 50,000 of them: they are in order already and only go in between
    if #loops > 0 then
      local a, m, j = {}, {}, 1
      for _, e in ipairs(B.order(sort == "type" and "type" or "name", down and sort ~= "fav")) do
        if loops[e] then
          a[#a + 1] = e
        end
      end
      if sort == "fav" then
        local x, y = {}, {}
        for _, e in ipairs(a) do
          local q = fav[e.id] and x or y
          q[#q + 1] = e
        end
        if down then
          x, y = y, x
        end
        table.move(y, 1, #y, #x + 1, x)
        a = x
      end
      local function key(e)
        local n = e.name:lower()
        return sort == "type" and type_of(e):lower()
          or sort == "fav" and (fav[e.id] and "0" or "1")
          or n,
          n
      end
      for _, e in ipairs(a) do
        local x1, x2 = key(e)
        while l[j] do
          local y = k[l[j]]
          local first = y[1] == x1 and (y[2] == x2 or (y[2] < x2) ~= (down and sort == "name"))
            or y[1] ~= x1 and (y[1] < x1) ~= down
          if not first then
            break
          end
          m[#m + 1] = l[j]
          j = j + 1
        end
        m[#m + 1] = e
      end
      table.move(l, j, #l, #m + 1, m)
      l = m
    end
  end
  return l
end
local function content(k) -- rows of one folder; nil: the first column
  local o = {}
  local function folder(key, title)
    o[#o + 1] = { key = key, title = title }
  end
  local function sound(e)
    o[#o + 1] = { key = e.id, title = e.name, e = e }
  end
  if page == "fx" then
    if not k then
      local n = {}
      for _, e in ipairs(effects) do
        n[e.cat] = true
      end
      for _, c in ipairs(P.CATEGORIES) do
        if n[c] then
          folder(c, c)
        end
      end
    else
      for _, e in ipairs(effects) do
        if e.cat == k then
          sound(e)
        end
      end
    end
  elseif not k then
    local n = {}
    for _, e in ipairs(S.list) do
      n[e.cat] = true
      local up = S.category[e.cat].parent
      if up then
        n[up] = true
      end
    end
    folder("set", "My Settings")
    if next(S.favorites()) then
      folder("fav", "Favorites")
    end
    for _, c in ipairs(S.CATEGORIES) do
      if n[c[1]] and not c[4] then
        folder(c[1], c[2])
      end
    end
  elseif k:sub(1, 3) == "set" then
    local f = k:sub(4)
    for _, e in ipairs(settings) do
      if e.title and e.above == f then
        folder("set" .. e.folder, e.title)
      end
    end
    for _, e in ipairs(settings) do
      if e.file and e.folder == f then
        sound(e)
      end
    end
  elseif k == "fav" then
    local fav = S.favorites()
    for _, e in ipairs(S.list) do
      if fav[e.id] then
        sound(e)
      end
    end
  else
    local n = {}
    for _, e in ipairs(S.list) do
      n[e.cat] = true
    end
    for _, c in ipairs(S.CATEGORIES) do
      if c[4] == k and n[c[1]] then
        folder(c[1], c[2])
      end
    end
    for _, e in ipairs(S.list) do
      if e.cat == k then
        sound(e)
      end
    end
  end
  return o
end
local function has(l, key)
  for i, q in ipairs(l) do
    if q.key == key then
      return i, q
    end
  end
end
local function lists()
  local v = V[page]
  local function sign()
    return table.concat(
      {
        page,
        place_dir or "",
        query,
        tostring(F.cat),
        tostring(F.plug),
        tostring(F.fav),
        tostring(F.mine),
        what,
        tostring(F.kind),
        tostring(F.type),
        tostring(F.key),
        tostring(F.near),
        tostring(F.tempo),
        F.tempo == "near" and project_tempo() or 0,
        loop_sort,
        tostring(loop_down),
        B.version,
        S.version,
        changes,
        sort,
        tostring(down),
        tostring(columns),
        table.concat(v.path, "\1"),
      },
      "\n"
    )
  end
  if sign() == made then
    return
  end
  if flat() then
    items, cols = one_list(), {}
  else
    items, cols, found = {}, { content() }, {}
    if S.version > 0 or page == "fx" then
      -- the folder may be gone: then the first one that has something
      if not has(cols[1], v.path[1]) then
        v.path = {}
        for _, q in ipairs(cols[1]) do
          if q.key ~= "set" or #settings > 0 then
            v.path = { q.key }
            break
          end
        end
      end
    end
    for i, k in ipairs(v.path) do
      local _, q = has(cols[i], k)
      if not q or q.e then
        for j = #v.path, i, -1 do
          v.path[j] = nil
        end
        break
      end
      cols[i + 1] = content(k)
    end
    for _, q in ipairs(cols[#cols]) do
      if q.e then
        items[#items + 1] = q.e
      end
    end
    v.col = max(1, min(#cols, v.col))
  end
  at = {}
  local l = {}
  for i, e in ipairs(items) do
    at[e.id] = i
    if not e.au then
      l[#l + 1] = e
    end
  end
  apart = S.tell_apart(l)
  if #l < #items then
    for id, t in pairs(B.tell_apart(items)) do
      apart[id] = t
    end
  end
  made = sign()
end
local function title_of(k)
  return k == "set" and "My Settings"
    or k == "fav" and "Favorites"
    or k:sub(1, 4) == "set/" and k:match("[^/]+$")
    or S.category[k] and S.category[k].title
    or k:gsub("^fx:", "")
end
local function count_text(n)
  return n >= 1000 and ("%d,%03d"):format(n // 1000, n % 1000) or tostring(n)
end

-- lists: whole rows, wheel, bar at the right, arrow keys
-- -------------------------------------------------------------------------
-- height of a row, width of the bar beside a column
local ROW, BAR = DARK and 19 or 20, DARK and 10 or 13
local SIZE = DARK and 11 or 12
local shown = 1 -- how many rows fit
local function limit(n, pos)
  return max(0, min(n - shown, pos))
end
local function reveal(i, n, pos, middle)
  if i <= pos then
    pos = i - 1 - (middle and shown // 2 or 0)
  elseif i > pos + shown then
    pos = i - shown + (middle and shown // 2 or 0)
  end
  return limit(n, pos)
end
-- the bar that is pulled: {id, first row at the start}
local grip
-- list: anything with #; draws the rows from pos on, the last one may be cut off by what is drawn
-- below it. bar: "track" beside a column, "over" at the right edge of the one list
local function draw_rows(id, x, y, w, h, n, pos, bar, draw)
  shown = max(1, h // px(ROW))
  if M.wheel ~= 0 and U.inside(x, y, w, h) then
    pos = pos - 3 * (M.wheel > 0 and 1 or -1) * max(1, math.abs(M.wheel) // 120)
    M.wheel = 0
    U.dirty = true
  end
  pos = limit(n, pos)
  local bw = px(BAR)
  local more = n > shown
  local bx, top, th = x + w - bw, y, h
  if bar == "track" then
    if DARK then
      top, th = y + px(3), h - px(6)
      U.box(bx, top, bw - 1, th, bw // 2, C.b_track)
      th = th - px(12)
      local gx = bx + (bw - 1) // 2 - px(1.5)
      for i = 0, 1 do
        U.rect(gx + i * px(2), top + th + px(3), max(1, px(1)), px(4), C.b_thumb, 0.8)
      end
    else
      U.rect(bx, y, bw, h, C.b_track)
      U.rect(bx, y, 1, h, C.b_line)
      U.rect(bx + bw - 1, y, 1, h, C.b_line)
    end
  end
  if more then
    local bh = max(px(24), floor(th * shown / n))
    local room = th - bh
    local span = n - shown
    local function where()
      return top + floor(room * pos / span + 0.5)
    end
    local a = U.hit("bar_" .. id, bx, y, bw, bar == "track" and th or h)
    local by = where()
    if a.press then
      if M.y < by or M.y >= by + bh then
        pos = limit(n, floor((M.y - top - bh / 2) / max(1, room) * span + 0.5))
      end
      grip = { id = id, pos = pos }
      U.dirty = true
    elseif a.held and grip and grip.id == id then
      pos = limit(n, floor(grip.pos + a.dy / max(1, room) * span + 0.5))
    end
    local tw = px(5)
    draw(pos, bar == "over" and w or w - bw)
    U.box(
      bx + (bw - (DARK and bar == "track" and 1 or 0) - tw) // 2,
      where(),
      tw,
      bh,
      px(2.5),
      a.held and C.b_path or a.over and C.b_mark or C.b_thumb
    )
  else
    draw(pos, bar == "over" and w or w - bw)
  end
  return pos
end

-- the track
-- ---------------------------------------------------------------------------------------------------------------------
local function find_track()
  local t = r.GetLastTouchedTrack()
  if not (alive(t) and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack2(0, 0, true)
  end
  return t
end
-- as in the track list
local function symbol(t)
  local k = I.hand(t)
  if k == "" then
    k = I.on() and I.by_name(t) or nil
  end
  return k and k ~= "none" and k or "wave"
end
local function read_sound() -- what the track plays now
  cur = {}
  if not alive(track) or track == r.GetMasterTrack(0) then
    return
  end
  local _, s = r.GetSetMediaTrackInfo_String(track, "P_EXT:reapertino_setting", "", false)
  cur.setting = s ~= "" and s or nil
  cur.id, cur.name = S.current(track)
end
local function go(path, col) -- opens these folders in the columns
  local v = V[page]
  local same = #path == #v.path
  for i, k in ipairs(path) do
    if v.path[i] ~= k then
      same = false
      v.pos[i + 1] = 0
    end
  end
  v.path, v.col = path, col or #path
  if not same then
    v.key = nil
    for i = #path + 2, #v.pos do
      v.pos[i] = 0
    end
  end
  U.dirty = true
end
local function choose_kind(k)
  local c = S.category[k]
  go(c and c.parent and { c.parent, k } or { k })
end
-- marks the sound of the track; jump: goes to its kind, or to one that fits the name of the track
local function show_current(jump)
  if page ~= "sounds" then
    return
  end
  local v = V.sounds
  local e = cur.id and S.find(cur.id)
  if jump and not flat() then
    local last = v.path[#v.path]
    if e then
      if not (last == e.cat or last == "fav" and S.favorites()[e.id]) then
        choose_kind(e.cat)
      end
    elseif alive(track) and track ~= r.GetMasterTrack(0) then
      local have = {}
      for _, q in ipairs(S.list) do
        have[q.cat] = true
        local up = S.category[q.cat].parent
        if up then
          have[up] = true
        end
      end
      local s = I.hand(track)
      if s == "" then
        s = I.by_name(track)
      end
      local fits = S.for_symbol(s)
      -- "Lead Synth": leads
      if fits[1] == "syn" then
        local k = S.sort_in(track_name(track), true)
        if k ~= "syn_other" then
          table.insert(fits, 1, k)
        end
      end
      for _, k in ipairs(fits) do
        if have[k] then
          if v.path[1] ~= k and last ~= k then
            choose_kind(k)
          end
          break
        end
      end
    end
  end
  lists()
  v.key = cur.id
  if flat() then
    local i = cur.id and at[cur.id]
    if i then
      flat_pos = reveal(i, #items, flat_pos, true)
    elseif jump then
      flat_pos = 0
    end
    return
  end
  local n = #cols
  local i = cur.id and has(cols[n], cur.id)
  if i then
    v.pos[n] = reveal(i, #cols[n], v.pos[n] or 0, true)
  elseif jump then
    v.pos[n] = 0
  end
  if jump then
    for c, k in ipairs(v.path) do
      local q = has(cols[c], k)
      if q then
        v.pos[c] = reveal(q, #cols[c], v.pos[c] or 0, true)
      end
    end
    if i then
      v.col = n
    end
  end
end
-- the search of the loops, while a new track shows the instruments: {text, filters, first row}
local kept
-- another view: "all", "sounds", "fx", "loc" with its folder
local function show_view(p, dir)
  if p == page and dir == place_dir then
    return
  end
  if p == "loops" or page == "loops" then
    F = { fav = F.fav, mine = F.mine }
  elseif p == "sounds" or p == "fx" then
    F.type = nil
  end
  -- the key of the library opens the library, that of the loops the loops
  page, place_dir = p, dir
  if p ~= "loc" and p ~= "loops" then
    setting("page", p)
  end
  if F.cat and (F.cat:sub(1, 3) == "fx:") ~= (p == "fx") and p ~= "all" or p == "loc" then
    F.cat = nil
  end
  if p == "fx" then
    F.plug, F.mine, F.fav = nil, nil, nil
  end
  flat_pos = 0
  if p == "loops" and kept then
    if query == "" then
      query, F, flat_pos = kept[1], kept[2], kept[3]
    end
    kept = nil
  end
  U.dirty = true
  say()
  if p == "sounds" then
    show_current(true)
  end
end
-- for a new track: L.open_library. A search in another view would hide the instruments
local function show_sounds(p)
  if U.edit then
    U.finish(true)
  end
  U.pop = nil
  if page ~= p then
    local k = page == "loops" and { query, F, flat_pos }
    query = ""
    show_view(p)
    kept = k or kept
  end
  U.show()
  U.dirty = true
end
-- Link to Selection: the view for this kind of track
local function follow()
  if not link or page ~= "sounds" and page ~= "fx" or not alive(track) or flat() and columns then
    return
  end
  if track == r.GetMasterTrack(0) then
    show_view("fx")
    return
  end
  if S.place(track) >= 0 then
    show_view("sounds")
    return
  end
  local m = r.GetTrackMediaItem(track, 0)
  local k = m and r.GetActiveTake(m)
  if k then
    show_view(r.TakeIsMIDI(k) and "sounds" or "fx")
  end
end

-- loading
-- -------------------------------------------------------------------------------------------------------------------------
-- A click or an arrow key only says what is wanted; it is loaded a moment later, so a quick run
-- through the list loads the last one only and leaves one undo step
local wanted -- {e, t, at, ready}
-- {id, till}: the second click of a double click may come when the first has done its work
local again
local function want(e, wait)
  if track == r.GetMasterTrack(0) or not alive(track) then
    say(
      alive(track) and "The stereo output cannot play an instrument. Select a track."
        or "Select a track first, or right-click the sound: New Track with Patch.",
      true
    )
    return
  end
  local no = S.why_not(track, e.file)
  if no then
    say(no, true)
    return
  end
  wanted = { e = e, t = track, at = r.time_precise() + (wait or 0.12) }
  V[page].key = e.id
  say()
end
local function put(t, e, keep) -- one undo step; true, or false and why
  local ok, why = false, S.why_not(t, e.file)
  if why then
    return ok, why
  end
  U.change((e.file and "Channel strip setting " or "Sound ") .. e.name, function()
    if e.file then
      ok = P.load(t, e.file, keep)
      why = not ok and "REAPER cannot read this setting: " .. e.file or nil
      if ok then
        S.mark(t, nil)
        if t ~= r.GetMasterTrack(0) then
          S.listen(t)
        end
      end
    else
      ok, why = S.load(t, e)
    end
    return ok
  end)
  return ok, why
end
local function new_track(e)
  local ok, why, t
  U.change("New track with " .. e.name, function()
    local n = alive(track)
        and track ~= r.GetMasterTrack(0)
        and floor(r.GetMediaTrackInfo_Value(track, "IP_TRACKNUMBER"))
      or r.CountTracks(0)
    r.InsertTrackAtIndex(n, true)
    t = r.GetTrack(0, n)
    r.GetSetMediaTrackInfo_String(t, "P_NAME", e.name, true)
    if e.file then
      ok = P.load(t, e.file)
      why = "REAPER cannot read this setting: " .. e.file
      S.listen(t)
    else
      ok, why = S.load(t, e)
    end
    if not ok then
      r.DeleteTrack(t)
      return false
    end
    r.SetOnlyTrackSelected(t)
  end)
  if ok then
    r.TrackList_AdjustWindows(false)
  else
    say(why, true)
  end
end
local function insert_effect(e)
  if not alive(track) then
    say("Select a track first.", true)
    return
  end
  local no = P.frozen(track)
  if no then
    say(no, true)
    return
  end
  local t, ok = track, false
  U.change("Insert " .. e.name, function()
    local n = r.TrackFX_AddByName(t, e.fx.name, false, -1)
    if n < 0 then
      return false
    end
    local inst = S.place(t)
    -- plays into the instrument
    if e.cat == "MIDI" and inst >= 0 and inst < n then
      r.TrackFX_CopyToTrack(t, n, t, inst, true)
      n = inst
    end
    r.TrackFX_Show(t, n, 3)
    ok = true
  end)
  again = { id = e.id, till = r.time_precise() + 0.5 }
  if ok then
    say(e.name .. " inserted on " .. track_name(t) .. ".", false, 4)
  else
    say("REAPER cannot start " .. e.name .. ".", true)
  end
end
local function save_setting()
  local t = track
  local _, old = r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_setting", "", false)
  if old == "" then
    old = cur.name or track_name(t)
  end
  while true do
    local ok, name =
      r.GetUserInputs("Save Channel Strip Setting", 1, "Name:,extrawidth=160", (old:gsub(",", " ")))
    if not ok then
      return
    end
    local file = P.valid(name)
    if
      not file
      or not P.exists(file)
      or r.MB('"' .. file .. '" exists already. Replace it?', "Save Channel Strip Setting", 4)
        == 6
    then
      local done, why = P.save(t, name)
      if not done then
        say(why, true)
        return
      end
      r.Undo_OnStateChangeEx2(0, "ReaPertino: Save channel strip setting", 1, -1)
      read_settings()
      changes = changes + 1
      say('Saved in My Settings: "' .. file .. '"', false, 5)
      return
    end
    old = file
  end
end
local function add_folder()
  local dir
  if r.JS_Dialog_BrowseForFolder then
    local ok, d = r.JS_Dialog_BrowseForFolder("Folder with sounds", "")
    dir = ok == 1 and S.slash(d) or nil
  else
    local ok, f = r.GetUserFileNameForRead("", "Choose any file in the folder with sounds", "")
    dir = ok and f:match("^(.*)[/\\]") or nil
  end
  if not dir or dir == "" then
    return
  end
  local l = S.folders()
  for _, q in ipairs(l) do
    if q == dir then
      say("This folder is in the list already.", false, 5)
      return
    end
  end
  l[#l + 1] = dir
  U.dirty = true
  if S.set_folders(l) then
    S.scan()
    if B.version > 0 or B.scanning() then
      look_for_loops()
    end
    say("Looking for sounds in " .. dir, false, 5)
  else
    say("The list of folders cannot be written: " .. S.data, true)
  end
end
local function remove_folder(d)
  local l = S.folders()
  for i, q in ipairs(l) do
    if q == d then
      table.remove(l, i)
      break
    end
  end
  if not S.set_folders(l) then
    say("The list of folders cannot be written: " .. S.data, true)
    return
  end
  if place_dir == d then
    show_view("sounds")
  end
  S.scan()
  if B.version > 0 or B.scanning() then
    look_for_loops()
  end
  U.dirty = true
end
local function short(d)
  return d:match("[^/]+$") or d
end
local function files_of(d)
  if r.CF_ShellExecute then
    r.CF_ShellExecute(d)
  end
end
local look_for_loops
-- the folders of the user, as the folder button of Logic's compact navigation
local function places_menu(x, y)
  local m = {}
  local own_dir = B.project_folder()
  if own_dir then
    m[1] = {
      "Folder of This Project",
      function()
        show_view("loc", own_dir)
        look_for_loops(own_dir)
      end,
      on = page == "loc" and place_dir == own_dir,
    }
    m[2] = { "-" }
  end
  for _, d in ipairs(S.folders()) do
    m[#m + 1] = {
      short(d),
      function()
        show_view("loc", d)
      end,
      on = page == "loc" and place_dir == d,
    }
  end
  m[#m + 1] = { "-" }
  if page == "loc" then
    local d = place_dir
    if r.CF_ShellExecute then
      m[#m + 1] = {
        "Show in File Manager",
        function()
          files_of(d)
        end,
      }
    end
    if d ~= own_dir then
      m[#m + 1] = {
        "Remove from the Library",
        function()
          remove_folder(d)
        end,
      }
    end
    m[#m + 1] = { "-" }
  end
  m[#m + 1] = { "Add Location…", add_folder }
  U.menu(m, x, y)
end
local function change_sort(s, d)
  sort, down = s or sort, d
  setting("sort", sort)
  setting("down", down and 1 or 0)
  flat_pos = 0
  U.dirty = true
end
local function revert()
  local e = cur.id and S.find(cur.id)
  if e then
    want(e, 0)
  end
end
local function can_revert()
  return alive(track) and track ~= r.GetMasterTrack(0) and cur.id and S.find(cur.id)
end
local function can_save()
  return alive(track) and r.TrackFX_GetCount(track) > 0
end
local function toggle(name, v)
  setting(name, v and 1 or 0)
  U.dirty = true
  return v
end
local function media_explorer()
  return {
    "Media Explorer",
    function()
      r.Main_OnCommand(50124, 0)
    end,
    on = r.GetToggleCommandState(50124) == 1,
  }
end
-- loops: listening, placing, their menus
-- ---------------------------------------------------------------------------------------------------
-- the loop that is carried by the mouse, see carry()
local carried
-- {e, at}: is played then, so that a quick run through the list plays the last one only
local soon
-- the search for loops has been started; the folder it also looked into
local searched
local hear, silence, where_text, drop_loop, put_loop, sort_loops, loops_menu, save_loops
-- a function holds 200 names at most: what only this part needs stays inside it
do
  function look_for_loops(dir)
    searched = dir or true
    B.scan(true, dir)
  end
  local function recording()
    return r.GetPlayState() & 4 ~= 0
  end
  function hear(e, wait, from)
    if wait then
      soon = { e = e, at = r.time_precise() + wait }
      return
    end
    soon = nil
    local ok, why = B.play(e, from)
    if ok then
      if U.said() then
        say()
      end
    else
      say(why, true)
    end
    U.dirty = true
  end
  function silence()
    soon = nil
    B.stop()
    U.dirty = true
  end
  function where_text(t, pos) -- "Drums, bar 5"
    -- as in the ruler: a project may begin with another bar
    local beat = r.TimeMap2_timeToBeats(0, pos + 1e-6)
    local bar = r.format_timestr_pos(pos + 1e-6, "", 1):match("^%-?%d+")
    return (t and track_name(t) or "New track")
      .. ", bar "
      .. bar
      .. (beat >= 0.01 and (" beat %.4g"):format(floor((beat + 1) * 100 + 0.5) / 100) or "")
  end
  -- one undo step. t nil: a new track at place n
  function drop_loop(e, t, pos, n, last)
    silence()
    if recording() then
      say("Not while recording.", true)
      return
    end
    local why = t and B.why_not(t, e)
    if why then
      say(why, true)
      return
    end
    local it, on, new
    U.change("Add " .. (e.loop and "loop " or "") .. e.name, function()
      it, on, new = B.place(e, t, pos, n, last)
      return it ~= nil
    end)
    if not it then
      say(on, true)
      return
    end
    if new then
      r.TrackList_AdjustWindows(false)
    end
    if new and e.midi then
      say(e.name .. " is on a new track. Choose an instrument for it.", false, 6)
    else
      say(e.name .. ": " .. where_text(on, pos), false, 4)
    end
    return true
  end
  -- what was put down last: a held key or a quick row of clicks is one wish
  local placed = { at = 0 }
  -- at the playhead: on the selected track if that is right for it, else on a new one below it
  function put_loop(e, new)
    local pos, now = B.here(), r.time_precise()
    if
      placed.id == e.id
      and now - placed.at < 0.8
      and (math.abs(placed.pos - pos) < 1e-6 or r.GetPlayState() & 1 == 1)
    then
      placed.at = now
      return
    end
    local t = not new and B.track_for(e) or nil
    if t and B.is_there(t, e, pos) then
      placed = { id = e.id, pos = pos, at = now }
      say(e.name .. " is here already.", false, 4)
      return
    end
    local n, last
    if not t then
      n, last = B.behind()
    end
    if drop_loop(e, t, pos, n, last) then
      placed = { id = e.id, pos = pos, at = r.time_precise() }
    end
  end
  -- the selected regions, one after the other. The names come from the regions, only a single one is asked for its name
  local jobs -- {{d, name, kind, key}, ..., done, left, why}
  local function region_to_loops()
    if recording() then
      say("Not while recording.", true)
      return
    end
    if jobs then
      say("The last loops are still being written.", true)
      return
    end
    local l, left, why = {}, 0, nil
    for i = 0, r.CountSelectedMediaItems(0) - 1 do
      local d, no = B.describe(r.GetSelectedMediaItem(0, i))
      if d then
        l[#l + 1] = d
      else
        left = left + 1
        why = why or no
      end
    end
    if #l == 0 then
      say(why or "Select a region first.", true)
      return
    end
    local one, kind, tuned = #l == 1, l[1].kind, false
    for _, d in ipairs(l) do
      d.drum = d.kind == "drums" or d.kind == "perc"
      tuned = tuned or not d.drum
      if d.kind ~= kind then
        kind = nil
      end
    end
    local key = select(2, r.GetProjExtState(0, EXT, "key")) ~= ""
        and tuned
        and B.key_name(B.project_key())
      or ""
    local all = {}
    for _, k in ipairs(B.KINDS) do
      all[#all + 1] = k[2]
    end
    local title, name =
      one and "Add Region to Loops" or ("Add %d Regions to Loops"):format(#l), l[1].name
    kind = kind and B.kind[kind] or ""
    while true do
      -- a line for each value: a name may hold commas. REAPER adds empty ones behind a name with a single quote
      local ok, s = r.GetUserInputs(
        title,
        one and 3 or 2,
        (one and "Name:," or "") .. "Instrument:,Key (like Am or F#):,extrawidth=180,separator=\n",
        (one and name .. "\n" or "") .. kind .. "\n" .. key
      )
      if not ok then
        return
      end
      local v = {}
      for x in (s .. "\n"):gmatch("([^\n]*)\n") do
        v[#v + 1] = x
      end
      if one then
        name = B.file_name(table.remove(v, 1) or "")
      end
      kind, key = (v[1] or ""):gsub("^%s+", ""):gsub("%s+$", ""), v[2] or ""
      local k
      for _, q in ipairs(B.KINDS) do
        if q[2]:lower() == kind:lower() then
          k = q[1]
        end
      end
      local tone = key:find("%S") and B.key_of(key, true) or nil
      if one and (not name:find("%S") or name:sub(1, 1) == ".") then
        r.MB("The loop needs a name.", title, 0)
        name = l[1].name
      elseif kind ~= "" and not k then
        r.MB(
          "This instrument is not known. There are:\n"
            .. table.concat(all, ", ")
            .. "\n\nLeave it empty if none fits.",
          title,
          0
        )
      elseif key:find("%S") and not tone then
        r.MB("Write the key like C, F#, Bb or Am.", title, 0)
      else
        jobs = { done = 0, left = left, why = why }
        for _, d in ipairs(l) do
          jobs[#jobs + 1] = {
            d,
            one and name or d.name,
            k or not one and d.kind or nil,
            (one or not d.drum) and tone or nil,
          }
        end
        say(one and "Writing " .. name .. " …" or ("Writing %d loops …"):format(#l))
        return
      end
    end
  end
  function save_loops() -- each time round
    if not jobs then
      return
    end
    if jobs.busy then
      if not B.export_step(0.01) then
        return
      end
      local q = B.exported
      jobs.busy = nil
      if q.path then
        jobs.done, jobs.path = jobs.done + 1, q.path
      else
        jobs.left, jobs.why = jobs.left + 1, q.why
      end
    end
    local j = table.remove(jobs, 1)
    if j then
      if r.ValidatePtr2(0, j[1].item, "MediaItem*") then
        B.export(table.unpack(j, 1, 4))
        jobs.busy = true
      else
        jobs.left, jobs.why = jobs.left + 1, "The region is gone."
      end
      return
    end
    local q = jobs
    jobs = nil
    if q.path then
      V.loops.key = q.path
      look_for_loops(searched ~= true and searched or nil)
    end
    if q.left == 0 and q.done == 1 then
      say("Saved in My Loops: " .. (q.path:match("([^/]+)%.%w+$") or q.path), false, 6)
    elseif q.done == 0 then
      say(q.why, true)
    else
      say(
        ("Saved in My Loops: %d. "):format(q.done)
          .. (q.left > 0 and ("Left out: %d. "):format(q.left) .. (q.why or "") or ""),
        q.left > 0,
        8
      )
    end
  end
  function sort_loops(s, d)
    loop_sort, loop_down = s or loop_sort, d
    setting("loops_sort", loop_sort)
    setting("loops_down", d and 1 or 0)
    flat_pos = 0
    U.dirty = true
  end
  function loops_menu(x, y)
    local m, sub =
      { {
        "Show Attributes",
        function()
          tabled = toggle("loops_attributes", not tabled)
        end,
        on = tabled,
      }, {
        "Play Preview on Selection",
        function()
          listen = toggle("loops_listen", not listen)
        end,
        on = listen,
      } }, {}
    for _, q in ipairs({
      { "relevance", "Relevance" },
      { "-" },
      { "name", "Name" },
      { "type", "Type" },
      { "fav", "Favorites" },
      { "key", "Key" },
      { "bars", "Bars" },
      { "tempo", "Tempo" },
    }) do
      sub[#sub + 1] = q[2]
          and {
            q[2],
            function()
              sort_loops(q[1], loop_down)
            end,
            on = loop_sort == q[1],
          }
        or { "-" }
    end
    sub[#sub + 1] = { "-" }
    for i, q in ipairs({ "Ascending", "Descending" }) do
      sub[#sub + 1] = {
        q,
        function()
          sort_loops(nil, i == 2)
        end,
        on = loop_sort ~= "relevance" and loop_down == (i == 2),
        off = loop_sort == "relevance",
      }
    end
    m[#m + 1] = { "Sort By", sub = sub }
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Use Project Tempo",
      function()
        B.opt.tempo = toggle("loops_tempo", not B.opt.tempo)
      end,
      on = B.opt.tempo,
    }
    m[#m + 1] = {
      "Use Project Key",
      function()
        B.opt.key = toggle("loops_key", not B.opt.key)
      end,
      on = B.opt.key,
    }
    m[#m + 1] = { "-" }
    m[#m + 1] =
      { "Add Region to Loops…", region_to_loops, off = r.CountSelectedMediaItems(0) == 0 }
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Search for Loops Again",
      function()
        look_for_loops()
      end,
      off = B.scanning() ~= nil,
    }
    local l = {}
    for _, d in ipairs(S.folders()) do
      l[#l + 1] = {
        d,
        sub = {
          {
            "Show Its Sounds",
            function()
              show_view("loc", d)
            end,
          },
          {
            "Remove from the Library",
            function()
              remove_folder(d)
            end,
          },
        },
      }
    end
    m[#m + 1] = { "Add Location…", add_folder }
    m[#m + 1] = { "My Locations", sub = l }
    m[#m + 1] = { "-" }
    m[#m + 1] = media_explorer()
    if DARK then
      m[#m + 1] = { "-" }
      m[#m + 1] = {
        "Use Compact Navigation",
        function()
          compact = toggle("compact", not compact)
        end,
        on = compact,
      }
    end
    U.menu(m, x, y)
  end
end
local function more_menu(x, y)
  if page == "loops" then
    loops_menu(x, y)
    return
  end
  local m, sub = {}, {}
  if page ~= "all" and page ~= "loc" then
    m[#m + 1] = {
      "Show Columns",
      function()
        columns = toggle("columns", not columns)
        show_current(true)
      end,
      on = columns,
    }
  end
  m[#m + 1] = {
    "Show Attributes",
    function()
      attributes = toggle("attributes", not attributes)
    end,
    on = attributes,
  }
  for _, q in ipairs({
    { "relevance", "Relevance" },
    { "-" },
    { "name", "Name" },
    { "type", "Type" },
    { "fav", "Favorites" },
  }) do
    sub[#sub + 1] = q[2] and {
      q[2],
      function()
        change_sort(q[1], down)
      end,
      on = sort == q[1],
    } or { "-" }
  end
  sub[#sub + 1] = { "-" }
  for i, q in ipairs({ "Ascending", "Descending" }) do
    sub[#sub + 1] = {
      q,
      function()
        change_sort(nil, i == 2)
      end,
      on = sort ~= "relevance" and down == (i == 2),
      off = sort == "relevance",
    }
  end
  m[#m + 1] = { "Sort By", sub = sub }
  m[#m + 1] = { "-" }
  m[#m + 1] = { "Save Channel Strip Setting…", save_setting, off = not can_save() }
  m[#m + 1] = { "Revert to Saved Sound", revert, off = not can_revert() }
  m[#m + 1] = {
    "Remove Instrument from Track",
    function()
      local no = alive(track) and P.frozen(track)
      if no then
        say(no, true)
        return
      end
      U.change("Remove instrument", function()
        local i = alive(track) and S.place(track) or -1
        if i < 0 then
          return false
        end
        r.TrackFX_Delete(track, i)
        S.mark(track, nil)
      end)
    end,
    off = not alive(track) or S.place(track) < 0,
  }
  m[#m + 1] = { "-" }
  m[#m + 1] = {
    "Search for Sounds Again",
    function()
      read_settings()
      P.all(true)
      read_effects()
      changes = changes + 1
      S.scan()
      if B.version > 0 then
        look_for_loops()
      end
    end,
    off = S.scanning() ~= nil,
  }
  local l = {}
  for _, d in ipairs(S.folders()) do
    l[#l + 1] = {
      d,
      sub = {
        {
          "Show Its Sounds",
          function()
            show_view("loc", d)
          end,
        },
        {
          "Remove from the Library",
          function()
            remove_folder(d)
          end,
        },
      },
    }
  end
  m[#m + 1] = { "Add Location…", add_folder }
  m[#m + 1] = { "My Locations", sub = l }
  m[#m + 1] = { "-" }
  m[#m + 1] = media_explorer()
  if DARK then
    m[#m + 1] = { "-" }
    m[#m + 1] = {
      "Use Compact Navigation",
      function()
        compact = toggle("compact", not compact)
      end,
      on = compact,
    }
  end
  U.menu(m, x, y)
end
local function set_favorite(e)
  if not S.set_favorite(e.id, not S.favorites()[e.id]) then
    say("The favorites cannot be written: " .. S.data, true)
  end
  changes = changes + 1
  U.dirty = true
end
local function delete_setting(e)
  if
    not e
    or r.MB(
        'Delete the setting "' .. e.name .. '"? This cannot be undone.',
        "Delete Channel Strip Setting",
        4
      )
      ~= 6
  then
    return
  end
  local ok = os.remove(r.GetResourcePath() .. "/FXChains/" .. e.file)
  if not ok then
    say("This setting cannot be deleted: " .. e.file, true)
  end
  V[page].key = nil
  read_settings()
  changes = changes + 1
  U.dirty = true
end
local function item_menu(e) -- the words and keys of Logic's browser
  if e.fx then
    U.menu({
      {
        "Insert on " .. (alive(track) and track_name(track) or "Track"),
        function()
          insert_effect(e)
        end,
        off = not alive(track),
      },
    })
    return
  end
  local file = e.file and r.GetResourcePath() .. "/FXChains/" .. e.file
    or e.kind ~= "plugin" and e.path
  local fav = S.favorites()[e.id]
  local m = { {
    "Replace Patch",
    function()
      want(e, 0)
    end,
  } }
  if e.file then
    m[#m + 1] = {
      "Add to the Plug-ins of This Track",
      function()
        if not alive(track) then
          return
        end
        local ok, why = put(track, e, true)
        if not ok then
          say(why, true)
        end
      end,
      off = not alive(track),
    }
  end
  m[#m + 1] = {
    "New Track with Patch",
    function()
      new_track(e)
    end,
  }
  m[#m + 1] = { "-" }
  if not e.file then
    m[#m + 1] = {
      fav and "Remove from Favorites" or "Add to Favorites",
      function()
        set_favorite(e)
      end,
    }
    m[#m + 1] = { "-" }
  end
  if e.file then
    m[#m + 1] = {
      "Delete…",
      function()
        delete_setting(e)
      end,
    }
  end
  if file and r.CF_LocateInExplorer then
    m[#m + 1] = {
      "Show in File Manager",
      function()
        r.CF_LocateInExplorer(file)
      end,
    }
  end
  U.menu(m)
end

-- pictures of the rows
-- --------------------------------------------------------------------------------------------------------------
local function plays(e)
  return e.id == cur.id or e.file and not cur.id and cur.setting == e.name
end
-- Replace Mode: a click loads; else it only chooses
local function use(e)
  if replace then
    want(e)
  else
    V[page].key = e.id
    say()
  end
end
local mouse_loop, table_columns, draw_loop
do
  local function loop_menu(e)
    local what_ = e.loop and "Loop" or "One-Shot"
    U.menu({
      {
        "New Track with " .. what_,
        function()
          put_loop(e, true)
        end,
      },
      {
        "Place " .. what_ .. " at Playhead",
        function()
          put_loop(e)
        end,
      },
      { "-" },
      {
        S.favorites()[e.id] and "Remove from Favorites" or "Add to Favorites",
        function()
          set_favorite(e)
        end,
      },
      { "-" },
      r.CF_LocateInExplorer and {
        "Show in File Manager",
        function()
          r.CF_LocateInExplorer(e.path)
        end,
      } or { "-" },
    })
  end
  function B.facts(e) -- "124 bpm · 4 Bars · Am"
    local o = {}
    if e.tempo then
      o[1] = B.tempo_text(e) .. " bpm"
      local n = B.bars_text(e)
      o[2] = n .. (n == "1" and " Bar" or " Bars")
    elseif e.len then
      o[1] = e.len < 1 and ("%.0f ms"):format(e.len * 1000) or ("%.1f s"):format(e.len)
    end
    if e.key then
      o[#o + 1] = B.key_name(e.key)
    end
    return o
  end
  -- the mouse on a loop: a click plays, a second one stops, a double click puts it at the playhead,
  -- dragging carries it into the tracks
  -- the loop that plays and was clicked: it stops when the button goes up, unless it is dragged
  local stop_on
  function mouse_loop(e, a, heart)
    local on_heart = heart and a.over and M.x >= heart and M.x < heart + px(17)
    if a.over then
      U.tip(
        "item_" .. e.id,
        on_heart and (S.favorites()[e.id] and "Remove from Favorites" or "Add to Favorites")
          or e.name
            .. "\n"
            .. B.type_of(e)
            .. (e.kind and ", " .. B.kind[e.kind] or "")
            .. "\n"
            .. table.concat(B.facts(e), ", ")
            .. (e.guess and "\n~: worked out from its length" or "")
            .. (e.by ~= "" and "\n" .. e.by or "")
      )
    end
    if a.right then
      U.keep = nil
      V[page].key = e.id
      loop_menu(e)
    elseif a.press then
      U.keep = true
      U.dirty = true
      if on_heart then
        M.held = nil
        set_favorite(e)
      elseif a.double then
        M.held = nil
        V[page].key = e.id
        put_loop(e)
      else
        stop_on = B.playing() == e and e or nil
        V[page].key = e.id
        if not stop_on then
          if listen then
            hear(e)
          else
            say()
          end
        end
      end
    elseif a.moved and a.held and not carried and M.down then
      carried = { e = e }
    elseif a.click and stop_on == e then
      stop_on = nil
      silence()
    end
    return on_heart
  end
end
-- the mouse on a sound. heart: the place of the heart, {x, w}
local function mouse_item(e, a, heart, x, w)
  if e.au then
    return mouse_loop(e, a, heart)
  end
  local on_heart = heart and a.over and M.x >= heart and M.x < heart + px(17)
  if a.over then
    U.tip(
      "item_" .. e.id,
      on_heart and (S.favorites()[e.id] and "Remove from Favorites" or "Add to Favorites")
        or e.name
          .. "\n"
          .. type_of(e)
          .. (e.by and e.by ~= "" and ", " .. e.by or "")
          .. (e.cat and "\n" .. title_of(e.cat) or "")
    )
  end
  if a.right then
    U.keep = nil
    V[page].key = e.id
    item_menu(e)
  elseif a.press then
    U.keep = true
    U.dirty = true
    local twice = a.double or again and again.id == e.id and r.time_precise() < again.till
    if on_heart then
      M.held = nil
      set_favorite(e)
    elseif e.fx then
      V[page].key = e.id
      if twice then
        M.held = nil
      end
    elseif not twice then
      use(e)
    elseif not replace then
      M.held = nil
      new_track(e)
    end
  elseif a.click and e.fx then
    insert_effect(e)
  end
  return on_heart
end
-- a favourite, or an empty heart where the mouse is
local function heart(e, x, y, h, over, strong)
  if S.favorites()[e.id] then
    U.icon("b_heart", x, y, px(17), h, strong and 1 or 0.6)
  elseif over then
    U.icon("b_hollow", x, y, px(17), h, strong and 1 or 0.5)
  end
end
local function draw_column(c, x, y, w, h)
  local v, l = V[page], cols[c] or {}
  local dir = v.path[c]
  v.pos[c] = draw_rows("col" .. c, x, y, w, h, #l, v.pos[c] or 0, "track", function(pos, w)
    local rh = px(ROW)
    for k = 1, min(#l - pos, -(-h // rh)) do
      local q = l[k + pos]
      local ry = y + (k - 1) * rh
      local e = q.e
      local a = U.hit((e and "item_" or "dir_" .. c) .. q.key, x, ry, w, rh)
      local on = q.key == (e and v.key or not e and dir)
      local in_x, in_w = x + (DARK and px(4) or 0), w - (DARK and px(5) or 0)
      if on then
        U.rect(in_x, ry, in_w, rh, c == v.col and C.chosen or C.way)
      elseif a.over then
        U.rect(in_x, ry, in_w, rh, C.hover, 0.04)
      end
      local tx, right = x + px(12), x + w - px(e and 2 or 5)
      if e then
        local is_on = plays(e)
        if is_on then
          U.box(x + px(6), ry + (rh - px(3)) // 2, px(3), px(3), px(1.5), C.text)
        end
        local hx
        if not e.fx and not e.file and (a.over or S.favorites()[e.id]) then
          hx = right - px(15)
        end
        local s = mouse_item(e, a, hx, x, w)
        if hx then
          heart(e, hx, ry, rh, a.over, s)
          right = hx - px(1)
        end
        local small = attributes and type_of(e) or apart[e.id] or ""
        local room = right - tx
        if small ~= "" then
          local sw = min(U.width(small, 9), max(room - U.width(e.name, SIZE) - px(8), px(36)))
          U.text(small, right - sw, ry, sw, rh, 9, on and C.text or C.b_small, "r")
          room = room - sw - px(6)
        end
        (is_on and U.bold or U.text)(e.name, tx, ry, room, rh, SIZE, is_on and C.text or C.b_text)
      else
        U.icon("b_more", right - px(6), ry, px(6), rh, on and 0.75 or 0.42)
        U.text(q.title, tx, ry, right - px(9) - tx, rh, SIZE, C.b_text)
        if a.press then
          U.keep = true
          local path = {}
          for i = 1, c - 1 do
            path[i] = v.path[i]
          end
          path[c] = q.key
          if on then
            v.col = c
            v.key = nil
            for i = #v.path, c + 1, -1 do
              v.path[i] = nil
            end
            U.dirty = true
          else
            go(path, c)
          end
        end
      end
    end
  end)
end
do
  local TILE = { ["Audio Loop"] = "lo_audio", ["MIDI Loop"] = "lo_midi", ["One-Shot"] = "lo_shot" }
  -- the columns of the table from the right: {id, name, x, width}. A narrow panel leaves some away,
  -- the name needs its room
  function table_columns(x, w)
    local o, right, room = {}, x + w - px(BAR), w - px(BAR + 29)
    local l = { { "tempo", "Tempo", 48 }, { "bars", "Bars", 40 }, { "key", "Key", 42 } }
    while #l > 1 do
      local n = 0
      for _, q in ipairs(l) do
        n = n + px(q[3])
      end
      if room - n >= px(84) then
        break
      end
      table.remove(l, 2)
    end
    for _, q in ipairs(l) do
      local cw = px(q[3])
      right = right - cw
      room = room - cw
      o[#o + 1] = { q[1], q[2], right, cw }
    end
    if room >= px(172) then
      for _, id in ipairs({ "mine", "fav" }) do
        right = right - px(21)
        o[#o + 1] = { id, nil, right, px(21) }
      end
    end
    o.right = right
    return o
  end
  function draw_loop(e, a, on, x, y, w, h, cols_)
    local ink, small = on and C.text or C.b_text, on and C.text or C.lo_small
    if B.playing() == e then
      U.icon("lo_speaker", x + px(8), y, px(13), h, 0.62)
    else
      U.icon(TILE[B.type_of(e)], x + px(8), y, px(13), h)
    end
    local tx, right = x + px(29), x + w - px(BAR + 4)
    local hx
    if cols_ then
      right = cols_.right - px(3)
      for _, c in ipairs(cols_) do
        if c[1] == "fav" then
          hx = c[3] + px(2)
        elseif c[1] == "mine" then
          if own(e) then
            U.icon("b_person", c[3], y, c[4], h, 0.6)
          end
        else
          local s = c[1] == "tempo" and B.tempo_text(e)
            or c[1] == "bars" and B.bars_text(e)
            or c[1] == "key" and B.key_name(e.key)
            or ""
          local in_ = c[1] == "key" and px(12) or px(6)
          if in_ > px(6) and s ~= "" then
            U.icon("lo_chord", c[3] + px(6), y, px(4), h, on and 0.85 or 0.55)
          end
          U.text(s, c[3] + in_, y, c[4] - in_, h, SIZE, small)
        end
      end
      if not hx and (a.over or S.favorites()[e.id]) then
        hx = right - px(16)
        right = hx - px(2)
      end
    else
      hx = x + w - px(44)
      if own(e) then
        U.icon("b_person", x + w - px(23), y, px(10), h, 0.6)
      end
      right = hx - px(3)
    end
    local s = mouse_loop(e, a, hx)
    if hx then
      heart(e, hx, y, h, a.over, s)
    end
    local room, by = right - tx, apart[e.id]
    if by then
      local sw = min(U.width(by, 9), max(room - U.width(e.name, SIZE) - px(8), px(36)))
      U.text(by, right - sw, y, sw, h, 9, small, "r")
      room = room - sw - px(6)
    end
    U.text(e.name, tx, y, room, h, SIZE, ink)
  end
end
local function draw_flat(x, y, w, h)
  local rh = px(ROW)
  local cols_ = page == "loops" and tabled and table_columns(x, w) or nil
  flat_pos = draw_rows("flat", x, y, w, h, #items, flat_pos, "over", function(pos)
    for k = 1, -(-h // rh) do
      local ry = y + (k - 1) * rh
      local e = items[k + pos]
      if (k + pos) % 2 == 1 then
        U.rect(x, ry, w, rh, C.row_a)
      else
        U.rect(x, ry, w, rh, C.row_b)
      end
      if e and #items > 0 then
        local a = U.hit("item_" .. e.id, x, ry, w - px(BAR), rh)
        local on = V[page].key == e.id
        if on then
          U.rect(x, ry, w, rh, C.chosen)
        elseif a.over then
          U.rect(x, ry, w, rh, C.hover, 0.04)
        end
        if e.au then
          draw_loop(e, a, on, x, ry, w, rh, cols_)
          goto next
        end
        if plays(e) then
          U.box(x + px(3), ry + (rh - px(3)) // 2, px(3), px(3), px(1.5), C.text)
        end
        U.icon(
          e.fx and "b_tile_fx" or e.file and "b_tile_set" or "b_tile_sound",
          x + px(8),
          ry,
          px(13),
          rh
        )
        local right = x + w - px(27)
        local hx = not e.fx and not e.file and x + w - px(44) or nil
        local s = mouse_item(e, a, hx, x, w)
        if hx then
          heart(e, hx, ry, rh, a.over, s)
          right = hx - px(3)
        end
        if own(e) then
          U.icon("b_person", x + w - px(23), ry, px(10), rh, 0.6)
        end
        local tx = x + px(29)
        local small, room = attributes and type_of(e) or apart[e.id] or "", right - tx
        if small ~= "" then
          local sw = min(U.width(small, 9), max(room - U.width(e.name, SIZE) - px(8), px(44)))
          U.text(small, right - sw, ry, sw, rh, 9, on and C.text or C.b_small, "r")
          room = room - sw - px(6)
        end
        U.text(e.name, tx, ry, room, rh, SIZE, C.b_text)
      end
      ::next::
    end
  end)
end

-- buttons
-- ----------------------------------------------------------------------------------------------------------------------------
local BW, BH = 27, DARK and 19 or 18
-- text or icon; how: true lit, "off" cannot be used
local function button(id, x, y, w, icon, text, tip, how)
  local off, h = how == "off", px(BH)
  local a = off and U.hit(id, x, y, w, h, tip) or U.hit(id, x, y, w, h, tip)
  U.box(x, y, w, h, px(5), off and C.b_dead or how and C.on or C.b_button)
  if not off and a.over then
    U.box(x, y, w, h, px(5), C.hover, a.held and 0.16 or 0.07)
  end
  if icon then
    U.icon(icon, x, y, w, h, off and 0.4 or 0.87)
  elseif text then
    U.text(text, x + px(4), y, w - px(8), h, 11, off and C.b_small or C.b_text, "c")
  end
  if off then
    return { over = a.over }
  end
  return a
end

-- keyboard
-- ----------------------------------------------------------------------------------------------------------------------------
local function open_row(i) -- chooses row i of the column with the keyboard
  local v = V[page]
  local c = v.col
  local q = cols[c] and cols[c][i]
  if not q then
    return
  end
  v.pos[c] = reveal(i, #cols[c], v.pos[c] or 0)
  if q.e then
    local same = v.key == q.key
    v.key = q.key
    if not q.e.fx and not same and replace then
      want(q.e, 0.18)
    end
  elseif v.path[c] ~= q.key then
    local path = {}
    for k = 1, c - 1 do
      path[k] = v.path[k]
    end
    path[c] = q.key
    go(path, c)
  end
  U.dirty = true
end
local function chosen_row(l, v)
  return v.key and has(l, v.key) or v.path[v.col] and has(l, v.path[v.col])
end
local function move(d) -- d: rows, or "first", "last"
  lists()
  local v = V[page]
  local n = flat() and #items or cols[v.col] and #cols[v.col] or 0
  if n == 0 then
    return
  end
  local pos = flat() and flat_pos or v.pos[v.col] or 0
  local i
  if flat() then
    i = v.key and at[v.key]
  else
    i = chosen_row(cols[v.col], v)
  end
  i = d == "first" and 1
    or d == "last" and n
    or i and max(1, min(n, i + d))
    or (d > 0 and min(n, pos + 1) or pos + 1)
  if not flat() then
    open_row(i)
    return
  end
  local e = items[i]
  local same = e.id == v.key
  v.key = e.id
  flat_pos = reveal(i, n, flat_pos)
  if e.au then
    if not same and listen then
      hear(e, 0.07)
    end
  elseif not e.fx and not same and replace then
    want(e, 0.18)
  end
  U.dirty = true
end
local function chosen()
  local v = V[page]
  return v.key and items[at[v.key] or 0]
end
-- Return: with Replace Mode the sound comes onto the track, else onto a new one; Ctrl+Return always
-- replaces
local function enter(e, always)
  if e.au then
    put_loop(e, always)
  elseif e.fx then
    insert_effect(e)
  elseif replace or always then
    want(e, 0)
  else
    new_track(e)
  end
end
local function key(c)
  local K = U.KEY
  local v = V[page]
  if (c == 13 or c == 10) and M.ctrl and not M.alt then
    local e = chosen()
    if e then
      enter(e, true)
      return true
    end
    return false
  end
  -- meant for the list: in the arrange window it would remove the track or its regions
  if (c == 8 or c == K.delete) and not M.ctrl then
    return true
  end
  if M.ctrl or M.alt then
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
  elseif c == K.left or c == K.right then
    if flat() then
      local e = c == K.right and chosen()
      if e and e.au then
        hear(e)
      end
      return true
    end
    lists()
    if c == K.left then
      if v.col > 1 then
        v.col = v.col - 1
        v.key = nil
        for i = #v.path, v.col + 1, -1 do
          v.path[i] = nil
        end
      end
    elseif v.path[v.col] and cols[v.col + 1] and #cols[v.col + 1] > 0 then
      v.col = v.col + 1
      if not cols[v.col][1].e then
        open_row(1)
      end
    end
    U.dirty = true
  elseif c == K.enter then
    local e = chosen()
    if e then
      enter(e)
    elseif not flat() and v.path[v.col] then
      key(K.right)
    else
      return false
    end
  elseif c == K.escape and carried then
    carried.off = true
    M.held = nil
    U.dirty = true
  elseif c == K.escape and U.pop then
    U.pop = nil
    U.keep = nil
    U.dirty = true
  elseif c == K.escape and B.playing() then
    B.stop()
    U.dirty = true
  elseif c == K.escape and (query ~= "" or filtered() or U.said()) then
    query, F = "", {}
    say()
    show_current(true)
    U.dirty = true
  else
    return false
  end
  return true
end
local function search(text)
  query = text
  flat_pos = 0
  U.dirty = true
  if text == "" then
    show_current(false)
  end
end
local function type_search()
  U.type("search", query, function(s)
    if s ~= query then
      search(s)
    end
  end, search)
  U.edit.stop = function()
    search("")
  end
  -- the arrows walk through the results while the text stays
  U.edit.keys = function(c)
    if c == U.KEY.up or c == U.KEY.down or c == U.KEY.pageup or c == U.KEY.pagedown then
      key(c)
      return true
    end
    if c == 13 then
      U.finish(true)
      U.keep = true
      lists()
      local e = flat() and items[at[V[page].key] or 1]
      if e then
        V[page].key = e.id
        if e.au then
          hear(e)
        elseif e.fx or e.id ~= cur.id or not replace then
          enter(e, M.ctrl)
        end
      end
      U.dirty = true
      return true
    end
  end
end

-- the filters: a window with all of them, the chosen ones as signs above the list
-- -----------------------------------------------------------
local function plug_ins() -- {name, how many}
  local n, names = {}, {}
  for _, e in ipairs(S.list) do
    if e.kind ~= "plugin" then
      local k = S.plug_name(e)
      if not n[k] then
        n[k] = 0
        names[#names + 1] = k
      end
      n[k] = n[k] + 1
    end
  end
  table.sort(names, function(a, b)
    return a:lower() < b:lower()
  end)
  return names, n
end
local function set_filter(k, v)
  if F[k] == v then
    F[k] = nil
  else
    F[k] = v
  end
  flat_pos = 0
  V[page].key = nil
  U.dirty = true
  if not flat() then
    show_current(false)
  end
end
local function key_menu(x, y)
  local function keys(from, m)
    local l = {}
    for i = from, from + 11 do
      l[#l + 1] = {
        B.key_name(i):gsub("m$", "") .. " " .. m,
        function()
          F.key = i
          flat_pos = 0
          U.dirty = true
        end,
        on = F.key == i,
      }
    end
    return l
  end
  local k = B.project_key()
  U.menu(
    {
      {
        "Any Key",
        function()
          F.key, F.near = nil, nil
          flat_pos = 0
          U.dirty = true
        end,
        on = not F.key,
      },
      {
        "Project Key: " .. B.key_name(k),
        function()
          F.key = k
          flat_pos = 0
          U.dirty = true
        end,
        on = F.key == k,
      },
      { "-" },
      { "Major", sub = keys(0, "major") },
      { "Minor", sub = keys(12, "minor") },
      { "-" },
      {
        "Related Keys Too",
        function()
          F.near = not F.near or nil
          flat_pos = 0
          U.dirty = true
        end,
        on = F.near,
        off = not F.key,
      },
    },
    x,
    y
  )
end
local function clear_filters()
  F, query = {}, ""
  flat_pos = 0
  U.dirty = true
  show_current(link)
end
-- {title, colour, colour of the text, tags = {{text, filter, value, icon}}}
local function groups()
  if next(found) == nil then
    one_list()
  end
  local o = {}
  local function types()
    local l = {}
    for _, k in ipairs({ "Audio Loop", "MIDI Loop", "One-Shot" }) do
      if found[k] or F.type == k then
        l[#l + 1] = { k, "type", k }
      end
    end
    o[#o + 1] = { "Type", C.t_type, C.t_type2, tags = l }
  end
  if page == "loops" then
    o[1] = {
      nil,
      C.t_type,
      C.b_text,
      tags = { { "Favorites", "fav", true, "b_hollow" }, { "My Sounds", "mine", true, "b_person" } },
    }
    types()
    local l = {}
    for _, k in ipairs(B.KINDS) do
      if found[k[1]] or F.kind == k[1] then
        l[#l + 1] = { k[2], "kind", k[1] }
      end
    end
    o[#o + 1] = { "Instruments", C.t_kind, C.t_kind2, tags = l }
    l = {
      {
        F.key and "Key: " .. B.key_name(F.key) .. (F.near and " and Related" or "") or "Key",
        "key",
        F.key or 0,
        menu = key_menu,
      },
    }
    o[#o + 1] = { "Key", C.t_plug, C.t_plug2, tags = l }
    l = {}
    for _, q in ipairs(TEMPOS) do
      l[#l + 1] = { q[2], "tempo", q[1] }
    end
    o[#o + 1] = { "Tempo", C.t_fx, C.t_fx2, tags = l }
    return o
  end
  if page ~= "fx" then
    local l =
      { { "Favorites", "fav", true, "b_hollow" }, { "My Sounds", "mine", true, "b_person" } }
    if page == "loc" then
      l[2] = nil
    end
    o[#o + 1] = { nil, C.t_type, C.b_text, tags = l }
    if page ~= "sounds" then
      types()
    end
    l = {}
    local up = F.cat and S.category[F.cat] and (S.category[F.cat].parent or F.cat)
    for _, c in ipairs(S.CATEGORIES) do
      if (found[c[1]] or F.cat == c[1]) and not c[4] then
        l[#l + 1] = { c[2], "cat", c[1], up = up == c[1] }
      end
      if c[4] and c[4] == up and (found[c[1]] or F.cat == c[1]) then
        l[#l + 1] = { c[2], "cat", c[1] }
      end
    end
    o[#o + 1] = { "Instruments", C.t_kind, C.t_kind2, tags = l }
    l = {}
    for _, n in ipairs(plug_ins()) do
      if found["plug:" .. n] or F.plug == n then
        l[#l + 1] = { n, "plug", n }
      end
    end
    o[#o + 1] = { "Plug-ins", C.t_plug, C.t_plug2, tags = l }
  end
  if page == "fx" or page == "all" then
    local l = {}
    for _, c in ipairs(P.CATEGORIES) do
      if found["fx:" .. c] or F.cat == "fx:" .. c then
        l[#l + 1] = { c, "cat", "fx:" .. c }
      end
    end
    o[#o + 1] = { "Effects", C.t_fx, C.t_fx2, tags = l }
  end
  return o
end
-- the same as a menu: classic, and when the window has no room
local function filter_menu(x, y)
  local m = {}
  for _, g in ipairs(groups()) do
    local l = {}
    for _, t in ipairs(g.tags) do
      l[#l + 1] = {
        t[1],
        function()
          if t.menu then
            t.menu(x, y)
          else
            set_filter(t[2], t[3])
          end
        end,
        on = F[t[2]] == t[3],
      }
    end
    if g[1] then
      m[#m + 1] = { g[1], sub = l }
    else
      for _, q in ipairs(l) do
        m[#m + 1] = q
      end
    end
  end
  m[#m + 1] = { "-" }
  m[#m + 1] = { "Clear All Filters", clear_filters, off = not filtered() }
  U.menu(m, x, y)
end
local function filter_window(x0, y0, w, real) -- real: draws; else only says how high it is
  local y, IN, TAG = y0 + px(30), px(8), px(18)
  if real then
    U.box(x0, y0, w, U.pop.h, px(7), C.b_card)
    U.bold("All Filters", x0, y0, w, px(30), 11, C.title, "c")
    local a = U.hit("filters_close", x0 + w - px(26), y0 + px(6), px(18), px(18), "Close")
    U.box(x0 + w - px(26), y0 + px(6), px(18), px(18), px(9), C.b_group)
    U.icon("b_close", x0 + w - px(26), y0 + px(6), px(18), px(18), a.over and 1 or 0.75)
    if a.press then
      M.held = nil
      U.pop = nil
      U.dirty = true
    end
  end
  for _, g in ipairs(groups()) do
    if #g.tags > 0 then
      -- the places first: the card behind them has to be painted before
      local top, tx, ty, put = y, x0 + 2 * IN, y + (g[1] and px(27) or px(7)), {}
      for _, t in ipairs(g.tags) do
        local tw = U.width(t[1], 11) + px(12) + ((t[4] or t.menu) and px(14) or 0)
        if tx + tw > x0 + w - 2 * IN and tx > x0 + 2 * IN then
          tx = x0 + 2 * IN
          ty = ty + TAG + px(4)
        end
        put[#put + 1] = { t, tx, ty, tw }
        tx = tx + tw + px(4)
      end
      y = ty + TAG + px(8)
      if real then
        U.box(x0 + IN, top, w - 2 * IN, y - top, px(7), C.b_group)
        if g[1] then
          U.bold(g[1], x0 + 2 * IN, top + px(3), w - 4 * IN, px(20), 11, C.title)
        end
        for _, q in ipairs(put) do
          local t, qx, qy, tw = table.unpack(q)
          local on = F[t[2]] == t[3] or t.up
          local a = U.hit("tag_" .. t[2] .. tostring(t[3]), qx, qy, tw, TAG)
          U.box(qx, qy, tw, TAG, px(4), on and g[2] or C.b_tag)
          if a.over then
            U.box(qx, qy, tw, TAG, px(4), C.hover, 0.08)
          end
          local off = 0
          if t[4] then
            U.icon(t[4], qx + px(4), qy, px(12), TAG, 0.87)
            off = px(14)
          end
          U.text(t[1], qx + px(6) + off, qy, tw, TAG, 11, on and C.text or g[3])
          if t.menu then
            U.icon("updown", qx + tw - px(15), qy, px(10), TAG, 0.7)
            if a.press then
              M.held = nil
              t.menu(qx, qy + TAG)
            end
          elseif a.press then
            M.held = nil
            if t.up and F[t[2]] ~= t[3] then
              F.cat = nil
            end
            set_filter(t[2], t[3])
          end
        end
      end
      y = y + IN
    end
  end
  return y - y0
end
local function filter_button(x, y)
  local a = button(
    "filters",
    x,
    y,
    px(BW),
    "b_filter",
    nil,
    "All Filters: only one kind of sound, one plug-in, the favorites",
    U.pop and not U.pop.volume or filtered() and true
  )
  if not a.press then
    return
  end
  M.held = nil
  if U.closed then
    return
  end
  lists()
  local w = min(U.w - px(16), px(420))
  local h = filter_window(0, 0, w)
  if y + px(BH + 4) + h > U.h - px(8) then
    filter_menu(x, y + px(BH))
    return
  end
  U.keep = true -- Escape closes it
  U.popup(x + px(BW) - w, y + px(BH + 5), w, h, function(px_, py_, pw)
    lists()
    local nh = filter_window(0, 0, pw)
    if nh ~= U.pop.h then
      U.pop.h = nh
      U.dirty = true
    end
    filter_window(px_, py_, pw, true)
  end)
end
local function chips()
  return (filtered() and true or false)
end
local function draw_chips(x, y, w) -- returns the height
  if not chips() then
    return 0
  end
  local h = px(DARK and 32 or 28)
  local bh = px(BH)
  local by = y + (h - bh) // 2
  U.rect(x, y, w, h, C.b_head)
  local cx, right = x + px(8), x + w - px(27)
  local function chip(id, text, c, clear)
    local tw = min(U.width(text, 11) + px(10), right - cx - px(4))
    if tw < px(20) then
      return
    end
    local a = U.hit("chip_" .. id, cx, by, tw, bh, "Remove this filter")
    U.box(cx, by, tw, bh, px(5), c)
    if a.over then
      U.box(cx, by, tw, bh, px(5), C.hover, 0.12)
    end
    U.text(text, cx + px(5), by, tw - px(10), bh, 11, C.text, "c")
    if a.press then
      M.held = nil
      clear()
    end
    cx = cx + tw + px(4)
  end
  if F.fav then
    chip("fav", "Favorites", C.t_type, function()
      set_filter("fav", true)
    end)
  end
  if F.mine then
    chip("mine", "My Sounds", C.t_type, function()
      set_filter("mine", true)
    end)
  end
  if F.cat then
    local up = S.category[F.cat] and S.category[F.cat].parent
    if up then
      chip("up", title_of(up), C.t_kind, function()
        set_filter("cat", F.cat)
      end)
    end
    chip("cat", title_of(F.cat), F.cat:sub(1, 3) == "fx:" and C.t_fx or C.t_kind, function()
      if up then
        set_filter("cat", up)
      else
        set_filter("cat", F.cat)
      end
    end)
  end
  if F.type then
    chip("type", F.type, C.t_type, function()
      set_filter("type", F.type)
    end)
  end
  if F.kind then
    chip("kind", B.kind[F.kind], C.t_kind, function()
      set_filter("kind", F.kind)
    end)
  end
  if F.key then
    chip("key", B.key_name(F.key) .. (F.near and " and Related" or ""), C.t_plug, function()
      F.near = nil
      set_filter("key", F.key)
    end)
  end
  if F.tempo then
    for _, q in ipairs(TEMPOS) do
      if q[1] == F.tempo then
        chip("tempo", q[2], C.t_fx, function()
          set_filter("tempo", F.tempo)
        end)
      end
    end
  end
  if F.plug then
    chip("plug", F.plug, C.t_plug, function()
      set_filter("plug", F.plug)
    end)
  end
  local a = U.hit("chips", x + w - px(25), by, px(19), bh, "Remove all filters and the search")
  U.icon("b_cross", x + w - px(25), by, px(19), bh, a.over and 1 or 0.62)
  if a.press then
    M.held = nil
    clear_filters()
  end
  return h
end

-- the panel
-- ------------------------------------------------------------------------------------------------------------------------------
local function line(x, y, w)
  U.rect(x, y, w, 1, C.b_line)
end
local draw_words, draw_table_head, player_shown, draw_player, volume_button, draw_loops_foot, draw_no_loops, player_moved
do
  -- "Loops | One-Shots" above the list: only one of them, or both
  function draw_words(x0, y, w)
    local h = px(DARK and 33 or 29)
    U.rect(x0, y, w, h, DARK and C.b_list or C.b_head)
    U.rect(x0, y + h - 1, w, 1, DARK and { 15, 15, 15 } or C.b_line)
    local a, b = U.width("Loops", 11) + px(16), U.width("One-Shots", 11) + px(16)
    local bh = px(19)
    local x, by = x0 + (w - a - b) // 2, y + (h - 1 - bh) // 2
    U.box(x, by, a + b, bh, px(5), C.lo_seg)
    for i, q in ipairs({
      { "loops", "Loops", a, "Show only loops" },
      { "one-shots", "One-Shots", b, "Show only one-shots: single hits and sounds without a tempo" },
    }) do
      local on = what == q[1]
      local m = U.hit("words_" .. q[1], x, by, q[3], bh, q[4])
      if on then
        U.box(x, by, q[3], bh, px(5), C.on)
      elseif m.over then
        U.box(x, by, q[3], bh, px(5), C.hover, 0.06)
      end
      U.text(q[2], x, by, q[3], bh, 11, on and C.on_text or C.b_text, "c")
      if m.press then
        M.held = nil
        what = on and "" or q[1]
        setting("loops_what", what)
        flat_pos = 0
        U.dirty = true
      end
      x = x + q[3]
    end
    return h
  end
  -- a click sorts, a second one the other way round, a third one goes back
  function draw_table_head(x0, y, w)
    local h = px(22)
    U.rect(x0, y, w, h, C.lo_head)
    U.rect(x0, y + h - 1, w, 1, C.lo_rule)
    local cols_ = table_columns(x0, w)
    local l =
      { { "type", nil, x0, px(24) }, { "name", "Name", x0 + px(24), cols_.right - x0 - px(24) } }
    for i = #cols_, 1, -1 do
      l[#l + 1] = cols_[i]
    end
    for i, c in ipairs(l) do
      local on = loop_sort == c[1]
      local a = c[1] ~= "mine" and U.hit("head_" .. c[1], c[3], y, c[4], h, "Click: sort") or {}
      local ink = on and C.title or C.lo_head_text
      if i > 1 then
        U.rect(c[3], y + (h - 1 - px(12)) // 2, 1, px(12), C.lo_rule)
      end
      if a.over then
        U.rect(c[3] + 1, y, c[4] - 1, h - 1, C.hover, 0.05)
      end
      if c[2] then
        local tx = c[3] + px(c[1] == "name" and 5 or 6)
        local tw = U.bold(c[2], tx, y, c[4] - px(7), h - 1, 10, ink)
        if on and tx + tw + px(9) <= c[3] + c[4] then
          U.icon(loop_down and "lo_down" or "lo_up", tx + tw + px(3), y, px(6), h - 1, 0.85)
        end
      else
        U.icon(
          c[1] == "type" and "b_grid" or c[1] == "fav" and "b_heart" or "b_person",
          c[3] + (i == 1 and px(8) or 0),
          y,
          i == 1 and px(13) or c[4],
          h - 1,
          on and 0.95 or 0.6
        )
      end
      if a.press then
        M.held = nil
        if not on then
          sort_loops(c[1], false)
        elseif not loop_down then
          sort_loops(nil, true)
        else
          sort_loops("relevance", false)
        end
      end
    end
    return h
  end
  -- the player: what is chosen or played, its picture, where it is
  local WAVE = 7 -- gfx picture
  local function in_player()
    local e = B.playing()
    if e then
      return e
    end
    e = chosen()
    return e and e.au and e or nil
  end
  function player_shown()
    return page == "loops" or (page == "all" or page == "loc") and in_player() ~= nil
  end
  local drawn -- what the picture shows
  -- the sound in light (upper half) and dimmed (lower half); nil: not ready
  local function wave_picture(e, w, h)
    local p = B.wave(e)
    if not p then
      return false
    end
    local id = e.path .. "|" .. w .. "|" .. h
    if drawn == id then
      return true
    end
    drawn = id
    local dest = gfx.dest
    gfx.dest = WAVE
    gfx.setimgdim(WAVE, -1, -1)
    gfx.setimgdim(WAVE, w, 2 * h)
    local k = e.midi and "lo_midi" or "lo_audio"
    local mid = h / 2
    for part, c in ipairs({ C[k .. "_lit"], C[k .. "_dim"] }) do
      local top = (part - 1) * h
      U.rect(0, top, w, h, C[k])
      if p.notes then
        local lo, hi = 127, 0
        for _, n in ipairs(p.notes) do
          lo, hi = min(lo, n[3]), max(hi, n[3])
        end
        local nh = max(px(1), min(px(3), (h - px(6)) // (hi - lo + 1)))
        local beats = max(1, p.beats or 1)
        for _, n in ipairs(p.notes) do
          local nx = floor(n[1] / beats * w)
          U.rect(
            nx,
            top
              + px(3)
              + floor(
                (h - px(6) - nh) * (hi - n[3]) / max(1, hi - lo)
                  + (hi == lo and 0.5 * (h - px(6) - nh) or 0)
              ),
            max(px(1), min(w - nx, floor(n[2] / beats * w) - 1)),
            nh,
            c
          )
        end
      else
        local most = 0.02
        for i = 1, #p.hi do
          most = max(most, p.hi[i], -p.lo[i])
        end
        local g, n = (h / 2 - px(2)) / most, #p.hi
        for x = 0, w - 1 do
          local a, b = 0, 0
          for i = floor(x * n / w) + 1, max(floor(x * n / w) + 1, floor((x + 1) * n / w)) do
            a, b = max(a, p.hi[i] or 0), min(b, p.lo[i] or 0)
          end
          local y1, y2 = floor(mid - a * g + 0.5), floor(mid - b * g + 0.5)
          if y2 <= y1 then
            y1, y2 = floor(mid), floor(mid) + 1
          end
          U.rect(x, top + y1, 1, y2 - y1, c)
        end
      end
    end
    gfx.dest = dest
    return true
  end
  local shown_at = -1 -- where the line stands, in pixels
  -- where the picture stands in the panel: x, y, width, height, sound
  local box
  local function paint_wave()
    local x, by, ww, bh, e = table.unpack(box)
    local play = B.playing() == e
    U.rect(x, by, ww, bh, C.b_foot)
    U.box(x, by, ww, bh, px(5), C[e.midi and "lo_midi" or "lo_audio"])
    if not wave_picture(e, ww, bh) then
      return
    end
    -- the round corners stay free
    local at = play and floor(B.position() * ww) or ww
    local in_, up = px(2), px(1)
    gfx.a, gfx.mode = 1, 0
    if at > in_ then
      gfx.blit(
        WAVE,
        1,
        0,
        in_,
        up,
        min(at, ww - in_) - in_,
        bh - 2 * up,
        x + in_,
        by + up,
        min(at, ww - in_) - in_,
        bh - 2 * up
      )
    end
    if at < ww - in_ then
      local from = max(in_, at)
      gfx.blit(
        WAVE,
        1,
        0,
        from,
        bh + up,
        ww - in_ - from,
        bh - 2 * up,
        x + from,
        by + up,
        ww - in_ - from,
        bh - 2 * up
      )
    end
    if play then
      shown_at = at
      U.rect(x + max(in_, min(at, ww - in_ - px(1))), by, max(1, px(1)), bh, C.lo_line)
    end
  end
  function draw_player(x0, y)
    local h, w = px(47), U.w - x0
    U.rect(x0, y, w, h, C.b_foot)
    if not DARK then
      line(x0, y, w)
    end
    local e, play = in_player(), B.playing()
    local by, bh = y + px(6), px(19)
    local a = button(
      "preview",
      x0 + px(8),
      y + px(6),
      px(BW),
      play and "lo_stop" or "lo_play",
      nil,
      play and "Stop" or "Play. The loop is not in the project yet",
      not e and "off" or nil
    )
    if a.press then
      M.held = nil
      if play then
        silence()
      else
        hear(e)
      end
    end
    local x = x0 + px(8 + BW + 7)
    local ww = x0 + w - px(8) - x
    box = nil
    if not e then
      U.box(x, by, ww, bh, px(5), C.b_dead)
      U.text("Choose a loop to listen to it", x + px(6), by, ww - px(12), bh, 10, C.b_small, "c")
      return h
    end
    local m = U.hit("wave", x, by, ww, bh, "Click: play from here")
    if m.press then
      M.held = nil
      hear(e, nil, max(0, min(0.999, (M.x - x) / ww)))
    end
    box = { x, by, ww, bh, e }
    paint_wave()
    local tx, room, ty, th = x, ww, y + px(27), px(15)
    for i, s in ipairs(B.facts(e)) do
      if i > 1 then
        tx = tx + px(4) + U.bold("·", tx + px(4), ty, room, th, 10, C.title) + px(4)
      end
      if i == #B.facts(e) and e.key then
        U.icon("lo_chord", tx, ty, px(4), th, 0.85)
        tx = tx + px(5)
      end
      tx = tx + U.bold(s, tx, ty, x + ww - tx, th, 10, C.title)
    end
    local note_ = B.opt.tempo
        and e.loop
        and e.tempo
        and not e.midi
        and math.abs(e.tempo - project_tempo()) >= 0.05
        and ("plays at %g"):format(project_tempo())
      or nil
    if note_ and x + ww - tx > U.width(note_, 9) + px(10) then
      U.text(note_, tx, ty, x + ww - tx, th, 9, C.b_small, "r")
    end
    return h
  end
  local function set_loudness(v)
    loudness = max(0, min(1, v))
    B.set_volume(loudness * loudness)
    U.dirty = true
  end
  local function volume_slider(x, y, w, h)
    local kw, kh = px(16), px(12)
    local room = w - kw
    local a = U.hit(
      "volume",
      x,
      y,
      w,
      h,
      loudness > 0 and ("Preview Volume: %.1f dB"):format(20 * math.log(loudness * loudness, 10))
        or "Preview Volume: off"
    )
    if a.held then
      set_loudness((M.x - x - kw / 2) / room)
    end
    if a.wheel then
      set_loudness(loudness + (a.wheel > 0 and 0.05 or -0.05))
      setting("loops_volume", ("%.3f"):format(loudness))
      M.wheel = 0
    end
    if a.release then
      setting("loops_volume", ("%.3f"):format(loudness))
    end
    local gy, gh, kx = y + (h - px(4)) // 2, px(4), x + floor(room * loudness + 0.5)
    U.box(x, gy, w, gh, px(2), C.lo_groove)
    U.box(x, gy, kx - x + kw // 2, gh, px(2), C.lo_slider)
    U.box(kx, y + (h - kh) // 2, kw, kh, px(6), a.held and { 255, 255, 255 } or { 238, 238, 238 })
  end
  function volume_button(x, y)
    local a = button(
      "loudness",
      x,
      y,
      px(BW),
      "lo_loud",
      nil,
      "Preview Volume",
      U.pop and U.pop.volume or nil
    )
    if not a.press then
      return
    end
    M.held = nil
    if U.closed then
      return
    end
    local w, h = min(px(208), U.w - px(8)), px(54)
    U.keep = true
    U.popup(x + px(BW) // 2 - w // 2, y - h - px(5), w, h, function(px_, py_, pw)
      U.box(px_, py_, pw, h, px(7), C.b_card)
      U.bold("Preview Volume", px_ + px(24), py_ + px(9), pw - px(40), px(17), 11, C.title)
      U.icon("lo_quiet", px_ + px(9), py_ + px(30), px(9), px(14), 0.6)
      U.icon("lo_loud", px_ + pw - px(24), py_ + px(30), px(16), px(14), 0.6)
      volume_slider(px_ + px(22), py_ + px(28), pw - px(50), px(18))
    end)
    U.pop.volume = true
  end
  function draw_loops_foot(y) -- classic: options, how many, volume
    local by = y + px(8)
    local a = button("more", px(8), by, px(33), nil, nil, "Options")
    U.icon("b_options", px(14), by, px(12), px(BH), 0.87)
    U.icon("b_chev", px(29), by, px(8), px(BH), 0.6)
    if a.press then
      M.held = nil
      more_menu(px(8), by + px(BH))
    end
    local busy = B.version == 0 and B.scanning()
    local vw = min(px(90), max(px(50), U.w - px(200)))
    local vx = U.w - px(24) - vw
    U.icon("lo_quiet", vx - px(12), by, px(9), px(BH), 0.7)
    U.icon("lo_loud", vx + vw + px(3), by, px(16), px(BH), 0.7)
    volume_slider(vx, by, vw, px(BH))
    U.text(
      busy and count_text(busy) .. " files"
        or count_text(#items) .. (#items == 1 and " item" or " items"),
      px(49),
      by,
      vx - px(14 + 49),
      px(BH),
      11,
      C.b_path,
      "c"
    )
  end
  function draw_no_loops(x0, y, w, bottom) -- nothing there yet: how to get some
    local t = B.version == 0 and { "Looking for loops …" }
      or what ~= "" and #B.list > 0 and {
        what == "loops" and "No loops here, only one-shots." or "No one-shots here, only loops.",
      }
      or {
        "No loops yet",
        "Put your loops into the folder Loops in your home folder, or add the folder where they are.",
      }
    local ty = y + px(18)
    for i, s in ipairs(t) do
      for _, l in ipairs(U.wrap(s, 11, w - px(40), 6)) do
        if ty + px(16) < bottom then
          (i == 1 and #t > 1 and U.bold or U.text)(
            l,
            x0 + px(20),
            ty,
            w - px(40),
            px(16),
            11,
            i == 1 and #t > 1 and C.title or C.b_hint,
            "c"
          )
        end
        ty = ty + px(16)
      end
      ty = ty + px(4)
    end
    if #t > 1 and ty + px(30) < bottom then
      local bw = U.width("Add Location…", 11) + px(24)
      if
        button(
          "add_loops",
          x0 + (w - bw) // 2,
          ty + px(6),
          bw,
          nil,
          "Add Location…",
          "A folder with loops on this computer"
        ).click
      then
        add_folder()
      end
    end
  end
  -- the line goes on: only the picture is painted anew into the page, not the whole panel. Something
  -- lies over it: all of it
  function player_moved()
    if box and floor(B.position() * box[3]) == shown_at then
      return
    end
    if not box or box[5] ~= B.playing() or U.pop or U.said() or U.dirty then
      U.dirty = true
      return
    end
    -- 2: PAGE in reapertino_ui.lua
    gfx.dest = 2
    paint_wave()
    gfx.dest, gfx.a, gfx.mode = -1, 1, 0
    gfx.blit(2, 1, 0, 0, 0, U.w, U.h, 0, 0, U.w, U.h)
  end
end
-- dark13: the name of the panel, Link to Selection, Replace Mode
local function draw_title()
  local h, y, x = px(32), px(6), U.w - px(8 + BW)
  U.rect(0, 0, U.w, h, C.b_head)
  line(0, h - 1, U.w)
  if
    button(
      "replace",
      x,
      y,
      px(BW),
      "b_replace",
      nil,
      "Replace Mode: a click on a sound loads it onto the selected track. Off: a click only chooses it, a double click makes a new track",
      replace
    ).press
  then
    replace = toggle("replace", not replace)
  end
  x = x - px(BW + 6)
  if
    button(
      "link",
      x,
      y,
      px(BW),
      "b_link",
      nil,
      "Link to Selection: the browser follows the selected track",
      link
    ).press
  then
    link = toggle("link", not link)
    if link then
      follow()
      show_current(true)
    end
  end
  local tw = U.width("Browser", 11)
  local tx = max(px(8), min((U.w - tw) // 2, x - tw - px(8)))
  U.bold("Browser", tx, 0, x - tx, h - 1, 11, C.title)
  return h
end
-- the drawing in the track colour, only the sound wave stands on a tile, as in the track list
local function icon_of_track(x, y, big, back)
  local n = floor(r.GetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR"))
  local c = n & 0x1000000 ~= 0 and { r.ColorFromNative(n & 0xFFFFFF) } or nil
  local k = track == r.GetMasterTrack(0) and "wave" or symbol(track)
  if big then
    U.tinted("h_" .. k, x, y, U.track_ink(c or { 128, 134, 140 }), back)
  elseif k == "wave" then
    local w, h = U.size("s_wave")
    U.box(x, y, w, h, px(4), c or U.track_ink({ 128, 134, 140 }))
    U.image("s_wave", x, y)
  else
    U.tinted("g_" .. k, x, y, U.track_ink(c or { 128, 134, 140 }), back)
  end
end
local function sound_text()
  return wanted and wanted.ready and "Loading " .. wanted.e.name .. " …"
    or cur.name
    or cur.setting
    or track == r.GetMasterTrack(0) and "Audio effects only"
    or S.place(track) < 0 and "No instrument"
    or P.slot_name(track, S.place(track))
end
-- a click on the track opens the window of its instrument
local function open_instrument(x, y, w, h)
  local i = alive(track) and track ~= r.GetMasterTrack(0) and S.place(track) or -1
  if i < 0 then
    return false
  end
  local a = U.hit("header", x, y, w, h, "Click: open the window of " .. P.slot_name(track, i))
  if a.click then
    r.TrackFX_Show(track, i, r.TrackFX_GetFloatingWindow(track, i) and 2 or 3)
  end
  return a.over
end
-- dark13: where Logic shows what is being played: the track, its sound, Revert, Save
local function draw_track(x0, y)
  local h, w = px(46), U.w - x0
  U.rect(x0, y, w, h, C.b_foot)
  local iw, ih = U.size("g_piano")
  local x = x0 + px(8)
  if not alive(track) then
    U.text("No Track Selected", x, y, w - px(16), h, 11, C.b_path)
    return h
  end
  local bx, by = U.w - px(8 + BW), y + (h - px(BH)) // 2
  local over = open_instrument(x0, y, bx - px(BW + 12) - x0, h)
  icon_of_track(x, y + (h - ih) // 2, false, C.b_foot)
  if
    button(
      "save",
      bx,
      by,
      px(BW),
      "b_save",
      nil,
      "Save all plug-ins of this track as a channel strip setting",
      not can_save() and "off"
    ).click
  then
    save_setting()
  end
  bx = bx - px(BW + 6)
  local e = can_revert()
  if
    button(
      "revert",
      bx,
      by,
      px(BW),
      "b_revert",
      nil,
      e and "Load " .. e.name .. " again, without your changes"
        or "Load the sound again, without your changes",
      not e and "off"
    ).click
  then
    revert()
  end
  local tx = x + iw + px(8)
  local room = bx - px(8) - tx
  U.bold(track_name(track), tx, y + px(6), room, px(17), 11, C.title)
  U.text(sound_text(), tx, y + px(23), room, px(16), 10, over and C.b_text or C.b_path)
  return h
end
-- classic: "Library", what is shown, the large track icon, its sound. Loops need no track
local function draw_big()
  local loops = page == "loops"
  local n = U.w
  local small = U.h < px(520)
  local h = px(loops and 29 or small and 58 or 146)
  U.rect(0, 0, n, h, C.b_head)
  local a_text = page == "loc" and short(place_dir)
    or page == "fx" and "Audio Effects"
    or page == "all" and "Everything"
    or loops and "Loops"
    or F.plug
    or "All Sounds"
  local gap, lw = px(10), U.width("Library", 12)
  local tw = min(U.width(a_text, 12), n - lw - gap - px(40))
  local x, y, bh = (n - lw - gap - tw - px(13)) // 2, px(5), px(20)
  U.bold("Library", x, y, lw + px(2), bh, 12, C.b_path)
  x = x + lw + gap
  local a = U.hit("view", x - px(4), y, tw + px(24), bh, "Which sounds are shown")
  U.text(a_text, x, y, tw, bh, 12, a.over and C.text or C.title)
  U.icon("updown", x + tw + px(4), y, px(10), bh, 0.85)
  if a.press then
    M.held = nil
    local names, c = plug_ins()
    local m = {
      {
        "All Sounds",
        function()
          F.plug = nil
          show_view("sounds")
          U.dirty = true
        end,
        on = page == "sounds" and not F.plug,
      },
      {
        "Audio Effects",
        function()
          show_view("fx")
        end,
        on = page == "fx",
      },
      {
        "Loops",
        function()
          show_view("loops")
        end,
        on = loops,
      },
      {
        "Everything",
        function()
          show_view("all")
        end,
        on = page == "all",
      },
      { "-" },
    }
    for _, k in ipairs(names) do
      m[#m + 1] = {
        ("%s (%s)"):format(k, count_text(c[k])),
        function()
          show_view("sounds")
          F.plug = k
          flat_pos = 0
          U.dirty = true
        end,
        on = F.plug == k,
      }
    end
    m[#m + 1] = { "-" }
    for _, d in ipairs(S.folders()) do
      m[#m + 1] = {
        short(d),
        function()
          show_view("loc", d)
        end,
        on = page == "loc" and place_dir == d,
      }
    end
    m[#m + 1] = { "-" }
    m[#m + 1] = media_explorer()
    U.menu(m, x - px(4), y + bh)
  end
  if loops then
    line(0, h - 1, n)
    return h
  end
  if not alive(track) then
    U.text("No Track Selected", 0, small and px(30) or px(60), n, px(20), 12, C.b_path, "c")
    return h
  end
  open_instrument(0, px(28), n, h - px(28))
  local ty = px(28)
  if not small then
    local iw = U.size("h_piano")
    icon_of_track((n - iw) // 2, px(33), true, C.b_head)
    ty = px(103)
  end
  if small then
    U.text(
      track_name(track) .. ": " .. sound_text(),
      px(8),
      ty,
      n - px(16),
      px(20),
      12,
      C.b_path,
      "c"
    )
  else
    U.text(track_name(track), px(8), ty, n - px(16), px(18), 12, C.title, "c")
    U.text(sound_text(), px(8), ty + px(18), n - px(16), px(17), 11, C.b_path, "c")
  end
  return h
end
local function draw_search(y)
  local h = px(DARK and 33 or 30)
  U.rect(0, y, U.w, h, C.b_head)
  line(0, y + h - 1, U.w)
  local x, by, bh = px(8), y + px(6), px(20)
  local w = U.w - 2 * x - (DARK and px(BW + 6) or 0)
  if not DARK then
    by, bh = y + px(3), px(22)
  end
  local on = U.edit and U.edit.id == "search"
  U.box(x, by, w, bh, px(5), on and C.accent or C.b_edge, on and 0.7 or 1)
  local e = on and px(DARK and 1 or 2) or 1
  U.box(x + e, by + e, w - 2 * e, bh - 2 * e, px(5) - e, C.b_field)
  U.icon("b_lens", x + px(7), by, px(11), bh, 0.6)
  if not DARK then
    U.icon("b_chev", x + px(19), by, px(8), bh, 0.45)
  end
  local tx = x + px(DARK and 20 or 31)
  local tw = w - (tx - x) - px(20)
  local typing = U.typing("search", tx, by, tw, bh, 11, C.text)
  if not typing then
    U.text(
      query ~= "" and query
        or DARK and "Search"
        or page == "loops" and "Search Loops"
        or "Search Sounds",
      tx,
      by,
      tw,
      bh,
      11,
      query ~= "" and C.b_text or C.b_hint
    )
  end
  if query ~= "" then
    local a = U.hit("clear", x + w - px(20), by, px(20), bh, "Clear the search")
    U.icon("b_cross", x + w - px(18), by, px(14), bh, a.over and 1 or 0.62)
    if a.press then
      M.held = nil
      U.finish(true)
      search("")
      show_current(true)
    end
  end
  if not DARK then
    local a = U.hit(
      "lens",
      x,
      by,
      px(29),
      bh,
      "Filters: only one kind of sound, one plug-in, the favorites"
    )
    if a.press then
      M.held = nil
      if U.edit then
        U.finish(true)
      end
      filter_menu(x, by + bh)
    end
  end
  if not typing and U.hit("search", x, by, w - px(20), bh).press then
    M.held = nil
    type_search()
  end
  if DARK then
    filter_button(U.w - px(8 + BW), y + px(6))
  end
  return h
end
-- the views: {id, icon, name, on, what a click does, help}
local function views()
  local function v(p)
    return page == p, function()
      show_view(p)
    end
  end
  local o = {}
  local function add(id, icon, name, on, fn, tip)
    o[#o + 1] = { id, icon, name, on, fn, tip }
  end
  local on, fn = v("all")
  add("all", "b_grid", "All", on, fn, "All: sounds, loops, settings and effects in one list")
  on, fn = v("loops")
  add(
    "loops",
    "b_wave",
    "Loops & One-Shots",
    on,
    fn,
    "Loops and one-shots: listen to them in the tempo of the project, then drag them into the tracks"
  )
  on, fn = v("sounds")
  add(
    "sounds",
    "b_keys",
    "Instruments",
    on,
    fn,
    "Instruments: the sounds of your instruments and your settings"
  )
  on, fn = v("fx")
  add("fx", "b_knob", "Effects", on, fn, "Effects: audio and MIDI effects")
  return o
end
-- compact navigation: a row of buttons, the chosen one with its name
local function draw_nav(y)
  local h, by = px(33), y + px(7)
  U.rect(0, y, U.w, h, C.b_head)
  local l = views()
  local loc = page == "loc"
  local name = loc and short(place_dir)
  local free = U.w - px(16) - #l * px(BW + 6) - px(40)
  local x = px(8)
  for _, q in ipairs(l) do
    local w = px(BW)
    local lit = q[4]
    if lit and q[1] == "loops" and U.width(q[3], 11) + px(16) > free then
      q[3] = "Loops"
    end
    local lw = lit and U.width(q[3], 11) + px(16) or 0
    if lw > free then
      lw = 0
    end
    local a = button("nav_" .. q[1], x, by, w + lw, not (lw > 0) and q[2], nil, q[6], lit)
    if lw > 0 then
      U.icon(q[2], x + px(8), by, U.size(q[2]), px(BH), 0.95)
      U.text(q[3], x + px(27), by, lw, px(BH), 11, C.on_text)
    end
    if a.press then
      M.held = nil
      q[5]()
    end
    x = x + w + lw + px(6)
  end
  local lw = loc and max(0, min(free, U.width(name, 11) + px(5))) or 0
  if lw < px(24) then
    lw = 0
  end
  local a = button(
    "nav_loc",
    x,
    by,
    px(40) + lw,
    nil,
    nil,
    "My locations: your own folders with sounds",
    loc
  )
  U.icon("b_folder", x + px(8), by, px(12), px(BH), 0.87)
  if lw > 0 then
    U.text(name, x + px(26), by, lw - px(4), px(BH), 11, C.on_text)
  end
  U.icon("b_chev", x + lw + px(25), by, px(8), px(BH), 0.6)
  if a.press then
    M.held = nil
    places_menu(x, by + px(BH))
  end
  return h
end
local function side_width()
  if compact or not DARK then
    return 0
  end
  return U.w >= px(430) and px(160) or px(38)
end
-- the navigation as Logic shows it when nothing was changed: at the left, only its icons when the
-- panel is narrow
local function draw_side(y, w)
  U.rect(0, y, w, U.h - y, C.b_head)
  U.rect(w - 1, y, 1, U.h - y, C.b_line)
  local wide = w > px(60)
  local yy, bh = y + px(7), px(BH)
  local low = U.h - px(33)
  local function entry(id, icon, name, on, fn, tip, right)
    if yy + bh > low then
      return
    end
    local x, bw = px(6), w - px(12)
    local a = U.hit("nav_" .. id, x, yy - px(1), bw, bh + px(2), not wide and tip or nil)
    if on or a.over then
      U.box(x, yy, bw, bh, px(5), on and C.b_button or C.hover, on and 1 or 0.05)
    end
    if wide then
      U.icon(icon, px(13), yy, px(13), bh, 0.87)
      U.text(name, px(33), yy, w - px(42), bh, 11, C.b_text)
    else
      U.icon(icon, x, yy, bw, bh, 0.87)
    end
    if a.press then
      M.held = nil
      fn()
    elseif a.right and right then
      right()
    end
    yy = yy + px(21)
  end
  local function rule()
    if yy + px(8) < low then
      U.rect(px(6), yy + px(7), w - px(12), 1, C.b_thumb, 0.75)
    end
    yy = yy + px(15)
  end
  for i, q in ipairs(views()) do
    entry(table.unpack(q))
    if i == 1 then
      yy = yy + px(8)
    end
  end
  local l = S.folders()
  if #l > 0 then
    rule()
    if wide then
      U.bold("Locations", px(14), yy, w - px(20), bh, 10, C.b_small)
      yy = yy + px(20)
    end
    for _, d in ipairs(l) do
      entry(
        "loc" .. d,
        "b_folder",
        short(d),
        page == "loc" and place_dir == d,
        function()
          show_view("loc", d)
        end,
        d,
        function()
          local m = {}
          if r.CF_ShellExecute then
            m[1] = {
              "Show in File Manager",
              function()
                files_of(d)
              end,
            }
            m[2] = { "-" }
          end
          m[#m + 1] = {
            "Remove from the Library",
            function()
              remove_folder(d)
            end,
          }
          U.menu(m)
        end
      )
    end
  end
  if
    button(
      "add",
      px(6),
      low + px(7),
      px(BW),
      "b_plus",
      nil,
      "Add Location: a folder with your own sounds"
    ).click
  then
    add_folder()
  end
end
local function draw_foot(x0)
  local h = px(33)
  local y = U.h - h
  local w = U.w - x0
  U.rect(x0, y, w, h, C.b_foot)
  line(x0, y, w)
  if page == "loops" and not DARK then
    draw_loops_foot(y)
    return h
  end
  local busy = S.version == 0 and S.scanning()
  if DARK then
    local bx = U.w - px(8 + BW)
    local a = button("more", bx, y + px(7), px(BW), "b_dots", nil, "More")
    if a.press then
      M.held = nil
      more_menu(bx, y + px(7 + BH))
    end
    if player_shown() then
      bx = bx - px(BW + 6)
      volume_button(bx, y + px(7))
    end
    local x, room = x0 + px(8), bx - x0 - px(16)
    local busy = page == "loops" and B.version == 0 and B.scanning() or busy
    local n = flat() and #items or cols[#cols] and #cols[#cols] or 0
    local text = busy and count_text(busy) .. " files"
      or count_text(n) .. (n == 1 and " Item" or " Items")
    if flat() then
      local tw = U.text("Sorted by: ", x, y + px(3), room, px(15), 10, C.b_path) + px(3)
      U.bold(
        ({
          relevance = "Relevance",
          name = "Name",
          type = "Type",
          fav = "Favorites",
          tempo = "Tempo",
          bars = "Bars",
          key = "Key",
        })[page == "loops" and loop_sort or sort],
        x + tw,
        y + px(3),
        room - tw,
        px(15),
        10,
        C.title
      )
      U.text(text, x, y + px(17), room, px(12), 9, C.b_small)
    else
      U.text(text, x, y + 1, room, h - 1, 9, C.b_small)
    end
  else -- Logic 11: options, Revert, Delete, Save
    local by, g = y + px(8), px(7)
    local a = button("more", px(8), by, px(33), nil, nil, "Options")
    U.icon("b_options", px(14), by, px(12), px(BH), 0.87)
    U.icon("b_chev", px(29), by, px(8), px(BH), 0.6)
    if a.press then
      M.held = nil
      more_menu(px(8), by + px(BH))
    end
    local bw = min(px(60), (U.w - px(16 + 33) - 3 * g) // 3)
    local e, s = can_revert(), chosen()
    s = s and s.file and s
      or not s and cur.setting and (function()
        for _, q in ipairs(settings) do
          if q.file and q.name == cur.setting then
            return q
          end
        end
      end)()
      or nil
    if
      button(
        "revert",
        px(8 + 33) + g,
        by,
        bw,
        nil,
        "Revert",
        e and "Load " .. e.name .. " again, without your changes",
        not e and "off"
      ).click
    then
      revert()
    end
    if
      button(
        "delete",
        U.w - px(8) - 2 * bw - g,
        by,
        bw,
        nil,
        "Delete",
        s and "Delete the setting " .. s.name,
        not s and "off"
      ).click
    then
      delete_setting(s)
    end
    if
      button(
        "save",
        U.w - px(8) - bw,
        by,
        bw,
        nil,
        "Save…",
        "Save all plug-ins of this track as a channel strip setting",
        not can_save() and "off"
      ).click
    then
      save_setting()
    end
  end
  return h
end
-- the folders down to the chosen sound; a click goes back to one
local function draw_path(x0, y)
  local h, w = px(20), U.w - x0
  U.rect(x0, y, w, h, C.b_list)
  U.rect(x0, y, w, 1, DARK and C.b_track or C.b_line)
  local v = V[page]
  local l = {}
  for i, k in ipairs(v.path) do
    l[i] = { title_of(k), i }
  end
  local e = chosen()
  if e then
    l[#l + 1] = { e.name }
  end
  local sep = px(15)
  local from, need = 1, -sep
  for _, q in ipairs(l) do
    need = need + U.width(q[1], 11) + sep
  end
  while need > w - px(24) and from < #l do
    need = need - U.width(l[from][1], 11) - sep
    from = from + 1
  end
  local x = x0 + px(12)
  for i = from, #l do
    local q = l[i]
    local tw = min(U.width(q[1], 11), U.w - px(12) - x)
    local a = q[2] and U.hit("path_" .. i, x - px(3), y, tw + px(6), h) or {}
    U.text(q[1], x, y + 1, tw, h - 1, 11, a.over and C.text or C.b_path)
    x = x + tw
    if a.press then
      M.held = nil
      U.keep = true
      local p = {}
      for j = 1, q[2] do
        p[j] = v.path[j]
      end
      go(p, q[2])
    end
    if i < #l then
      U.icon("b_more", x, y + 1, sep, h - 1, 0.5)
      x = x + sep
    end
  end
  return h
end
local function draw_columns(x0, y, h)
  local v, w = V[page], U.w - x0
  local many = max(2, w // px(146))
  local n = #cols
  -- a folder was opened: its content is shown
  if v.depth ~= n or v.many ~= many then
    v.first, v.depth, v.many = max(0, n - many), n, many
  end
  -- the bar below the columns: moves by whole columns
  local bh = px(10)
  local by = y + h - bh - px(1)
  local ch = h - bh - px(2)
  U.rect(x0, y, w, h, C.b_list)
  if M.hwheel ~= 0 and U.inside(x0, y, w, h) then
    v.first = v.first + (M.hwheel > 0 and 1 or -1)
    M.hwheel = 0
    U.dirty = true
  end
  v.first = max(0, min(n - many, v.first))
  local tx, tw = x0 + px(4), w - px(8)
  local bw, bx, a
  if n > many then
    bw = floor(tw * many / n)
    bx = tx + floor((tw - bw) * v.first / (n - many) + 0.5)
    a = U.hit("bar_h", tx, by, tw, bh)
    if a.press then
      grip = { id = "h", pos = v.first }
    elseif a.held and grip and grip.id == "h" then
      v.first = max(0, min(n - many, floor(grip.pos + a.dx / max(1, tw - bw) * (n - many) + 0.5)))
    end
  end
  local x = x0
  for i = 1, many do
    local cw = many == 2 and (i == 1 and floor(w * share) or w - floor(w * share))
      or i == many and x0 + w - x
      or w // many
    local c = v.first + i
    local edge = x + cw - px(BAR)
    -- the grip at the lower end of the bar changes the width
    if i == 1 and many == 2 then
      local a = U.hit(
        "divider",
        edge,
        y + ch - px(18),
        px(BAR),
        px(18),
        "Drag to change the width of the columns"
      )
      if a.over or a.held then
        gfx.setcursor(32644)
      end
      if a.press then
        grip = { id = "w", pos = share }
      elseif a.held and grip and grip.id == "w" then
        share = max(0.3, min(0.7, grip.pos + a.dx / max(1, w)))
        U.dirty = true
      end
      if a.release then
        setting("split", ("%.3f"):format(share))
      end
    end
    U.clip(x, y, cw, ch)
    draw_column(c, x, y, cw, ch)
    U.clip()
    if i > 1 then
      U.rect(x - 1, y, 1, ch, C.b_list)
    end
    x = x + cw
  end
  -- the last row may reach below the columns: the bar is painted over it
  U.rect(x0, y + ch, w, h - ch, C.b_list)
  if DARK then
    U.box(tx, by, tw, bh - 1, bh // 2, C.b_track)
  else
    U.rect(x0, by, w, bh + px(2), C.b_track)
    line(x0, by, w)
  end
  if a then
    U.box(
      bx,
      by + (bh - 1 - px(5)) // 2,
      bw,
      px(5),
      px(2.5),
      a.held and C.b_path or a.over and C.b_mark or C.b_thumb
    )
  end
end
local function draw()
  -- a click elsewhere gives the keyboard back
  U.keep = U.keep and not M.pressed or U.pop and true or nil
  gfx.setcursor(0)
  if carried then
    carried.show()
  end
  U.closed = nil
  local p = U.pop
  if
    p
    and M.pressed
    and not (M.x >= p.x and M.x < p.x + p.w and M.y >= p.y and M.y < p.y + p.h)
  then
    U.pop, U.closed, U.dirty = nil, true, true
    local on = M.y >= px(38) and M.y < px(58) and M.x >= U.w - px(8 + BW)
    if not on then
      M.taken = true
    end
  end
  lists()
  local y = DARK and draw_title() or draw_big()
  y = y + draw_search(y)
  local x0 = side_width()
  if x0 > 0 then
    draw_side(y, x0)
  elseif DARK then
    y = y + draw_nav(y)
  end
  lists() -- a button may have changed what is shown
  -- a very low window: the list first
  local w = U.w - x0
  y = y + draw_chips(x0, y, w)
  if page == "loops" then
    local room = U.h - px(33) - 2 * px(ROW)
    if y + px(33) <= room then
      y = y + draw_words(x0, y, w)
    end
    if tabled and y + px(22) <= room then
      y = y + draw_table_head(x0, y, w)
    end
  end
  local one = flat()
  local foot = px(33)
  local strip = (DARK or player_shown()) and px(47) or 0
  local path = one and 0 or px(20)
  -- a very low window: the list first
  if U.h - foot - strip - path - y < 2 * px(ROW) then
    strip, path = 0, 0
  end
  local bottom = U.h - foot - strip - path
  U.note_hit(U.h - foot - strip) -- before everything that a message may cover
  if bottom - y >= px(ROW) then
    if one then
      U.clip(x0, y, w, bottom - y)
      draw_flat(x0, y, w, bottom - y)
      U.clip()
    else
      draw_columns(x0, y, bottom - y)
    end
    local n = one and #items or #(cols[#cols] or {})
    if n == 0 and page == "loops" and not (searching() or filtered()) then
      draw_no_loops(x0, y, w, bottom)
    elseif n == 0 then
      local k = V[page].path[1]
      local cx, cw = x0, w
      if not one then
        cx = x0 + floor(w * share)
        cw = w - floor(w * share) - px(BAR)
      end
      local t = S.version == 0 and page ~= "fx" and "Looking for sounds …"
        or (searching() or filtered()) and (searching() and 'Nothing found for "' .. query .. '"' or "Nothing found with these filters")
        or k == "set" and not one and "Save keeps all plug-ins of a track here, to load them on another."
        or page == "loc" and "No sounds in this folder."
        or "No sounds found. More, Add Location brings in your own folders."
      for i, l in ipairs(U.wrap(t, 11, cw - px(24), 6)) do
        U.text(
          l,
          cx + px(12),
          y + px(14) + (i - 1) * px(16),
          cw - px(24),
          px(16),
          11,
          C.b_hint,
          "c"
        )
      end
    end
  end
  U.rect(x0, max(y, bottom), w, U.h, C.b_foot)
  if path > 0 then
    draw_path(x0, bottom)
  end
  if strip > 0 then
    if player_shown() then
      draw_player(x0, U.h - foot - strip)
    else
      draw_track(x0, U.h - foot - strip)
    end
  end
  draw_foot(x0)
  U.note_draw()
end

-- work in the background: the search for sounds, the sound that is wanted, what the track plays
-- --------------------------------------------
local version, state, look = -1, nil, nil
local regain = 0 -- until then the panel takes the keyboard back
local saved = r.GetExtState("ReaPertinoLive", "SettingSaved")
local step_loops
do
  -- carrying a loop into the tracks. A panel cannot start a drag of the system, so the panel looks
  -- where the mouse is until the button goes up. The picture of the region is
  -- the mouse pointer itself: it stands where the region will be, also over the windows of REAPER,
  -- with the track and the bar below it
  local ARROW = {
    "X",
    "XX",
    "X.X",
    "X..X",
    "X...X",
    "X....X",
    "X.....X",
    "X......X",
    "X.......X",
    "X........X",
    "X.....XXXXX",
    "X..X..X",
    "X.X X..X",
    "XX  X..X",
    "X    X..X",
    "     X..X",
    "      XX",
  }
  local CUR, PIC = r.GetResourcePath() .. "/Cursors", 8 -- folder of pointers, gfx picture
  local WIDE, TIP = 248, 52 -- width of the pointer, where its tip is
  -- the picture as rows of blue, green, red, how solid
  local function pixels(w, h, solid)
    local rows = {}
    for y = 0, h - 1 do
      local o = {}
      for x = 0, w - 1 do
        gfx.x, gfx.y = x, y
        local q, g, z = gfx.getpixel()
        local v = (x == 0 or x == w - 1) and (y == 0 or y == h - 1) and 0 or solid
        o[#o + 1] = string.char(floor(z * 255 + 0.5), floor(g * 255 + 0.5), floor(q * 255 + 0.5), v)
      end
      rows[y] = table.concat(o)
    end
    return rows
  end
  local function canvas(w, h)
    gfx.dest = PIC
    gfx.setimgdim(PIC, -1, -1)
    gfx.setimgdim(PIC, w, h)
  end
  local function carry_picture(d)
    local e = d.e
    local _, len = B.fit(e, B.playhead())
    local H = min(px(34), 60)
    local w = max(px(24), min(146, floor(len * r.GetHZoomLevel() + 0.5)))
    d.w, d.h, d.files, d.labels = w, H, {}, {}
    local dest = gfx.dest
    canvas(w, H)
    local c = e.midi and { 58, 166, 85 } or { 52, 120, 212 }
    local function tone(v)
      return { max(0, min(255, c[1] + v)), max(0, min(255, c[2] + v)), max(0, min(255, c[3] + v)) }
    end
    U.rect(0, 0, w, H, tone(-50))
    U.rect(1, 1, w - 2, H - 2, c)
    U.rect(1, 1, w - 2, px(13), tone(-24))
    U.text(e.name, px(4), 0, w - px(6), px(14), 10, { 255, 255, 255 })
    local p, top, h = B.wave(e), px(15), H - px(17)
    if p and p.hi then
      local most = 0.02
      for i = 1, #p.hi do
        most = max(most, p.hi[i], -p.lo[i])
      end
      for x = 2, w - 3 do
        local i = floor(x * #p.hi / w) + 1
        local y1, y2 =
          floor(top + h / 2 * (1 - p.hi[i] / most)), floor(top + h / 2 * (1 - p.lo[i] / most))
        U.rect(x, y1, 1, max(1, y2 - y1), { 255, 255, 255 }, 0.85)
      end
    elseif p and p.notes then
      local lo, hi = 127, 0
      for _, n in ipairs(p.notes) do
        lo, hi = min(lo, n[3]), max(hi, n[3])
      end
      for _, n in ipairs(p.notes) do
        local x = 1 + floor(n[1] / max(1, p.beats) * (w - 2))
        U.rect(
          x,
          top + floor((h - px(2)) * (hi - n[3]) / max(1, hi - lo)),
          max(2, min(w - 1 - x, floor(n[2] / max(1, p.beats) * (w - 2)))),
          px(1),
          { 255, 255, 255 },
          0.9
        )
      end
    end
    d.rows = pixels(w, H, 232)
    gfx.dest = dest
    r.RecursiveCreateDirectory(CUR, 0)
  end
  local function label(d, text, bad) -- {rows, width, height}
    local l = d.labels[text]
    if l then
      return l
    end
    local lines = U.wrap(text, 10, WIDE - TIP - px(16), 2)
    local w = 0
    for _, q in ipairs(lines) do
      w = max(w, U.width(q, 10))
    end
    w = min(WIDE - TIP - 4, w + px(12))
    local h = #lines * px(13) + px(5)
    local dest = gfx.dest
    canvas(w, h)
    U.rect(0, 0, w, h, { 0, 0, 0 })
    U.rect(1, 1, w - 2, h - 2, bad and { 92, 30, 28 } or { 44, 45, 47 })
    for i, q in ipairs(lines) do
      U.text(q, px(6), px(2) + (i - 1) * px(13), w - px(8), px(13), 10, { 240, 240, 240 })
    end
    l = { pixels(w, h, 255), w, h }
    gfx.dest = dest
    d.labels[text] = l
    return l
  end
  -- the pointer with the region beginning at x (from the tip of the arrow; nil: no region) and a text below it
  local function pointer(d, x, text, bad)
    local id = tostring(x) .. text
    local name = d.files[id]
    if name then
      return name
    end
    local none, out = "\0\0\0\0", {}
    local l = text ~= "" and label(d, text, bad) or nil
    local below = (x and d.h or 20) + 8
    local H = 8 + d.h + px(5 + 26)
    local function lay(s, at, part)
      at = max(0, at)
      part = part:sub(1, 4 * (WIDE - at))
      return s:sub(1, 4 * at) .. part .. s:sub(4 * at + #part + 1)
    end
    for y = 0, H - 1 do
      local s = none:rep(WIDE)
      if x and d.rows[y - 2] then
        s = lay(s, TIP + x, d.rows[y - 2])
      end
      if l and l[1][y - below] then
        s = lay(s, TIP + (x and max(0, x) or 12), l[1][y - below])
      end
      local a = ARROW[y - 3]
      if a then
        local o = {}
        for i = 1, #a do
          local ch, p = a:sub(i, i), 4 * (TIP + i - 1)
          o[i] = ch == "X" and "\0\0\0\255"
            or ch == "." and "\255\255\255\255"
            or s:sub(p + 1, p + 4)
        end
        s = lay(s, TIP, table.concat(o))
      end
      out[H - y] = s
    end
    d.count = (d.count or 0) + 1
    name = ("reapertino_loop_%d_%d"):format(floor(d.since * 1000) % 1000000000, d.count)
    local bmp = string.pack("<I4i4i4I2I2I4I4i4i4I4I4", 40, WIDE, 2 * H, 1, 32, 0, 0, 0, 0, 0, 0)
      .. table.concat(out)
      .. ("\0"):rep((WIDE + 31) // 32 * 4 * H)
    local f = io.open(CUR .. "/" .. name .. ".cur", "wb")
    if not f then
      return
    end
    f:write(
      string.pack("<I2I2I2BBBBI2I2I4I4", 0, 2, 1, WIDE & 255, H & 255, 0, 0, TIP, 4, #bmp, 22),
      bmp
    )
    f:close()
    d.files[id] = name
    return name
  end
  -- the folder only goes when it is empty
  local function clear_pointers(d)
    for _, n in pairs(d.files or {}) do
      os.remove(CUR .. "/" .. n .. ".cur")
    end
    os.remove(CUR)
  end
  r.atexit(function()
    if carried then
      clear_pointers(carried)
    end
  end)
  local function arrange_window() -- left, top, right, bottom, or nothing without SWS
    local w = r.BR_Win32_FindWindowEx
      and r.BR_Win32_FindWindowEx(
        r.BR_Win32_HwndToString(r.GetMainHwnd()),
        "0",
        "REAPERTrackListWindow",
        "",
        true,
        false
      )
    if w then
      local ok, a, b, c, d = r.BR_Win32_GetWindowRect(w)
      if ok then
        return a, min(b, d), c - 18, max(b, d) - 18, w
      end
    end
  end
  -- what is under the mouse: {t, pos, x (pixels from the mouse to the place it snaps to), text, why}, or nil
  local function aim(d)
    if M.x >= 0 and M.y >= 0 and M.x < U.w and M.y < U.h then
      return
    end
    local mx, my = r.GetMousePosition()
    local t, info = r.GetThingFromPoint(mx, my)
    info = info or ""
    local o = { t = t }
    if t and info:match("^tcp") then
      o.pos = B.here()
    elseif t and (info:match("^arrange") or info:match("^env")) or not t and info == "" then
      -- another window may lie over it
      if not t then
        local x1, y1, x2, y2, w = arrange_window()
        if
          not x1
          or mx < x1
          or mx >= x2
          or my < y1
          or my >= y2
          or r.BR_Win32_WindowFromPoint(mx, my) ~= w
        then
          return
        end
      end
      local a = r.GetSet_ArrangeView2(0, false, mx, mx + 1, 0, 0)
      o.pos = max(0, a)
      if r.GetToggleCommandState(1157) == 1 then
        o.pos = max(0, r.SnapToGrid(0, o.pos))
      end
      o.x = floor((o.pos - a) * r.GetHZoomLevel() + 0.5)
    else
      return
    end
    if t then
      if d.no[t] == nil then
        d.no[t] = B.why_not(t, d.e) or false
      end
      o.why = d.no[t] or nil
    end
    o.text = o.why or where_text(t, o.pos)
    return o
  end
  -- the keyboard goes to the tracks then: Delete removes the new region
  local dropped
  local function carry() -- each time round while a loop is carried
    local d = carried
    if not d then
      return
    end
    if not d.since then
      d.since, d.no = r.time_precise(), {}
      carry_picture(d)
      d.show = function()
        gfx.setcursor(32512, d.name)
      end
    end
    local o = not d.off and aim(d) or nil
    if d.off or not M.down then
      carried, U.dirty = nil, true
      gfx.setcursor(0)
      clear_pointers(d)
      if o and not d.off then
        if o.why then
          silence()
          say(o.why, true)
        elseif drop_loop(d.e, o.t, o.pos) then
          U.keep = nil
          dropped = true
        end
      else
        silence()
      end
      return
    end
    local x = nil
    if o and not o.why then
      x = o.x or 10
      if x < -TIP or x > 120 then
        x = 0
      end
    elseif not o then
      x = 10
    end
    d.name = pointer(d, x, o and o.text or "", o and o.why)
    d.show()
  end
  local loops_shown, lamp_on = -1, nil
  local LAMP = r.NamedCommandLookup("_RSREAPERTINO_LOOPS")
  local function lamp(v)
    if v ~= lamp_on and LAMP ~= 0 then
      lamp_on = v
      r.SetToggleCommandState(0, LAMP, v)
      r.RefreshToolbar2(0, LAMP)
    end
  end
  r.atexit(function()
    lamp(0)
  end)
  function step_loops(now)
    -- the key O
    if r.GetExtState("ReaPertinoLive", "LibraryLoops") ~= "" then
      r.DeleteExtState("ReaPertinoLive", "LibraryLoops", false)
      if U.edit then
        U.finish(true)
      end
      if page ~= "loops" then
        show_view("loops")
      end
      U.focus()
      U.keep = true
      U.dirty = true
    end
    lamp(page == "loops" and not U.covered and 1 or 0)
    if dropped then
      dropped = nil
      r.SetCursorContext(1, nil)
    end
    if not searched and (page == "loops" or page == "all" or page == "loc") then
      look_for_loops()
    end
    if searched and B.step(0.008) and B.version == 0 then
      U.dirty = true
    end
    if B.fault then
      say("The search for loops failed: " .. B.fault:match("^[^\n]*"), true)
      B.fault = nil
    end
    if B.version ~= loops_shown then
      loops_shown = B.version
      U.dirty = true
    end
    carry()
    if soon and now >= soon.at then
      hear(soon.e)
    end
    if B.watch() then
      U.dirty = true
    elseif B.playing() and player_shown() then
      player_moved()
    end
    -- another view, another panel
    if (B.playing() or soon) and (U.covered or not player_shown()) then
      silence()
    end
    if B.build(0.01) then
      U.dirty = true
    end
    B.finish_peaks(0.01)
    save_loops()
  end
end
local function step()
  local now = r.time_precise()
  step_loops(now)
  S.step(0.008)
  if S.fault then
    say("The search for sounds failed: " .. S.fault:match("^[^\n]*"), true)
    S.fault = nil
  end
  if S.version ~= version then
    version = S.version
    show_current(cur.id ~= nil and V.sounds.key == nil or version == 1)
    U.dirty = true
  end
  -- the window of another instrument opened with the sound
  if now < regain then
    if U.keep then
      U.grab()
    end
  end
  local new = r.GetExtState("ReaPertinoLive", "LibrarySounds")
  if new ~= "" then
    r.DeleteExtState("ReaPertinoLive", "LibrarySounds", false)
    show_sounds(new)
  end
  -- Command-F
  if r.GetExtState("ReaPertinoLive", "LibrarySearch") ~= "" then
    r.DeleteExtState("ReaPertinoLive", "LibrarySearch", false)
    U.focus()
    type_search()
    U.dirty = true
  end
  if r.GetExtState("ReaPertinoLive", "SettingSaved") ~= saved then
    saved = r.GetExtState("ReaPertinoLive", "SettingSaved")
    read_settings()
    changes = changes + 1
    U.dirty = true
  end
  if wanted and now >= wanted.at then
    -- first show what is coming, then load: a large piano takes a second
    if not wanted.ready then
      wanted.ready = true
      U.dirty = true
    else
      local w = wanted
      wanted = nil
      if alive(w.t) then
        local had = U.focused
        local ok, why = put(w.t, w.e)
        now = r.time_precise()
        again = { id = w.e.id, till = now + 0.5 }
        if had then
          regain = now + 0.5
        end
        if not ok then
          say(w.e.name .. ": " .. (why or "this sound cannot be loaded."), true)
        end
        if w.t == track then
          read_sound()
          if ok then
            V[page].key = w.e.id
          end
        end
      end
      state = r.GetProjectStateChangeCount(0)
      U.dirty = true
    end
    return
  end
  local t = find_track()
  if t ~= track then
    track, wanted, look = t, nil, nil
    read_sound()
    state = r.GetProjectStateChangeCount(0)
    follow()
    show_current(link)
    U.dirty = true
  -- something was changed: look again when it has been quiet for a moment, reading the state of a
  -- plug-in at work is no good idea
  else
    local s = r.GetProjectStateChangeCount(0)
    if s ~= state then
      state = s
      look = now + 0.6
    elseif look and now > look then
      look = nil
      local id, name = cur.id, cur.name
      read_sound()
      if cur.id ~= id or cur.name ~= name then
        show_current(false)
      end
      U.dirty = true
    end
  end
end
local function signature()
  local o = {
    tostring(track),
    S.version,
    S.version == 0 and S.scanning() or 0,
    r.GetToggleCommandState(50124),
  }
  if page == "loops" or page == "all" or page == "loc" then
    o[#o + 1] = B.version == 0 and B.scanning() or 0
    o[#o + 1] = F.tempo == "near" and project_tempo() or 0
  end
  if alive(track) then
    o[#o + 1] = track_name(track)
    o[#o + 1] = r.GetMediaTrackInfo_Value(track, "I_CUSTOMCOLOR")
    o[#o + 1] = symbol(track)
    o[#o + 1] = r.TrackFX_GetCount(track)
    o[#o + 1] = S.place(track)
  end
  return table.concat(o, " ")
end

read_settings()
read_effects()
S.scan(true)
U.run({
  name = "library",
  title = "Library",
  command = "LIBRARY",
  w = 264,
  h = 900,
  dock = 2,
  draw = draw,
  signature = signature,
  key = key,
  step = step,
})
