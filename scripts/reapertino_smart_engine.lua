-- Smart Controls without a window: which controls a track shows, what they turn, and where that is
-- kept. The window is reapertino_panel_smart.lua, the prepared layouts are
-- in reapertino_smart_sets.lua. Tested alone by tests/test_smart.py.
--
-- Every plug-in of a track has one layout: groups of controls. The first of these that exists counts:
-- own        made on this track, kept with the track as P_EXT:reapertino_smart, so undo, saving and
-- Duplicate Track take it along
--   standard   the user's standard for this plug-in in all projects: Data/ReaPertinoSmartControls/<plug-in>.txt
--   prepared   reapertino_smart_sets.lua
--   automatic  the parameters with the most telling names
-- A control turns one or more parameters. A parameter is found by the ident that the plug-in gives
-- it, then by its name, never by its number alone: numbers change
-- with new versions. A plug-in is found by its GUID, also when it moves to another track. Only a
-- copy of a track, which has new GUIDs for all, is compared with the
-- original once, by the order of the plug-ins.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local P = dofile(HERE .. "reapertino_plugins.lua")
local SETS = dofile(HERE .. "reapertino_smart_sets.lua")
local LATE = dofile(HERE .. "reapertino_smart_late.lua")
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local E = { plugins = P }
local DATA = r.GetResourcePath() .. "/Data/ReaPertinoSmartControls/"
E.data = DATA
local KEY = "P_EXT:reapertino_smart"
local MOST = 32 -- controls per plug-in in an own layout
-- what is read of a text: it may come from somebody else
local LIMIT = { records = 64, controls = 64, maps = 8, word = 300, text = 1 << 20 }

local function alive(t)
  return t and r.ValidatePtr2(0, t, "MediaTrack*")
end
E.alive = alive
local function parm(t, i, k)
  local ok, s = r.TrackFX_GetNamedConfigParm(t, i, k)
  return ok and s or ""
end

-- the plug-ins of a track
-- ---------------------------------------------------------------------------------------------------
-- "VST3i: TAL U-No-LX-V2 (TAL-Togu Audio Line)" -> "talunolxv2": the same for all formats of a plug-in
function E.key(name)
  local s = P.parse(name):lower():gsub("[^%w\x80-\xFF]", "")
  return s ~= "" and s or "x"
end
-- {fx (number of REAPER, large ones are inside a container), guid, key, nth (of this key), name,
-- kind, instrument, state = "ok", "bypassed", "offline" or "missing"},
-- instruments first, then in the order of the sound
function E.chain(t)
  local all, count = {}, {}
  local function add(i, depth)
    local full = parm(t, i, "fx_name")
    if full == "" then
      local _, s = r.TrackFX_GetFXName(t, i, "")
      full = s
    end
    local inside = tonumber(parm(t, i, "container_count"))
    local _, _, kind, inst = P.parse(full)
    local key = E.key(full)
    count[key] = (count[key] or 0) + 1
    local n = r.TrackFX_GetNumParams(t, i)
    all[#all + 1] = {
      fx = i,
      guid = r.TrackFX_GetFXGUID(t, i) or "",
      key = key,
      nth = count[key],
      name = P.slot_name(t, i),
      short = P.parse(full),
      kind = kind,
      instrument = inst,
      count = n,
      container = inside ~= nil,
      state = r.TrackFX_GetOffline(t, i) and "offline"
        or not inside and n <= 3 and parm(t, i, "fx_ident") == "" and "missing"
        or not r.TrackFX_GetEnabled(t, i) and "bypassed"
        or "ok",
    }
    if inside and depth < 8 then
      for q = 0, inside - 1 do
        local c = tonumber(parm(t, i, "container_item." .. q))
        if c then
          add(c, depth + 1)
        end
      end
    end
  end
  for i = 0, r.TrackFX_GetCount(t) - 1 do
    add(i, 0)
  end
  local o = {}
  for _, f in ipairs(all) do
    if f.instrument then
      o[#o + 1] = f
    end
  end
  for _, f in ipairs(all) do
    if not f.instrument then
      o[#o + 1] = f
    end
  end
  return o
end
-- is this still the plug-in it was? Asked before every change
function E.there(t, f)
  return alive(t) and f and r.TrackFX_GetFXGUID(t, f.fx) == f.guid
end

-- finding parameters
-- --------------------------------------------------------------------------------------------------------
-- "319:1945359057" -> "1945359057": the number in front is only the place in the list
local function tail(ident)
  return ident:match("^%d+:(.*)$") or ident
end
local scans, kept = {}, 0
-- the list of a plug-in's parameters, read once: some have thousands
local function scan(t, f)
  local id = f.guid .. "/" .. f.count
  local s = scans[id]
  if s then
    return s
  end
  if kept > 200 then
    scans, kept = {}, 0
  end
  s = { ident = {}, name = {}, byident = {}, byname = {} }
  for p = 0, f.count - 1 do
    local _, a = r.TrackFX_GetParamIdent(t, f.fx, p)
    local _, n = r.TrackFX_GetParamName(t, f.fx, p, "")
    s.ident[p], s.name[p] = a, n
    a = tail(a)
    if not s.byident[a] then
      s.byident[a] = p
    end
    local l = s.byname[n]
    if not l then
      l = {}
      s.byname[n] = l
    end
    l[#l + 1] = p
  end
  scans[id], kept = s, kept + 1
  return s
end
E.scan = scan
function E.forget(f)
  scans[f.guid .. "/" .. f.count] = nil
end
local function nth_of(s, p)
  for i, q in ipairs(s.byname[s.name[p]] or {}) do
    if q == p then
      return i
    end
  end
  return 1
end
function E.find(t, f, m) -- m: {ident, name, nth} -> number, or nil
  if f.count <= 3 and not f.container then
    return nil
  end
  local s = scan(t, f)
  local id = tail(m.ident)
  local p, l = s.byident[id], s.byname[m.name]
  -- old formats make the ident from the name, so it can come twice
  if p and s.name[p] == m.name and not (id:sub(1, 1) == "_" and l and #l > 1) then
    return p
  end
  if l then
    return l[m.nth or 1] or l[1]
  end
  -- the same one, but it calls itself something else now
  if p then
    return p
  end
  -- ReaEQ and friends: the name changes with the type of the band, the place stays
  local n = tonumber(m.ident:match("^(%d+):_"))
  local w = m.name:match("^%a+")
  if n and w and s.name[n] and s.name[n]:match("^%a+") == w then
    return n
  end
end
-- number -> {ident, name, nth, lo, hi}, a target as it is kept
function E.describe(t, f, p)
  local s = scan(t, f)
  if not s.ident[p] then
    return nil
  end
  return { ident = s.ident[p], name = s.name[p], nth = nth_of(s, p), lo = 0, hi = 1 }
end

-- where a parameter stands
-- ---------------------------------------------------------------------------------------------------------
local SND
local function state_of(t, f)
  SND = SND or dofile(HERE .. "reapertino_sounds.lua")
  return SND.decode(parm(t, f.fx, "vst_chunk")) or ""
end
-- the plug-ins of reapertino_smart_late.lua: what REAPER says is compared with their state, once
-- after every change of the project
-- GUID -> {n = count of the changes when it was read, raw, [number of a parameter] = {api = what
-- REAPER says, v = where it stands, nil: not known}}
local looks = {}
local function where(t, f, p)
  local v = r.TrackFX_GetParamNormalized(t, f.fx, p)
  local K = LATE[f.key]
  if not K or f.state == "offline" or f.state == "missing" then
    return v
  end
  local l, n, now = looks[f.guid], r.GetProjectStateChangeCount(0), r.time_precise()
  if not l or l.n ~= n or l.again and now > l.again then
    local set = l and l.set or {}
    l = { n = n, raw = K.read(state_of(t, f)), set = set, old = l and l.said or {}, said = {} }
    looks[f.guid] = l
    -- turned here right now: the state follows a moment later
    for q, at in pairs(set) do
      if now - at > 0.6 then
        set[q] = nil
      else
        l.again = now + 0.6
      end
    end
  end
  if l.set[p] then
    return v
  end
  local q = l[p]
  if not q then
    q = { api = v, v = v }
    l[p] = q
    local s = scan(t, f)
    local w = l.raw[tail(s.ident[p] or "")]
    if w then
      local lo, hi, step = K.range(w[2], s.name[p], l.raw)
      if w.wide then
        lo = nil
      end
      if lo then
        local x = max(0, min(1, K.value(w[1], lo, hi, step)))
        if abs(x - v) > (step and 0.45 / (hi - lo) or 0.002) then
          q.v = x
        end
      -- only one of them has moved
      else
        local o = l.old[p]
        if o and (o.lost or (o.raw ~= w[1]) ~= (o.api ~= v)) then
          q.v = nil
        end
      end
      l.said[p] = { raw = w[1], api = v, lost = q.v == nil }
    end
  end
  if q.api ~= v then
    l[p] = { api = v, v = v }
    if l.said[p] then
      l.said[p].api, l.said[p].lost = v, false
    end
    return v
  end
  return q.v or v, q.v == nil
end
local function turned(f, p)
  local l = looks[f.guid]
  if l then
    l.set[p] = r.time_precise()
    l.again = l.set[p] + 0.6
    if l.said[p] then
      l.said[p].lost = false
    end
  end
end
local function put_at(t, f, p, v)
  r.TrackFX_SetParamNormalized(t, f.fx, p, v)
  turned(f, p)
end
-- before an undo step: a step that is made in the same moment as the last turn would keep the value
-- before it. Waits until the state has what was turned, 80 ms at most
local function settle(t)
  for _, f in ipairs(E.chain(t)) do
    local K, l = LATE[f.key], looks[f.guid]
    if K and K.slow and l and next(l.set) and f.state ~= "offline" and f.state ~= "missing" then
      local s, till = scan(t, f), r.time_precise() + 0.08
      repeat
        local raw, ok = K.read(state_of(t, f)), true
        for p, at in pairs(l.set) do
          local w = raw[tail(s.ident[p] or "")]
          if w and r.time_precise() - at < 1 then
            local lo, hi, step = K.range(w[2], s.name[p], raw)
            if
              lo
              and not step
              and abs(
                  max(0, min(1, K.value(w[1], lo, hi))) - r.TrackFX_GetParamNormalized(t, f.fx, p)
                )
                > 0.002
            then
              ok = false
            end
          end
        end
      until ok or r.time_precise() > till
    end
  end
end
function E.unknown(t, c)
  local m = c.main
  if not m or not LATE[m.f.key] then
    return false
  end
  local _, no = where(t, m.f, m.p)
  return no == true
end
-- the last resort, at a click: gives the plug-in its own state, then REAPER knows all values. No
-- undo step, but notes that sound are cut
function E.ask_again(t, f)
  local s = parm(t, f.fx, "vst_chunk")
  if s ~= "" then
    r.TrackFX_SetNamedConfigParm(t, f.fx, "vst_chunk", s)
  end
  looks[f.guid] = nil
end

-- texts and steps of a parameter
-- ----------------------------------------------------------------------------------------------
-- "6000.0009766" -> "6000", "0.0899194" -> "0.09"; up to three decimals stay as the plug-in wrote
-- them
local function round(num)
  local d = num:match("%.(%d+)$")
  if tonumber(num) == 0 then
    num = num:gsub("^%-", "")
  end
  if not d or #d <= 3 then
    return num
  end
  local v = tonumber(num)
  local a = abs(v)
  local s = string.format(
    a >= 100 and "%.0f" or a >= 10 and "%.1f" or a >= 1 and "%.2f" or a >= 0.01 and "%.3f" or "%.4f",
    v
  )
  if s:find(".", 1, true) then
    s = s:gsub("0+$", ""):gsub("%.$", "")
  end
  if tonumber(s) == 0 then
    s = "0"
  elseif num:sub(1, 1) == "+" then
    s = "+" .. s
  end
  return s
end
function E.tidy(s)
  return (s:gsub("[%c]", " "):gsub("^%s+", ""):gsub("%s+$", ""):gsub("[+-]?%d+%.%d+", round))
end
local function written(t, fx, p, v) -- what the plug-in writes for this value, as it is
  local ok, s = r.TrackFX_FormatParamValueNormalized(t, fx, p, v, "")
  return ok and s ~= "" and s or nil
end
function E.text(t, fx, p, v) -- of the value it has now when v is left out
  local s = written(t, fx, p, v or r.TrackFX_GetParamNormalized(t, fx, p))
  if not s and not v then
    local ok, q = r.TrackFX_GetFormattedParamValue(t, fx, p, "")
    s = ok and q or ""
  end
  return E.tidy(s or v and string.format("%.0f %%", v * 100) or "")
end
function E.text_now(t, f, p)
  return E.text(t, f.fx, p, LATE[f.key] and where(t, f, p) or nil)
end
-- the named steps of a parameter: {{text, value in the middle of the step}}, nil when there are
-- more than 100 or the plug-in says nothing
function E.steps(t, fx, p)
  local o, from, last, N = {}, 0, nil, 1024
  for i = 0, N do
    local s = written(t, fx, p, i / N)
    if not s then
      break
    end
    if s ~= last then
      if last then
        o[#o].v = (o[#o].from + i - 1) / 2 / N
      end
      if #o >= 100 then
        return nil
      end
      o[#o + 1] = { text = E.tidy(s), raw = s, from = i }
      last = s
    end
  end
  if last then
    o[#o].v = (o[#o].from + N) / 2 / N
    if #o > 1 then
      o[1].v, o[#o].v = 0, 1
    end
    if #o == 2 and tonumber(o[1].text) == 0 and tonumber(o[2].text) then
      o[1].text, o[2].text = "Off", "On"
    end
    return o
  end
  -- JSFX and others with numbers only
  local ok, step, _, _, toggle = r.TrackFX_GetParameterStepSizes(t, fx, p)
  local _, a, b = r.TrackFX_GetParam(t, fx, p)
  if ok and toggle or ok and b - a == step then
    return { { text = "Off", raw = "Off", v = 0 }, { text = "On", raw = "On", v = 1 } }
  end
end
function E.step_at(steps, t, f, p) -- which of them is on
  local v = where(t, f, p)
  local s = written(t, f.fx, p, v)
  local best, d = 1, 9
  for i, q in ipairs(steps) do
    if s and q.raw == s then
      return i
    end
    if abs(q.v - v) < d then
      best, d = i, abs(q.v - v)
    end
  end
  return best
end
-- "3.36 s" -> 3360, "time"; "-inf" -> -1e9. unit: for a text without one
local function number_of(s, unit)
  s = s:gsub(",", "."):lower()
  if s:find("inf") or s:find("∞") then
    return s:find("^%s*%+?inf") and 1e9 or -1e9, ""
  end
  local n, u = s:match("([+-]?%d*%.?%d+)%s*([%a%%µ]*)")
  n = tonumber(n)
  if not n then
    return nil
  end
  u = u ~= "" and u or unit or ""
  if u == "ms" or u == "s" or u:find("^sec") then
    return n * (u == "ms" and 1 or 1000), "ms"
  end
  if u == "khz" or u == "k" then
    return n * 1000, "hz"
  end
  return n, u
end
local function unit_of(s)
  return s:lower():match("[+-]?%d*%.?%d+%s*([%a%%µ]*)")
end
-- a typed text -> value from 0 to 1, or nil. Tried out on the plug-in's own texts, so it works with any scale
function E.value_of(t, fx, p, typed)
  typed = typed:gsub("^%s+", ""):gsub("%s+$", "")
  if typed == "" then
    return nil
  end
  local low, now = typed:lower(), E.text(t, fx, p)
  if not low:match("^[+-]?%d*[.,]?%d+%s*[%a%%]*$") then
    local st = E.steps(t, fx, p)
    if st then
      for _, q in ipairs(st) do
        if q.text:lower() == low then
          return q.v
        end
      end
      for _, q in ipairs(st) do
        if q.text:lower():sub(1, #low) == low then
          return q.v
        end
      end
    end
  end
  local want = number_of(typed, unit_of(now))
  if not want then
    return nil
  end
  local function at(v)
    local s = written(t, fx, p, v)
    return s and (number_of(s))
  end
  -- no texts: per cent
  if not at(0) then
    return want >= 0 and want <= 100 and want / 100 or nil
  end
  local N, best, d, va, vb = 128, nil, math.huge, nil, nil
  local a = at(0)
  if a and abs(a - want) < d then
    best, d = 0, abs(a - want)
  end
  for i = 1, N do
    local b = at(i / N)
    if b then
      if abs(b - want) < d then
        best, d = i / N, abs(b - want)
      end
      if a and not va and (a <= want and want <= b or b <= want and want <= a) and a ~= b then
        va, vb = (i - 1) / N, i / N
      end
    end
    a = b
  end
  if va and d > 0 then -- between two of them: halve until the text fits
    local up = (at(va) or 0) < (at(vb) or 0)
    for _ = 1, 30 do
      local m = (va + vb) / 2
      local q = at(m)
      if not q then
        break
      end
      if abs(q - want) < d then
        best, d = m, abs(q - want)
      end
      if q == want then
        return m
      end
      if (q < want) == up then
        va = m
      else
        vb = m
      end
    end
  end
  return best
end
-- knob, switch or menu; the second result: the value goes to both sides of a middle
local kinds, kinds_n = {}, 0
function E.kind(t, f, p)
  local id = f.key .. "/" .. f.count .. "/" .. p .. "/" .. (scan(t, f).name[p] or "")
  local k = kinds[id]
  if k then
    return k[1], k[2], k[3]
  end
  local texts, n, words, N = {}, 0, 0, 40
  for i = 0, N do
    local s = written(t, f.fx, p, i / N)
    if s and not texts[s] then
      texts[s] = true
      n = n + 1
      if not s:find("%d") then
        words = words + 1
      end
    end
  end
  local a, m, b =
    written(t, f.fx, p, 0) or "", written(t, f.fx, p, 0.5) or "", written(t, f.fx, p, 1) or ""
  local _, _, _, _, toggle = r.TrackFX_GetParameterStepSizes(t, f.fx, p)
  local va, vm, vb =
    tonumber(a:match("^%s*([+-]?%d+%.?%d*)")),
    tonumber(m:match("^%s*([+-]?%d+%.?%d*)")),
    tonumber(b:match("^%s*([+-]?%d+%.?%d*)"))
  local kind = n == 2 and "switch"
    or n > 2 and n <= 30 and words >= n * 0.6 and "menu"
    or n == 0 and toggle and "switch"
    or "knob"
  local two = kind == "knob"
      and va
      and vb
      and vm
      and va < 0
      and vb > 0
      and abs(vm) <= (vb - va) * 0.02
      and not a:find("dB")
    or kind == "knob" and va and vb and va == -vb and vb > 0
  if kinds_n > 4000 then
    kinds, kinds_n = {}, 0
  end
  kinds[id] = { kind, two or false, n == 1 }
  kinds_n = kinds_n + 1
  return kind, two or false, n == 1
end

-- layouts as a text
-- ----------------------------------------------------------------------------------------------------------
-- "1;T guid;S guid key guid key ...;F guid key;G title;C label kind curve live;M ident name nth lo
-- hi def;M ... guid key". T: the track that this was written for, S: its
-- plug-ins in their order, F: one of them with its layout. The target of an M with two more words
-- is in another plug-in of the track. Words are escaped like in web
-- addresses. Only read as text, never run: a project may come from somebody else
local function esc(s)
  return "'"
    .. tostring(s or ""):gsub("[^%w._-]", function(c)
      return ("%%%02X"):format(c:byte())
    end)
end
local function unesc(s)
  return s
      and s:sub(1, 1) == "'"
      and (s:sub(2):gsub("%%(%x%x)", function(h)
        return string.char(tonumber(h, 16))
      end))
    or nil
end
local function put(o, groups)
  local function num(v)
    return v and (("%.6g"):format(v)) or "-"
  end
  for _, g in ipairs(groups) do
    o[#o + 1] = "G " .. esc(g.title)
    for _, c in ipairs(g) do
      o[#o + 1] = ("C %s %s %s %s"):format(esc(c.label), c.kind or "-", c.curve or 1, esc(c.live))
      for _, m in ipairs(c.maps) do
        o[#o + 1] = ("M %s %s %d %s %s %s"):format(
          esc(m.ident),
          esc(m.name),
          m.nth or 1,
          num(m.lo),
          num(m.hi),
          num(m.def)
        ) .. (m.guid and (" %s %s"):format(esc(m.guid), esc(m.key)) or "")
      end
    end
  end
end
local KIND = { switch = "switch", menu = "menu", knob = "knob" }
-- -> list of {guid, key, groups}, owner and seq; what cannot be read is left out
local function get(s)
  local o, f, g, c = { seq = {} }, nil, nil, nil
  if s:sub(1, 2) ~= "1;" then
    return o
  end
  local function word(x)
    x = unesc(x)
    return x and #x > LIMIT.word and x:sub(1, LIMIT.word):gsub("[\xC0-\xFF][\x80-\xBF]*$", "") or x
  end
  local function unit(v, d)
    v = tonumber(v)
    return v and v == v and max(0, min(1, v)) or d
  end
  local function count(v)
    v = tonumber(v)
    return v and v >= 1 and v <= 1e6 and floor(v) or 1
  end
  for rec in s:sub(3, LIMIT.text):gmatch("[^;\n]+") do
    local w, first = {}, rec:match("^%s*(%a)")
    if (first ~= "M" or c) and (first ~= "C" or f and f.n < LIMIT.controls) then
      for x in rec:gmatch("%S+") do
        w[#w + 1] = x
      end
    elseif first == "C" then
      c = nil
    end
    if w[1] == "T" then
      o.owner = word(w[2])
    elseif w[1] == "S" then
      for i = 2, min(#w - 1, 2 * 512), 2 do
        o.seq[#o.seq + 1] = { guid = word(w[i]) or "", key = word(w[i + 1]) or "" }
      end
    elseif w[1] == "F" then
      if #o >= LIMIT.records then
        break
      end
      f = { guid = word(w[2]) or "", key = word(w[3]) or "", groups = {}, n = 0 }
      o[#o + 1] = f
      g, c = nil, nil
    elseif w[1] == "G" and f and #f.groups < LIMIT.controls then
      g = { title = word(w[2]) or "" }
      f.groups[#f.groups + 1] = g
      c = nil
    elseif w[1] == "C" and g then
      local live = word(w[5])
      f.n = f.n + 1
      c = {
        label = word(w[2]) or "",
        kind = KIND[w[3]],
        curve = max(1, min(4, tonumber(w[4]) or 1)),
        live = live ~= "" and live or nil,
        maps = {},
      }
      g[#g + 1] = c
    elseif w[1] == "M" and c and #c.maps < LIMIT.maps and word(w[2]) and word(w[3]) then
      c.maps[#c.maps + 1] = {
        ident = word(w[2]),
        name = word(w[3]),
        nth = count(w[4]),
        lo = unit(w[5], 0),
        hi = unit(w[6], 1),
        def = unit(w[7]),
        guid = word(w[8]),
        key = word(w[9]),
      }
    end
  end
  -- nothing to show
  for _, q in ipairs(o) do
    for i = #q.groups, 1, -1 do
      if #q.groups[i] == 0 then
        table.remove(q.groups, i)
      end
    end
  end
  return o
end
E.pack = function(groups)
  local o = { "1", "F ' '" }
  put(o, groups)
  return table.concat(o, ";")
end
E.unpack = function(s)
  local l = get(s)
  return l[1] and l[1].groups
end
local function copy(groups)
  local o = {}
  for i, g in ipairs(groups) do
    o[i] = { title = g.title }
    for j, c in ipairs(g) do
      local d = { label = c.label, kind = c.kind, curve = c.curve, live = c.live, maps = {} }
      for k, m in ipairs(c.maps) do
        local q = {}
        for a, b in pairs(m) do
          q[a] = b
        end
        d.maps[k] = q
      end
      o[i][j] = d
    end
  end
  return o
end
E.copy = copy

-- The text of a track. What the user edits stands in the track, with an undo step. What only keeps
-- it true (see E.watch) goes into a note of the project: REAPER would book a
-- change of a track that has no step with the next click as "(Unknown action)", and Redo would be
-- lost. A note counts as long as the track has the text that it was
-- made for, so Undo and Redo choose the right one by themselves
local NOTES = "ReaPertinoSmartControls"
local sums, sums_n = {}, 0
local function sum(s)
  local h = sums[s]
  if h then
    return h
  end
  h = #s ~ 0x4BF29CE484222325
  local full = s .. ("\0"):rep(-#s % 8)
  for i = 1, #full, 8 do
    h = (h ~ h >> 29 ~ string.unpack("<i8", full, i)) * 0x100000001B3
  end
  if sums_n > 60 then
    sums, sums_n = {}, 0
  end
  h = ("%016x"):format(h)
  sums[s], sums_n = h, sums_n + 1
  return h
end
local function real_text(t)
  local _, s = r.GetSetMediaTrackInfo_String(t, KEY, "", false)
  return s or ""
end
local function note_of(t, real)
  local _, v = r.GetProjExtState(0, NOTES, r.GetTrackGUID(t))
  if v ~= "" and v:sub(1, 17) == sum(real) .. " " then
    return v:sub(18)
  end
end
local function own_text(t)
  local s = real_text(t)
  return note_of(t, s) or s
end
E.own_text = own_text
local function same_list(a, b)
  if #a ~= #b then
    return false
  end
  for i = 1, #a do
    if a[i].guid ~= b[i].guid then
      return false
    end
  end
  return true
end
-- the records of a track
-- ------------------------------------------------------------------------------------------------------
-- A record belongs to the plug-in with its GUID and to no other: a new plug-in never gets the
-- layout of an old one, and a plug-in that comes back by Undo has its own.
-- Only a copy of a track is different: Duplicate Track, or copy and paste, gives new GUIDs to the
-- track and to all its plug-ins, but the text still names those of the
-- original. Then the plug-ins of both are laid beside each other, once
local function track_of(guid)
  for i = -1, r.CountTracks(0) - 1 do
    local q = i < 0 and r.GetMasterTrack(0) or r.GetTrack(0, i)
    if r.GetTrackGUID(q) == guid then
      return q
    end
  end
end
-- the longest row of equal kinds in both -> {GUID in a -> GUID in b}, how many
local function align(a, b)
  local n, m = min(#a, 256), min(#b, 256)
  local len = {}
  for i = n + 1, 1, -1 do
    len[i] = {}
    for j = m + 1, 1, -1 do
      len[i][j] = (i > n or j > m) and 0
        or a[i].key == b[j].key and len[i + 1][j + 1] + 1
        or max(len[i + 1][j], len[i][j + 1])
    end
  end
  local o, i, j = {}, 1, 1
  while i <= n and j <= m do
    if a[i].key == b[j].key and len[i][j] == len[i + 1][j + 1] + 1 then
      o[a[i].guid] = b[j].guid
      i, j = i + 1, j + 1
    elseif len[i + 1][j] >= len[i][j + 1] then
      i = i + 1
    else
      j = j + 1
    end
  end
  return o, len[1][1]
end
-- "GUID of a copy/GUID of the original" -> {GUID there -> GUID here}
local maps = {}
local function translation(t, list, chain) -- nil: the text was written for this track
  local me = r.GetTrackGUID(t)
  if not list.owner or list.owner == me then
    return nil
  end
  local id = me .. "/" .. list.owner
  if maps[id] then
    return maps[id]
  end
  local seq, from = list.seq, track_of(list.owner)
  if #seq == 0 then
    seq = list
  end
  local new = {}
  local here = {}
  for _, f in ipairs(chain) do
    here[f.guid] = true
  end
  local o, n = align(seq, chain)
  -- the original is there: its present order is newer than the text
  if from then
    if not P.frozen(from) then
      local a, k = align(E.chain(from), chain)
      if k >= n then
        o = a
      end
    end
  else
    local all = true
    for _, q in ipairs(seq) do
      all = all and here[q.guid]
    end
    if all then
      for _, q in ipairs(seq) do
        new[q.guid] = q.guid
      end
      o = new
    end
  end
  if not P.frozen(t) then
    maps[id] = o
  end
  return o
end
local function carried(l, map) -- the records of a list with other GUIDs
  local o = { seq = {}, copy = true }
  for _, q in ipairs(l) do
    local g = map[q.guid]
    if g then
      local gs = E.copy(q.groups)
      o[#o + 1] = { guid = g, key = q.key, groups = gs }
      for _, a in ipairs(gs) do
        for _, c in ipairs(a) do
          for _, m in ipairs(c.maps) do
            if m.guid then
              m.guid = map[m.guid] or ""
            end
          end
        end
      end
    end
  end
  return o
end
local read = { n = 0 }
-- the list of a track, with the GUIDs that its plug-ins have here
local function records(t, chain)
  local s = own_text(t)
  if s == "" then
    return { seq = {} }
  end
  local map, l
  l = read[s]
  if not l then
    if read.n > 60 then
      read = { n = 0 }
    end
    l = get(s)
    read[s], read.n = l, read.n + 1
  end
  map = translation(t, l, chain)
  if not map then
    return l
  end
  if l.map == map then
    return l.here
  end
  l.map, l.here = map, carried(l, map)
  return l.here
end
local function record_of(list, guid)
  for i, q in ipairs(list) do
    if q.guid == guid then
      return q, i
    end
  end
end
local watched = {}
-- a list as the text of this track. quiet: into the note, without a step
local function write(t, list, chain, quiet)
  local o = { "1", "T " .. esc(r.GetTrackGUID(t)) }
  if #list > 0 then
    local w = { "S" }
    for _, f in ipairs(chain) do
      w[#w + 1] = esc(f.guid)
      w[#w + 1] = esc(f.key)
    end
    o[3] = table.concat(w, " ")
  end
  for i = max(1, #list - LIMIT.records + 1), #list do
    local q = list[i]
    o[#o + 1] = ("F %s %s"):format(esc(q.guid), esc(q.key))
    put(o, q.groups)
  end
  local s = #list > 0 and table.concat(o, ";") or ""
  local real, id = real_text(t), r.GetTrackGUID(t)
  if quiet and s ~= real then
    if s ~= note_of(t, real) then
      -- those of tracks that are gone since an earlier session
      for _, k in ipairs(watched.old or {}) do
        r.SetProjExtState(0, NOTES, k, "")
      end
      watched.old = nil
      r.SetProjExtState(0, NOTES, id, sum(real) .. " " .. s)
    end
    return
  end
  if s ~= real then
    r.GetSetMediaTrackInfo_String(t, KEY, s, true)
  elseif note_of(t, real) then
    r.SetProjExtState(0, NOTES, id, "")
  end
end
-- the record of a plug-in that was moved here from another track. A copy of that track names the
-- same GUID and means its own
local function elsewhere(t, guid, fn)
  for i = -1, r.CountTracks(0) - 1 do
    local q = i < 0 and r.GetMasterTrack(0) or r.GetTrack(0, i)
    if q ~= t then
      local s = own_text(q)
      if s ~= "" and s:find("F " .. esc(guid), 1, true) then
        local l = get(s)
        if not l.owner or l.owner == r.GetTrackGUID(q) then
          local w = record_of(l, guid)
          if w and fn(q, l, w) then
            return w
          end
        end
      end
    end
  end
end
-- of all plug-ins, as one text: much faster than E.chain
local function guids(t)
  local o = {}
  local function add(i, depth)
    o[#o + 1] = r.TrackFX_GetFXGUID(t, i) or ""
    local n = depth < 8 and tonumber(parm(t, i, "container_count"))
    for q = 0, (n or 0) - 1 do
      local c = tonumber(parm(t, i, "container_item." .. q))
      if c then
        add(c, depth + 1)
      end
    end
  end
  for i = 0, r.TrackFX_GetCount(t) - 1 do
    add(i, 0)
  end
  return table.concat(o, " ")
end
-- A copy of a track has only the text of the original, not its note. A new track with the same
-- text, name, plug-ins and sound as one with a note is a copy of it. The nearest
-- one above counts, because a copy comes below
local function adopt(t, all)
  local real, chain, id = real_text(t), E.chain(t), r.GetTrackGUID(t)
  if #chain == 0 or note_of(t, real) or real ~= "" and get(real).owner == id then
    return
  end
  local function name(u)
    return select(2, r.GetSetMediaTrackInfo_String(u, "P_NAME", "", false))
  end
  local best, below
  for _, u in ipairs(all) do
    if u == t then
      below = true
    elseif
      not (below and best)
      and real_text(u) == real
      and (note_of(u, real) or "") ~= ""
      and name(u) == name(t)
      and not P.frozen(u)
    then
      local c = E.chain(u)
      local same = #c == #chain
      for i, f in ipairs(chain) do
        same = same
          and c[i].key == f.key
          and parm(u, c[i].fx, "vst_chunk") == parm(t, f.fx, "vst_chunk")
      end
      if same then
        best = { u, c }
      end
    end
  end
  if best then
    local map = {}
    for i, f in ipairs(chain) do
      map[best[2][i].guid] = f.guid
    end
    local l = carried(get(note_of(best[1], real)), map)
    if #l > 0 then
      write(t, l, chain, true)
    end
  end
end
-- Keeps the texts true while the user moves, copies and deletes: the order in S, copies get a text
-- of their own, a record goes along with its plug-in to another track (it
-- stays in the old text as well, that one counts again after Undo). Only in notes, because nothing
-- changes for the user. The panel calls it when the project has changed.
-- A project without a change is never touched, so opening writes nothing
function E.watch()
  local p, n = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if watched.p == p and watched.n == n then
    return
  end
  local first = watched.p ~= p
  if first then
    watched = { p = p, seen = {}, known = {}, old = {} }
  end
  watched.n = n
  if not first and r.IsProjectDirty(0) == 0 then
    return
  end
  local all, where = {}, nil
  for i = -1, r.CountTracks(0) - 1 do
    all[#all + 1] = i < 0 and r.GetMasterTrack(0) or r.GetTrack(0, i)
  end
  if first then
    for _, t in ipairs(all) do
      watched.known[r.GetTrackGUID(t)] = true
    end
    for i = 0, 9999 do
      local ok, k = r.EnumProjExtState(0, NOTES, i)
      if not ok then
        break
      end
      if not watched.known[k:upper()] then
        watched.old[#watched.old + 1] = k
      end
    end
    return
  end
  for _, t in ipairs(all) do
    local id = r.GetTrackGUID(t)
    if not watched.known[id] then
      if not P.frozen(t) then
        watched.known[id] = true
        adopt(t, all)
      end
    end
  end
  for _, t in ipairs(all) do
    local s = own_text(t)
    if s ~= "" and not P.frozen(t) then
      local id, now = r.GetTrackGUID(t), guids(t)
      if watched.seen[id] ~= now .. s then
        local chain = E.chain(t)
        local list = records(t, chain)
        for _, q in ipairs(list) do
          local to
          if not now:find(q.guid, 1, true) then
            if not where then
              where = {}
              for _, u in ipairs(all) do
                for g in guids(u):gmatch("%S+") do
                  where[g] = u
                end
              end
            end
            to = where[q.guid]
          end
          if to and to ~= t and not P.frozen(to) then
            local c = E.chain(to)
            local l = records(to, c)
            if not record_of(l, q.guid) then
              local new = {}
              for a, b in ipairs(l) do
                new[a] = b
              end
              new[#new + 1] = q
              write(to, new, c, true)
            end
          end
        end
        if list.copy or not same_list(list.seq, chain) then
          write(t, list, chain, true)
        end
        watched.seen[id] = now .. own_text(t)
      end
    end
  end
end

-- the user's standards
-- --------------------------------------------------------------------------------------------------------
local standards, stamp = {}, nil
function E.version()
  return r.GetExtState("ReaPertinoLive", "SmartStandards")
end
local function file_of(key)
  return DATA
    .. key
      :gsub("[^%w]", function(c)
        return ("_%02x"):format(c:byte())
      end)
      :sub(1, 120)
    .. ".txt"
end
function E.standard(key)
  if stamp ~= E.version() then
    standards, stamp = {}, E.version()
  end
  local s = standards[key]
  if s == nil then
    s = false
    local f = io.open(file_of(key), "rb")
    if f then
      local text = f:read(1 << 20) or ""
      f:close()
      local l = get(text)
      if l[1] and l[1].key == key and #l[1].groups > 0 then
        s = l[1].groups
      end
    end
    standards[key] = s
  end
  return s or nil
end
local function changed_standards()
  r.SetExtState("ReaPertinoLive", "SmartStandards", tostring(r.time_precise()), false)
end
-- the layout of a block for all projects. true, or false and why
function E.save_standard(b)
  local groups = copy(b.def)
  for i = #groups, 1, -1 do
    local g = groups[i]
    for j = #g, 1, -1 do
      local c = g[j]
      -- in another plug-in: only this track has that
      for k = #c.maps, 1, -1 do
        if c.maps[k].guid then
          table.remove(c.maps, k)
        end
      end
      if #c.maps == 0 then
        table.remove(g, j)
      end
    end
    if #g == 0 then
      table.remove(groups, i)
    end
  end
  if #groups == 0 then
    return false, "There are no controls to keep."
  end
  local o = { "1", ("F ' %s"):format(esc(b.key)) }
  put(o, groups)
  r.RecursiveCreateDirectory(DATA:sub(1, -2), 0)
  local path = file_of(b.key)
  local f, why = io.open(path .. ".tmp", "wb")
  if not f then
    return false, "The file cannot be written: " .. tostring(why)
  end
  -- whole or not at all
  local ok = f:write(table.concat(o, ";\n") .. "\n")
  ok = f:close() and ok
  if not ok or not os.rename(path .. ".tmp", path) then
    os.remove(path .. ".tmp")
    return false, "The file cannot be written: " .. path
  end
  changed_standards()
  return true
end
function E.remove_standard(key)
  local ok, why = os.remove(file_of(key))
  changed_standards()
  if ok then
    return true
  end
  return false, "The file cannot be removed: " .. tostring(why)
end

-- prepared and automatic layouts
-- ----------------------------------------------------------------------------------------------
-- needs, wakes: kind of plug-in -> ident -> what stands in the set. They count for every layout,
-- also the user's own
local prepared, needs, wakes = {}, {}, {}
for _, s in ipairs(SETS) do
  local groups, n, w = {}, {}, {}
  for i, g in ipairs(s.groups) do
    groups[i] = { title = g[1] }
    for j = 2, #g do
      local e = g[j]
      groups[i][j - 1] = {
        label = e[1],
        kind = e.kind,
        curve = e.curve or 1,
        live = e.live,
        maps = { { ident = e[2], name = e[3], nth = e.nth or 1, lo = 0, hi = 1, def = e[4] } },
      }
      for i, q in ipairs(e.more or {}) do
        local m = groups[#groups][j - 1].maps
        m[i + 1] =
          { ident = q[1], name = q[2], nth = 1, lo = q[3], hi = q[3], def = q[3], on = true }
      end
      n[e[2]], w[e[2]] = e.needs, e.wake
    end
  end
  for k in s.keys:gmatch("%S+") do
    prepared[k], needs[k], wakes[k] = groups, n, w
  end
end
E.prepared = prepared
-- ReaEQ: the bands change with what the user builds, so their groups are made from what is there
local function eq_groups(t, f)
  local o, count, seen = {}, {}, {}
  local bands = E.bands(t, f)
  for _, q in ipairs(bands) do
    count[q.name] = (count[q.name] or 0) + 1
  end
  local function one(c, label)
    local m = E.describe(t, f, c.main.p)
    m.def = c.main.def
    return { label = label, curve = 1, maps = { m } }
  end
  for _, q in ipairs(bands) do
    seen[q.name] = (seen[q.name] or 0) + 1
    if q.on then
      local g = {
        title = q.name .. (count[q.name] > 1 and " " .. seen[q.name] or ""),
        one(q.freq, "Frequency"),
      }
      o[#o + 1] = g
      g[2] = q.level and one(q.gain, "Gain") or one(q.q, "Bandwidth")
    end
  end
  if bands.gain then
    o[#o + 1] = { title = "Output", one(bands.gain, "Volume") }
  end
  return o
end
-- parameters that are no use on a knob
local function useless(name)
  local n = name:lower()
  return not n:find("%w")
    or n:find("midi cc")
    or n:find("^midi ch")
    or n:find("^cc ?%d")
    or n:find("^controller %d")
    or n:find("^bypass")
    or n == "delta"
    or n:find("^program$")
    or n:find("reserved")
    or n:find("^resvd")
    or n:find("unused")
    or n:find("deprecated")
    or n:find("^buffer size")
    or n:find("^sample rate")
    or n:find("^signin")
    or n:find("^audin")
    or n:find("metering")
    or n:find("oversampl")
    or n:find("preload")
    or n:find("freewheel")
    or n:find("aftertouch")
    or n:find("pitch ?bend")
    or n:find("^multichannel")
    -- samplers, Cardinal: settings and meters
    or n:find("^level %d+$")
    or n:find("polyphony")
    or n:find("scala")
    or n:find("quality")
    or n:find("stretched tuning")
    or n:find("cancels release")
    or n:find("rate limit")
    or n:find("^editor open")
end
E.useless = useless
local TELLING = {
  { "cutoff", 9 },
  { "macro", 9 },
  { "mix", 6 },
  { "dry", 5 },
  { "wet", 5 },
  { "reson", 8 },
  { "attack", 7 },
  { "decay", 7 },
  { "sustain", 7 },
  { "release", 7 },
  { "drive", 7 },
  { "volume", 6 },
  { "output", 5 },
  { "gain", 5 },
  { "level", 4 },
  { "thresh", 9 },
  { "ratio", 9 },
  { "freq", 6 },
  { "feedback", 6 },
  { "time", 5 },
  { "size", 5 },
  { "depth", 5 },
  { "rate", 5 },
  { "amount", 5 },
  { "tone", 6 },
  { "detune", 5 },
  { "width", 4 },
  { "filter", 3 },
  { "env", 2 },
  { "tune", 2 },
  { "glide", 3 },
  { "portamento", 3 },
}
local AUTO = 16
local function candidates(t, f) -- numbers of all that could stand on a knob
  local s = scan(t, f)
  if s.cand then
    return s.cand
  end
  s.cand = {}
  for p = 0, f.count - 1 do
    local ident = tail(s.ident[p] or "")
    if #s.cand >= 400 then
      break
    end
    if
      ident ~= "bypass"
      and ident ~= "wet"
      and ident ~= "delta"
      and not useless(s.name[p] or "")
    then
      s.cand[#s.cand + 1] = p
    end
  end
  return s.cand
end
-- sfizz calls its parameters "Controller 20" also when the sound names them: the names stand in the
-- sound's file, label_cc20=Brightness
local files, texts = {}, {}
-- path of the sound; the state of the plug-in is only read every two seconds
local function sfz_file(t, f)
  local q, now = files[f.guid], r.time_precise()
  if q and now - q.at < 2 then
    return q.path
  end
  local b = state_of(t, f)
  local ok, v, path = pcall(string.unpack, "<I8s4", b, 9)
  path = ok and v == 5 and path:gsub("%z", "") or ""
  files[f.guid] = { at = now, path = path }
  return path
end
local function sfz_labels(path) -- {{number, name}} in the order of the file
  if texts.path == path then
    return texts.list
  end
  local o, seen, n = {}, {}, 0
  local folder = path:match("^(.*[/\\])") or ""
  local function read(p, depth)
    n = n + 1
    local h = n <= 40 and io.open(p, "rb")
    if not h then
      return ""
    end
    local s = h:read(1 << 20) or ""
    h:close()
    s = s:gsub("//[^\r\n]*", "")
    return depth > 4 and s
      or (
        s:gsub('#include%s*"([^"\r\n]+)"', function(q)
          return read(folder .. q:gsub("\\", "/"), depth + 1)
        end)
      )
  end
  local s = path ~= "" and read(path, 0) or ""
  local def = {}
  for a, b in s:gmatch("#define%s+(%$[%w_]+)%s+(%S+)") do
    def[#def + 1] = { a, b }
  end
  table.sort(def, function(a, b)
    return #a[1] > #b[1]
  end)
  for line in s:gmatch("[^\r\n]+") do
    if line:find("label_cc", 1, true) then
      for _, d in ipairs(def) do
        line = line:gsub(d[1]:gsub("%$", "%%$"), (d[2]:gsub("%%", "%%%%")))
      end
      line = line .. " x="
      local at = 1
      while true do
        local a, z, cc = line:find("label_cc(%d+)=", at)
        if not a then
          break
        end
        local text = line:sub(z + 1):match("^(.-)%s+[%w_]+=") or ""
        text = text:gsub("%s*<.*$", "")
        cc = tonumber(cc)
        if text ~= "" and not seen[cc] then
          seen[cc] = true
          o[#o + 1] = { cc, text }
        end
        at = z + 1
      end
    end
  end
  texts = { path = path, list = o }
  return o
end
function E.automatic(t, f)
  local s, l = scan(t, f), candidates(t, f)
  local pick = {}
  if f.key == "sfizz" then
    local g = { title = "Controls" }
    for _, q in ipairs(sfz_labels(sfz_file(t, f))) do
      local p = s.byname["Controller " .. q[1]]
      if p and #g < AUTO then
        g[#g + 1] = { label = q[2], curve = 1, maps = { E.describe(t, f, p[1]) } }
      end
    end
    if #g > 0 then
      return { g }
    end
  end
  if #l > AUTO then
    local w = {}
    for i, p in ipairs(l) do
      local n, v = s.name[p]:lower(), 0
      for _, q in ipairs(TELLING) do
        if n:find(q[1], 1, true) then
          v = v + q[2]
        end
      end
      w[i] = { p, v - i / 1000 }
    end
    table.sort(w, function(a, b)
      return a[2] > b[2]
    end)
    for _, q in ipairs(w) do
      if #pick >= AUTO then
        break
      end
      local _, _, dead = E.kind(t, f, q[1])
      if not dead then
        pick[#pick + 1] = q[1]
      end
    end
    table.sort(pick)
  else
    for _, p in ipairs(l) do
      local _, _, dead = E.kind(t, f, p)
      if not dead then
        pick[#pick + 1] = p
      end
    end
  end
  local g = { title = "Controls" }
  for i, p in ipairs(pick) do
    local m = E.describe(t, f, p)
    g[i] = { label = s.name[p], curve = 1, maps = { m } }
  end
  return #g > 0 and { g } or {}
end

-- the layout of a track
-- --------------------------------------------------------------------------------------------------------
-- {track, blocks = {{fx, guid, ..., source, def (the whole layout), groups = {{title, controls that
-- are shown}}}}}. A control that is shown: {id, label, kind, two (goes to both
-- sides), curve, maps = {{f, p, lo, hi, def, ...}}, at = {group, place in def}, block}
local function live_label(c, name)
  if not c.live then
    return c.label
  end
  local s = name
  if name:sub(1, #c.live) == c.live then
    s = name:sub(#c.live + 1)
  end
  s = s:gsub("^[%s:]+", ""):gsub("%s+$", ""):gsub("^%S+/%S+ (%S)", "%1")
  return s:find("%w") and s or s:find("[\x80-\xFF]") and s or nil
end
function E.layout(t)
  local L = { track = t, blocks = {} }
  if not alive(t) then
    return L
  end
  local chain = E.chain(t)
  local list = records(t, chain)
  L.chain = chain
  local by = {}
  for _, f in ipairs(chain) do
    by[f.guid] = f
  end
  for n, f in ipairs(chain) do
    local b = {}
    for k, v in pairs(f) do
      b[k] = v
    end
    b.groups, b.f = {}, f
    local online = f.state == "ok" or f.state == "bypassed"
    local own = record_of(list, f.guid) or elsewhere(t, f.guid, function()
      return true
    end)
    if own and #own.groups > 0 then
      b.source, b.def = "own", own.groups
    else
      if E.standard(f.key) then
        b.source, b.def = "standard", E.standard(f.key)
      elseif f.key == "reaeq" and online then
        b.source, b.def = "prepared", eq_groups(t, f)
      elseif prepared[f.key] then
        b.source, b.def = "prepared", prepared[f.key]
      else
        b.source, b.def = "automatic", online and E.automatic(t, f) or {}
      end
    end
    for gi, g in ipairs(b.def) do
      local shown = { title = g.title, at = gi }
      for ci, c in ipairs(g) do
        local q = {
          id = f.guid .. "/" .. gi .. "/" .. ci,
          label = c.label,
          curve = c.curve or 1,
          maps = {},
          at = { gi, ci },
          block = b,
          live = c.live,
        }
        for k, m in ipairs(c.maps) do
          local to = f
          if m.guid then
            to = by[m.guid]
          end
          local ok = to and (to.state == "ok" or to.state == "bypassed")
          local p = ok and E.find(t, to, m) or nil
          local x = { f = to, p = p, at = k }
          for a, v in pairs(m) do
            if x[a] == nil then
              x[a] = v
            end
          end
          q.maps[k] = x
          if p and not q.main then
            q.main = x
          end
        end
        local keep = true
        if q.main then
          local name = scan(t, q.main.f).name[q.main.p]
          q.label = live_label(c, name)
          if not q.label then
            keep = false
          end
          q.kind, q.two = c.kind, false
          local k, two, dead = E.kind(t, q.main.f, q.main.p)
          q.kind = q.kind or k
          q.two = q.kind == "knob" and two and #c.maps == 1 and q.main.lo == 0 and q.main.hi == 1
          if q.label == "" then
            q.label = name
          end
          if q.kind == "menu" then
            q.longest = ""
            for _, e in ipairs(E.steps(t, q.main.f.fx, q.main.p) or {}) do
              if #e.text > #q.longest then
                q.longest = e.text
              end
            end
          end
        else
          q.kind = c.kind or "knob"
          if q.label == "" then
            q.label = c.live and (c.live:gsub(":$", "")) or "Unmapped"
          end
          -- this version of the plug-in has no such parameter
          if online and b.source == "prepared" then
            keep = false
          end
          if not online and c.live then
            keep = false
          end
        end
        if keep then
          shown[#shown + 1] = q
        end
      end
      if #shown > 0 then
        b.groups[#b.groups + 1] = shown
      end
    end
    L.blocks[n] = b
  end
  return L
end
-- a text that changes when the layout has to be made again. Asked a few times per second, so it
-- only looks at what can change
function E.sign(t, L)
  if not alive(t) then
    return ""
  end
  local o = { own_text(t), E.version() }
  for _, f in ipairs(E.chain(t)) do
    o[#o + 1] = table.concat({ f.fx, f.guid, f.count, f.state, f.name }, " ")
    if f.key == "sfizz" and f.count > 3 then
      o[#o + 1] = sfz_file(t, f)
    end
    if f.key == "reaeq" and f.count > 3 then
      for i = 0, 31 do
        local ty = parm(t, f.fx, "BANDTYPE" .. i)
        if ty == "" then
          break
        end
        o[#o + 1] = ty .. "/" .. parm(t, f.fx, "BANDENABLED" .. i)
      end
    end
  end
  for _, b in ipairs(L and L.track == t and L.blocks or {}) do
    if E.there(t, b) then
      -- samplers name their knobs when a sound is loaded
      if b.source == "automatic" or b.key == "reaeq" then
        local s = scan(t, b.f)
        local n = 0
        for p = 0, b.count - 1 do
          if n >= 64 then
            break
          end
          if not (s.name[p] or ""):lower():find("midi cc", 1, true) then
            n = n + 1
            local _, q = r.TrackFX_GetParamName(t, b.fx, p, "")
            if q ~= s.name[p] then
              o[#o + 1] = p .. "=" .. q
              b.stale = true
            end
          end
        end
      else
        for _, g in ipairs(b.def) do
          for _, c in ipairs(g) do
            if c.live and c.maps[1] then
              local p = E.find(t, b.f, c.maps[1])
              if p then
                local _, q = r.TrackFX_GetParamName(t, b.fx, p, "")
                if q ~= scan(t, b.f).name[p] then
                  o[#o + 1] = p .. "=" .. q
                  b.stale = true
                end
              end
            end
          end
        end
      end
      if b.stale then
        E.forget(b.f)
      end
    end
  end
  return table.concat(o, "\n")
end

-- ReaEQ as a picture
-- ------------------------------------------------------------------------------------------------------------
-- {name, type, on, hz, db, level (it has a gain), freq, gain, q: controls as in a layout}, gain: the volume of all
local TYPE = {
  [0] = "Low Shelf",
  "High Shelf",
  "Bell",
  "Low Pass",
  "High Pass",
  "All Pass",
  "Notch",
  "Band Pass",
  "Bell",
  "Bell",
  "Bell",
}
function E.bands(t, b) -- b: a plug-in of E.chain or a block of a layout
  local o, s = {}, scan(t, b.f or b)
  local function c(p, label, i)
    local m = E.describe(t, b.f or b, p)
    m.f, m.p = b.f or b, p
    if label:find("Gain") or label:find("Volume") then
      m.def = 0.5
    end
    return {
      id = b.guid .. "/eq" .. p,
      label = label,
      kind = "knob",
      curve = 1,
      maps = { m },
      main = m,
      block = b,
      band = i,
    }
  end
  local n = 0
  while (s.name[n * 3] or ""):find("^Freq") and s.ident[n * 3 + 2] do
    n = n + 1
  end
  for i = 1, n do
    local p = (i - 1) * 3
    local _, ty = r.TrackFX_GetNamedConfigParm(t, b.fx, "BANDTYPE" .. i - 1)
    local _, e = r.TrackFX_GetNamedConfigParm(t, b.fx, "BANDENABLED" .. i - 1)
    ty = tonumber(ty) or 8
    local name = TYPE[ty] or "Band"
    local q = {
      name = name,
      type = ty,
      on = e ~= "0",
      level = ty <= 2 or ty >= 7,
      freq = c(p, name .. " Frequency", i),
      gain = c(p + 1, name .. " Gain", i),
      q = c(p + 2, name .. " Bandwidth", i),
    }
    q.hz = number_of(E.text(t, b.fx, p), "hz") or 1000
    q.db = number_of(E.text(t, b.fx, p + 1), "db") or 0
    q.wide = number_of(E.text(t, b.fx, p + 2), "") or 1
    o[i] = q
  end
  if (s.name[n * 3] or ""):find("Gain") then
    o.gain = c(n * 3, "EQ Volume")
    o.db = number_of(E.text(t, b.fx, n * 3), "db") or 0
  end
  return o
end
-- gain in dB at n places from 20 Hz to 20 kHz. Formulas: Audio EQ Cookbook by R. Bristow-Johnson,
-- the same as for the small picture in the inspector
local curves = {}
function E.response(t, b, n)
  local bands = E.bands(t, b)
  local key = { n, b.count }
  for _, q in ipairs(bands) do
    key[#key + 1] = ("%d %s %.6f %.6f %.6f"):format(q.type, q.on, q.hz, q.db, q.wide)
  end
  key[#key + 1] = bands.db or 0
  key = table.concat(key, "/")
  local old = curves[b.guid]
  if old and old.key == key then
    return old
  end
  local o, SR = { key = key }, 96000
  for k = 1, n do
    local w = 2 * math.pi * 20 * 1000 ^ ((k - 1) / (n - 1)) / SR
    local sum = max(-150, bands.db or 0)
    local c1, c2 = math.cos(w), math.cos(2 * w)
    for _, q in ipairs(bands) do
      if q.on then
        local z = q.z
        if not z then
          local ty, w0 = q.type, 2 * math.pi * min(q.hz, SR * 0.49) / SR
          local g = max(-150, q.db)
          local A, cs, sn = 10 ^ (g / 40), math.cos(w0), math.sin(w0)
          local x = math.log(2) / 2 * max(0.01, q.wide) * w0 / sn
          local al = sn * (math.exp(x) - math.exp(-x)) / 2
          local b0, b1, b2, a0, a1, a2
          -- shelves
          if ty == 0 or ty == 1 then
            local s, v = ty == 0 and 1 or -1, 2 * math.sqrt(A) * al
            b0, b1, b2 =
              A * ((A + 1) - s * (A - 1) * cs + v),
              s * 2 * A * ((A - 1) - s * (A + 1) * cs),
              A * ((A + 1) - s * (A - 1) * cs - v)
            a0, a1, a2 =
              (A + 1) + s * (A - 1) * cs + v,
              s * -2 * ((A - 1) + s * (A + 1) * cs),
              (A + 1) + s * (A - 1) * cs - v
          elseif ty == 3 then
            b0, b1, b2, a0, a1, a2 = (1 - cs) / 2, 1 - cs, (1 - cs) / 2, 1 + al, -2 * cs, 1 - al
          elseif ty == 4 then
            b0, b1, b2, a0, a1, a2 = (1 + cs) / 2, -(1 + cs), (1 + cs) / 2, 1 + al, -2 * cs, 1 - al
          elseif ty == 6 then
            b0, b1, b2, a0, a1, a2 = 1, -2 * cs, 1, 1 + al, -2 * cs, 1 - al
          elseif ty == 7 then
            local v = 10 ^ (g / 20)
            b0, b1, b2, a0, a1, a2 = al * v, 0, -al * v, 1 + al, -2 * cs, 1 - al
          elseif ty ~= 5 and ty ~= 10 then
            b0, b1, b2, a0, a1, a2 =
              1 + al * A, -2 * cs, 1 - al * A, 1 + al / A, -2 * cs, 1 - al / A
          end
          z = b0
              and {
                b0 * b0 + b1 * b1 + b2 * b2,
                2 * (b0 * b1 + b1 * b2),
                2 * b0 * b2,
                a0 * a0 + a1 * a1 + a2 * a2,
                2 * (a0 * a1 + a1 * a2),
                2 * a0 * a2,
              }
            or { 1, 0, 0, 1, 0, 0 }
          q.z = z
        end
        sum = sum
          + 10
            * math.log(
              max(z[1] + z[2] * c1 + z[3] * c2, 1e-12) / max(z[4] + z[5] * c1 + z[6] * c2, 1e-12),
              10
            )
      end
    end
    o[k] = sum
  end
  curves[b.guid] = o
  return o
end

-- turning
-- ------------------------------------------------------------------------------------------------------------------------
local function to_param(c, m, x)
  x = max(0, min(1, x))
  if c.curve ~= 1 then
    x = x ^ c.curve
  end
  return m.lo + (m.hi - m.lo) * x
end
local function from_param(c, m, v)
  if m.hi == m.lo then
    return 0
  end
  local x = max(0, min(1, (v - m.lo) / (m.hi - m.lo)))
  if c.curve ~= 1 then
    x = x ^ (1 / c.curve)
  end
  return x
end
-- place of the control from 0 to 1, nil: it has nothing to turn
function E.get(t, c)
  local m = c.main
  if not m then
    return nil
  end
  return from_param(c, m, E.raw(t, m))
end
local function asleep_at(t, f, ident)
  local w = wakes[f.key] and wakes[f.key][ident]
  if not w then
    return false
  end
  where(t, f, 0)
  local l = looks[f.guid]
  return l and l.raw.asleep and l.raw.asleep[w] and w or false
end
-- why nobody hears this control now, because another parameter is off. nil: it is heard, as far as is known
function E.asleep(t, c)
  local m = c.main
  local list = m and needs[m.f.key] and needs[m.f.key][tail(m.ident)]
  if not list or not E.there(t, m.f) then
    return nil
  end
  local by = scan(t, m.f).byident
  for _, q in ipairs(list) do
    local ok = false
    for i = 2, #q do
      local id, how, limit = q[i][1], q[i][2], q[i][3]
      if id == "awake" then
        ok = true
        for w in pairs(wakes[m.f.key]) do
          if asleep_at(t, m.f, w) then
            ok = false
          end
        end
      else
        local p = by[id]
        local v = p and where(t, m.f, p)
        if
          not v
          or how == ">" and v > limit + 1e-3
          or how == "<" and v < limit - 1e-3
          or how == "~" and abs(v - limit) > 1e-3
        then
          ok = true
        end
      end
    end
    if not ok then
      return q[1]
    end
  end
  return nil
end
function E.raw(t, m)
  local v = where(t, m.f, m.p)
  return v
end
-- the text below the control, x: for this place instead of the present one
function E.shown(t, c, x)
  local m = c.main
  if not m then
    return ""
  end
  if not x and E.unknown(t, c) then
    return "?"
  end
  return E.text(t, m.f.fx, m.p, x and to_param(c, m, x) or LATE[m.f.key] and E.raw(t, m) or nil)
end
-- turns all that belong to it; false when one of the plug-ins is gone
function E.set(t, c, x)
  local any = false
  for _, m in ipairs(c.maps) do
    if m.p and E.there(t, m.f) then
      any = true
      local v = to_param(c, m, x)
      if not m.on or E.raw(t, m) < 1e-6 then
        put_at(t, m.f, m.p, v)
      end
    end
  end
  return any
end
function E.release(t, c)
  for _, m in ipairs(c.maps) do
    if m.p and E.there(t, m.f) then
      r.TrackFX_EndParamEdit(t, m.f.fx, m.p)
    end
  end
end
function E.normal(t, c) -- where Alt-click puts it
  local m = c.main
  if not m then
    return nil
  end
  if m.def then
    return from_param(c, m, m.def)
  end
  if c.two then
    return 0.5
  end
  local b = E.base(m)
  return b and from_param(c, m, b) or nil
end
-- REAPER writes automation now, and makes the undo step for it itself
function E.writing(t, proj)
  local g = r.GetGlobalAutomationOverride()
  local mode = g >= 0 and g < 6 and g or r.GetTrackAutomationMode(t)
  return mode >= 2 and mode <= 4 and r.GetPlayStateEx(proj or 0) & 1 == 1
end
-- in Trim and Read a line with points decides: what a knob sends is not heard, or only until the
-- line is played. Then the name of the mode
function E.held(t, c)
  local g = r.GetGlobalAutomationOverride()
  local mode = g >= 0 and g < 6 and g or g == 6 and -1 or r.GetTrackAutomationMode(t)
  if mode ~= 0 and mode ~= 1 then
    return nil
  end
  for _, m in ipairs(c.maps) do
    if m.p and E.there(t, m.f) then
      local e = r.GetFXEnvelope(t, m.f.fx, m.p, false)
      if
        e
        and r.CountEnvelopePoints(e) > 0
        and select(2, r.GetSetEnvelopeInfo_String(e, "ACTIVE", "", false)) == "1"
      then
        return mode == 0 and "Trim" or "Read"
      end
    end
  end
  return nil
end
-- one undo step. REAPER adds a step of its own ("Edit FX parameter") half a second after the last
-- change of a parameter, but only when nobody was faster
function E.step(t, name, proj)
  if E.writing(t, proj) then
    return
  end
  settle(t)
  local n = t == r.GetMasterTrack(proj or 0) and -1
    or floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")) - 1
  r.Undo_OnStateChangeEx2(proj or 0, "ReaPertino: " .. name, n < 0 and -1 or 2, n)
end
-- a turn that lasts: a knob, a point of the equalizer, the wheel. It remembers its project, its
-- strip and its plug-ins, so it can be ended there whatever is shown by then.
-- A turn without its end is bad: REAPER goes on writing automation until Stop
-- list: controls. -> {t, name, list = {{c, at = place at the start, now = the present one}}}
function E.begin(t, name, list)
  local g = { t = t, proj = r.EnumProjects(-1), name = name, list = {}, from = {} }
  for i, c in ipairs(list) do
    local x = E.get(t, c)
    g.list[i] = { c = c, at = x, now = x }
    for _, m in ipairs(c.maps) do
      if m.p and E.there(t, m.f) then
        g.from[#g.from + 1] = { c = c, m = m, guid = m.f.guid, p = m.p, v = E.raw(t, m) }
      end
    end
  end
  return g
end
-- control i of it to this place. Nothing is sent before it moves for the first time. false: its
-- plug-in is gone
function E.turn(g, i, x)
  local q = g.list[i]
  if x == q.now then
    return true
  end
  if not g.moved then
    g.moved = true
    for _, w in ipairs(g.list) do
      E.remember(g.t, w.c)
    end
  end
  q.now, q.sent, g.set = x, true, r.time_precise()
  return E.again(g, i)
end
-- sends control i, or all that were moved: REAPER takes half a second of rest for the end and makes
-- an undo step
function E.again(g, i)
  local ok = true
  for k, q in ipairs(g.list) do
    if q.sent and (not i or i == k) then
      if q.now ~= q.at then
        ok = E.set(g.t, q.c, q.now) and ok
      -- where it was before: exactly there, also when that was beyond its range
      else
        local any = false
        for _, w in ipairs(g.from) do
          if w.c == q.c and E.there(g.t, w.m.f) then
            put_at(g.t, w.m.f, w.p, w.v)
            any = true
          end
        end
        ok = any and ok
      end
    end
  end
  g.set = r.time_precise()
  return ok
end
-- the end, with one step when something stands elsewhere now
function E.finish(g)
  if not g or g.done then
    return
  end
  g.done = true
  if not g.moved then
    return
  end
  if r.EnumProjects(-1) ~= g.proj then
    local i, open = 0, false
    while true do
      local p = r.EnumProjects(i)
      if not p then
        break
      end
      open = open or p == g.proj
      i = i + 1
    end
    if not open then
      return
    end
  end
  local any, home = false, r.ValidatePtr2(g.proj, g.t, "MediaTrack*")
  local function find(guid) -- where the plug-in is now: it may have moved
    for i = -2, r.CountTracks(g.proj) - 1 do
      local t
      if i == -2 then
        t = home and g.t
      elseif i == -1 then
        t = r.GetMasterTrack(g.proj)
      else
        t = r.GetTrack(g.proj, i)
      end
      if t and guids(t):find(guid, 1, true) then
        for _, f in ipairs(E.chain(t)) do
          if f.guid == guid then
            return t, f.fx
          end
        end
      end
    end
  end
  local where_to
  for _, w in ipairs(g.from) do
    local t, fx = home and g.t, w.m.f.fx
    if not t or r.TrackFX_GetFXGUID(t, fx) ~= w.guid then
      t, fx = find(w.guid)
    end
    if t and fx then
      r.TrackFX_EndParamEdit(t, fx, w.p)
      if abs(r.TrackFX_GetParamNormalized(t, fx, w.p) - w.v) > 1e-7 then
        any = true
        where_to = where_to or t
      end
    end
  end
  if any then
    E.step(where_to, g.name, g.proj)
  end
end
-- one turn that is over at once, with its step. false: it was there already
function E.jump(t, c, x)
  if E.held(t, c) then
    return false
  end
  local v = {}
  for i, m in ipairs(c.maps) do
    if m.p and E.there(t, m.f) then
      v[i] = E.raw(t, m)
    end
  end
  local same = true
  for i, m in ipairs(c.maps) do
    if v[i] and abs(to_param(c, m, x) - v[i]) > 1e-7 then
      same = false
    end
  end
  if same then
    return false
  end
  E.remember(t, c)
  if not E.set(t, c, x) then
    return false
  end
  -- Diva answers with the old value for a moment
  local any = false
  for i, m in ipairs(c.maps) do
    if v[i] and (abs(E.raw(t, m) - v[i]) > 1e-7 or abs(to_param(c, m, x) - v[i]) > 0.05) then
      any = true
    end
  end
  E.release(t, c)
  if any then
    E.step(t, c.label)
  end
  return any
end
function E.pick(t, c, v) -- a named step: the value of the parameter itself
  local m = c.main
  if not m or m.hi == m.lo then
    return false
  end
  local name = v > 0.006
    and not E.held(t, c)
    and E.there(t, m.f)
    and asleep_at(t, m.f, tail(m.ident))
  if name then
    local new = LATE[m.f.key].wake(state_of(t, m.f), name, v)
    if new then
      E.remember(t, c)
      r.TrackFX_SetNamedConfigParm(t, m.f.fx, "vst_chunk", SND.encode(new))
      looks[m.f.guid] = nil
      -- the plug-in takes it a moment later. A step before that finds nothing new, and then Undo
      -- would take back something else
      local till = r.time_precise() + 0.3
      repeat
        local q = LATE[m.f.key].read(state_of(t, m.f)).asleep
      until not (q and q[name]) or r.time_precise() > till
      E.step(t, c.label)
      return true
    end
  end
  return E.jump(t, c, from_param(c, m, v))
end

-- compare: the sound before the first knob was turned here
-- ------------------------------------------------------------------------
-- GUID -> {values = {number -> value before}, changed = {number -> value with the change, kept
-- while the old sound is heard}, sample = {{number, value}}}
local before = {}
-- a preset or another sound was loaded since then: more than a third of the parameters that were
-- not turned here stand elsewhere. Then the old values mean nothing
local function other_sound(t, f, b)
  local n, moved = 0, 0
  for _, q in ipairs(b.sample) do
    if b.values[q[1]] == nil then
      n = n + 1
      if abs(where(t, f, q[1]) - q[2]) > 1e-4 then
        moved = moved + 1
      end
    end
  end
  return n >= 3 and moved * 3 > n
end
function E.base(m)
  local b = before[m.f.guid]
  return b and b.values[m.p]
end
function E.remember(t, c) -- called before a control moves
  for _, m in ipairs(c.maps) do
    if m.p and E.there(t, m.f) then
      local b = before[m.f.guid]
      if not b or b.count ~= m.f.count or other_sound(t, m.f, b) then
        b = { values = {}, changed = {}, count = m.f.count, sample = {} }
        before[m.f.guid] = b
        local l = candidates(t, m.f)
        for i = 1, #l, max(1, #l // 24) do
          b.sample[#b.sample + 1] = { l[i], (where(t, m.f, l[i])) }
        end
      end
      if b.values[m.p] == nil then
        b.values[m.p] = E.raw(t, m)
      end
      -- it gets a new value; those of the other knobs stay
      b.changed[m.p] = nil
    end
  end
end
local function each_edit(t, L, fn)
  for _, b in ipairs(L.blocks) do
    local e = before[b.guid]
    if
      e
      and e.count == b.count
      and E.there(t, b)
      and b.state ~= "offline"
      and not other_sound(t, b, e)
    then
      for p, v in pairs(e.values) do
        fn(b, p, v, e.changed, (where(t, b, p)))
      end
    end
  end
end
-- "" nothing was turned, "edited", or "before" while the old sound is heard and there is another one to go back to
function E.compare_state(t, L)
  local o = ""
  each_edit(t, L, function(_, p, v, changed, now)
    if abs(now - v) > 1e-4 then
      o = "edited"
    elseif o == "" and changed[p] and abs(changed[p] - v) > 1e-4 then
      o = "before"
    end
  end)
  return o
end
function E.compare(t, L) -- to the old sound and back, each is one step
  local state = E.compare_state(t, L)
  if state == "" then
    return false
  end
  local list = {}
  each_edit(t, L, function(b, p, v, changed, now)
    if state == "before" then
      if changed[p] then
        list[#list + 1] = { b, p, changed[p] }
      end
    elseif abs(now - v) > 1e-4 then
      changed[p] = now
      list[#list + 1] = { b, p, v }
    end
  end)
  for _, q in ipairs(list) do
    put_at(t, q[1], q[2], q[3])
    r.TrackFX_EndParamEdit(t, q[1].fx, q[2])
  end
  E.step(t, state == "before" and "Compare: with the changes" or "Compare: before the changes")
  return true
end

-- own layouts
-- ----------------------------------------------------------------------------------------------------------------------
-- groups nil: back to the standard or prepared one. false when that changes nothing
local function store(t, b, groups)
  local chain = E.chain(t)
  local f
  for _, q in ipairs(chain) do
    if q.guid == b.guid then
      f = q
    end
  end
  if not f then
    return false
  end
  local new, old = {}, nil
  for _, q in ipairs(records(t, chain)) do
    if q.guid == f.guid then
      old = old or q
    else
      new[#new + 1] = q
    end
  end
  -- one plug-in has one record: what is left on the track where it was before goes
  elsewhere(t, f.guid, function(q, l)
    old = old or record_of(l, f.guid)
    local keep = {}
    for _, w in ipairs(l) do
      if w.guid ~= f.guid then
        keep[#keep + 1] = w
      end
    end
    write(q, keep, E.chain(q))
  end)
  if groups then
    new[#new + 1] = { guid = f.guid, key = f.key, groups = groups }
    if old then
      local x, y = {}, {}
      put(x, old.groups)
      put(y, groups)
      if table.concat(x, ";") == table.concat(y, ";") then
        return false
      end
    end
  elseif not old then
    return false
  end
  write(t, new, chain)
  return true
end
-- fn gets a copy of the whole layout and changes it; the result becomes the own layout of this
-- track. To be called inside U.change
function E.edit(t, b, fn)
  if not E.there(t, b) then
    return false
  end
  local groups = copy(b.def)
  if fn(groups) == false then
    return false
  end
  for i = #groups, 1, -1 do
    if #groups[i] == 0 then
      table.remove(groups, i)
    end
  end
  return store(t, b, groups)
end
function E.reset(t, b)
  if b.source ~= "own" then
    return false
  end
  return store(t, b, nil)
end
local function at(groups, c)
  local g = groups[c.at[1]]
  return g and g[c.at[2]]
end
E.at = at
function E.target(t, b, f, p) -- a parameter as a target of a control of block b
  local m = E.describe(t, f, p)
  if not m then
    return nil
  end
  if f.guid ~= b.guid then
    m.guid, m.key = f.guid, f.key
  end
  return m
end
-- target k of control c becomes this parameter; k one more than there are: another one
function E.assign(t, c, k, f, p)
  return E.edit(t, c.block, function(gs)
    local d = at(gs, c)
    local m = E.target(t, c.block, f, p)
    if not d or not m then
      return false
    end
    if #d.maps >= 8 and k > #d.maps then
      return false
    end
    local old = d.maps[k]
    if old and old.ident == m.ident and old.guid == m.guid then
      return false
    end
    d.maps[min(k, #d.maps + 1)] = m
    -- a new meaning: its name and kind are those of the parameter
    if #d.maps == 1 then
      d.label, d.live, d.kind, d.curve = "", nil, nil, 1
    end
  end)
end
-- a new control at the end of a group; group nil: in one called "My Controls"
function E.add_control(t, b, f, p, group)
  local n, id = 0, nil
  for _, g in ipairs(b.def) do
    n = n + #g
  end
  if n >= MOST then
    return false, "There is room for " .. MOST .. " controls per plug-in."
  end
  return E.edit(t, b, function(gs)
    local m = E.target(t, b, f, p)
    if not m then
      return false
    end
    local g = group and gs[group]
    if not g then
      for _, q in ipairs(gs) do
        if q.title == "My Controls" then
          g = q
        end
      end
    end
    if not g then
      g = { title = "My Controls" }
      gs[#gs + 1] = g
    end
    g[#g + 1] = { label = "", curve = 1, maps = { m } }
  end)
end

-- learn: the parameter that is moved next in a plug-in window
-- ----------------------------------------------------------------------
-- track, number of the plug-in, number of the parameter
function E.touched()
  local ok, tr, it, _, fx, p = r.GetTouchedOrFocusedFX(0)
  if not ok or it >= 0 or not fx or fx < 0 or p < 0 then
    return nil
  end
  -- input effects
  if fx & 0x1000000 ~= 0 then
    return nil
  end
  return tr < 0 and r.GetMasterTrack(0) or r.GetTrack(0, tr), fx, p
end
function E.listen()
  local t, fx, p = E.touched()
  return { t, fx, p, t and r.TrackFX_GetParamNormalized(t, fx, p) }
end
-- the same three when something was moved since then
function E.heard(s)
  local t, fx, p = E.touched()
  if not t then
    return nil
  end
  if
    t == s[1]
    and fx == s[2]
    and p == s[3]
    and abs(r.TrackFX_GetParamNormalized(t, fx, p) - (s[4] or 0)) < 1e-6
  then
    return nil
  end
  return t, fx, p
end

-- automation lines
-- ------------------------------------------------------------------------------------------------------------------
function E.line(t, c)
  local m = c.main
  if not m or not E.there(t, m.f) then
    return nil
  end
  local e = r.GetFXEnvelope(t, m.f.fx, m.p, false)
  return e and e or nil
end
function E.line_shown(e)
  local _, s = r.GetSetEnvelopeInfo_String(e, "VISIBLE", "", false)
  return s == "1"
end
function E.toggle_line(t, c) -- shows or hides it; made when there is none
  local m = c.main
  if not m or not E.there(t, m.f) then
    return false
  end
  local e = r.GetFXEnvelope(t, m.f.fx, m.p, false)
  local new = not e
  if new then
    e = r.GetFXEnvelope(t, m.f.fx, m.p, true)
    if not e then
      return false
    end
  end
  local on = new or not E.line_shown(e)
  if on then
    r.GetSetEnvelopeInfo_String(e, "ACTIVE", "1", true)
  end
  r.GetSetEnvelopeInfo_String(e, "VISIBLE", on and "1" or "0", true)
  r.TrackList_AdjustWindows(false)
  return true
end
return E
