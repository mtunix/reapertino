-- A MIDI region that shows only a part of its notes (shortened, or its left edge moved) and is
-- looped with L: Logic repeats what is seen, REAPER everything that is
-- in it. So the hidden notes are taken out while the region is looped and wait in the region
-- (P_EXT:reapertino_loop_notes); when the loop is switched off they come back.
-- Used by L.toggle_loop in reapertino_core.lua and by the inspector.
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local N = {}
local KEY = "P_EXT:reapertino_loop_notes"
-- bytes of MIDI; larger ones are looped as REAPER does it
local MOST = 3000000

local ABC = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local function pack(s)
  local o = {}
  for i = 1, #s, 3 do
    local a, b, c = s:byte(i, i + 2)
    local v = a << 16 | (b or 0) << 8 | (c or 0)
    for k = 0, (c and 3 or b and 2 or 1) do
      local n = v >> (18 - 6 * k) & 63
      o[#o + 1] = ABC:sub(n + 1, n + 1)
    end
  end
  return table.concat(o)
end
local function unpack64(s)
  local at, o = {}, {}
  for i = 1, 64 do
    at[ABC:byte(i)] = i - 1
  end
  for i = 1, #s, 4 do
    local v, n = 0, math.min(4, #s - i + 1)
    for k = 0, 3 do
      v = v << 6 | (k < n and at[s:byte(i + k)] or 0)
    end
    o[#o + 1] = string.char(v >> 16 & 255, v >> 8 & 255, v & 255):sub(1, n - 1)
  end
  return table.concat(o)
end
-- events as {place, flag, bytes, partner = the end of this note or its beginning}; the last one
-- marks the end of the source
local function events(buf)
  local l, i, t, open = {}, 1, 0, {}
  while i <= #buf do
    local d, f, m
    d, f, m, i = string.unpack("<i4Bs4", buf, i)
    t = t + d
    local e = { t, f, m }
    l[#l + 1] = e
    local s = #m == 3 and m:byte(1) or 0
    local k = (s & 15) << 8 | (m:byte(2) or 0)
    if s >> 4 == 9 and m:byte(3) > 0 then
      e.on = true
      open[k] = open[k] or {}
      table.insert(open[k], e)
    elseif s >> 4 == 8 or s >> 4 == 9 then
      e.off = true
      local q = open[k] and table.remove(open[k], 1)
      if q then
        q.partner = e
        e.partner = q
      end
    end
  end
  return l
end
local function text(l, stop) -- l may be in any order, ends of notes go first
  for i, e in ipairs(l) do
    e.i = i
  end
  table.sort(l, function(a, b)
    if a[1] ~= b[1] then
      return a[1] < b[1]
    end
    if (a.off or false) ~= (b.off or false) then
      return a.off or false
    end
    return a.i < b.i
  end)
  local o, t = {}, 0
  for _, e in ipairs(l) do
    o[#o + 1] = string.pack("<i4Bs4", e[1] - t, e[2], e[3])
    t = e[1]
  end
  o[#o + 1] = string.pack("<i4Bs4", math.max(0, stop[1] - t), stop[2], stop[3])
  return table.concat(o)
end
-- what begins from a up to b, counted from a; notes end at b at the latest
local function inside(buf, a, b)
  local l, o = events(buf), {}
  local stop = table.remove(l)
  for _, e in ipairs(l) do
    if e.on then
      local q = e.partner
      if e[1] >= a and e[1] < b then
        o[#o + 1] = { e[1] - a, e[2], e[3], on = true }
        o[#o + 1] = {
          (q and math.min(q[1], b) or b) - a,
          q and q[2] or e[2],
          q and q[3] or string.char(0x80 | e[3]:byte(1) & 15) .. e[3]:sub(2, 2) .. "\0",
          off = true,
        }
      end
    elseif not e.off and e[1] >= a and e[1] < b then
      o[#o + 1] = { e[1] - a, e[2], e[3] }
    end
  end
  return text(o, { b - a, stop[2], stop[3] })
end
-- before the region is looped: only what it shows is left. it is the only selected region. Returns
-- the take, its pointer may be a new one
function N.cut(it, tk)
  local src = r.GetMediaItemTake_Source(tk)
  while src and r.GetMediaSourceParent(src) do
    src = r.GetMediaSourceParent(src)
  end
  local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
  local l = r.GetMediaItemInfo_Value(it, "D_LENGTH")
  local function range()
    return math.floor(r.MIDI_GetPPQPosFromProjTime(tk, p) + 0.5),
      math.floor(r.MIDI_GetPPQPosFromProjTime(tk, p + l) + 0.5)
  end
  local ok, buf = r.MIDI_GetAllEvts(tk)
  if not ok or #buf < 12 or #buf > MOST then
    return tk
  end
  -- everything is seen, or it repeats already
  local a, b = range()
  local all = events(buf)
  if a < 0 or b > all[#all][1] + 1 or a == 0 and b >= all[#all][1] - 1 then
    return tk
  end
  -- its own notes: those of a .mid file and of other aliases stay as they are
  if src and r.GetMediaSourceFileName(src) ~= "" then
    r.Main_OnCommand(40684, 0)
  else
    r.Main_OnCommand(41613, 0)
  end
  tk = r.GetActiveTake(it)
  ok, buf = r.MIDI_GetAllEvts(tk)
  a, b = range()
  local off = r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS")
  r.MIDI_SetAllEvts(tk, inside(buf, a, b))
  r.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", 0)
  r.GetSetMediaItemInfo_String(it, KEY, string.format("%d %d %.14f ", a, b, off) .. pack(buf), true)
  return tk
end
-- the loop is off again: the hidden notes come back around what the region holds now
function N.restore(it)
  local _, s = r.GetSetMediaItemInfo_String(it, KEY, "", false)
  if s == "" then
    return
  end
  r.GetSetMediaItemInfo_String(it, KEY, "", true)
  local a, b, off, old = s:match("^(%d+) (%d+) (%S+) (%S+)$")
  local tk = r.GetActiveTake(it)
  if not a or not tk or not r.TakeIsMIDI(tk) then
    return
  end
  a, b, off, old = tonumber(a), tonumber(b), tonumber(off), unpack64(old)
  local ok, now = r.MIDI_GetAllEvts(tk)
  if not ok then
    return
  end
  if now ~= inside(old, a, b) then -- edited in the meantime
    local l, o = events(old), {}
    local stop = table.remove(l)
    for _, e in ipairs(l) do
      local at = e.off and e.partner and e.partner[1] or e[1]
      if at < a or at >= b then
        o[#o + 1] = e
      end
    end
    l = events(now)
    table.remove(l)
    for _, e in ipairs(l) do
      o[#o + 1] = { e[1] + a, e[2], e[3], on = e.on, off = e.off }
    end
    old = text(o, stop)
  end
  r.MIDI_SetAllEvts(tk, old)
  r.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", off)
end
function N.forget(it)
  r.GetSetMediaItemInfo_String(it, KEY, "", true)
end
return N
