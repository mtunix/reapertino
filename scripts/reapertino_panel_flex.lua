-- Flex: the timing of an audio region. It shows how early or late each hit is, and moves the hits
-- by hand or by quantize. Drawn with reapertino_ui.lua.
--
-- Who finds the hits: reapertino_flex_ear.lua. Where each one goes and which stretch markers that
-- makes: reapertino_flex_engine.lua. This file is only the window.
--
-- It shows the selected audio region, or the one under the playhead on the selected track, with all
-- that belong to it: F.sets of the engine decides that. When several
-- such sets are selected it shows one of them; the settings change all of them, the hand only the
-- shown one. While a slider or a line is dragged everything shows what will come, and nothing is
-- written; the release writes it as one undo step, Escape takes it back.
-- The picture (ruler, waveform, lines) is kept as an image of its own and painted again only when
-- something in it changes. What the mouse touches lies over it, and
-- the playhead is drawn straight on the window: while the project plays the finished page is only
-- copied where the line was.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local F = dofile(HERE .. "reapertino_flex_engine.lua")
local ear = dofile(HERE .. "reapertino_flex_ear.lua")
local C, M, px = U.c, U.mouse, U.px
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs
local EXT = "ReaPertino"
U.em = true
-- gfx pictures: the page of reapertino_ui.lua, our own picture
local PAGE, CANVAS = 2, 3
local function setting(name, v)
  if v ~= nil then
    r.SetExtState(EXT, "flex_" .. name, tostring(v), true)
  end
  return r.GetExtState(EXT, "flex_" .. name)
end
local function flag(name, default)
  local v = setting(name)
  if v == "" then
    return default
  end
  return v == "1"
end
local see = {
  side = flag("side", true),
  catch = flag("catch", true),
  snap = flag("snap", true),
  numbers = flag("numbers", true),
  ghosts = flag("ghosts", true),
}
local function switch(name)
  see[name] = not see[name]
  setting(name, see[name] and 1 or 0)
  U.dirty = true
end
local snap_grid = setting("snap_grid") -- "": the same as Quantize
local say = U.say

-- what is shown
-- ---------------------------------------------------------------------------------------------------------------------
local doc -- the regions as the engine reads them
local why = "Select an audio region to see its timing." -- why there is none
-- for each member: job of the ear, name, colour, the part of the waveform we have
local lanes = {}
local ready, percent = false, 0 -- all is heard; how far the ear is
-- the hits that count; where they go. While Flex is off the plan is the base itself
local hits, plan
-- the regions sound otherwise than the plan: they were moved, or the tempo changed
local stale
local index = {} -- [key of a point] = its number in the plan
local serial = 0 -- goes up with each new plan, for the picture
-- a change that is not written yet: {name, set, hand = as they were, plan = the one to start from,
-- changed, nudge}
local work
-- what the mouse does: {kind = "move", "band", "seek", "slider", "zoom"}
local S
-- keys of the selected points; the one the arrow keys start from
local sel, last = {}, nil
-- time at the left edge, pixels in a second, the whole region is shown
local v0, pps, fit = 0, 100, true
-- the project of the region; its signature; which regions these are
local proj, seen, known
-- what is selected, as the engine sorts it: a list of lists of regions
local sets
-- one entry for each of them: {set, lead, doc, lanes, ready, no = why it cannot be flexed, due =
-- read it again}; the one that is shown
local all, shown = {}, 1
-- which regions are selected; how many sets the ear has not heard yet
local picked, rest = "", 0
-- [who a take is] = its lane, so that nothing is heard twice
local jobs = {}
-- a command that came while the ear was still busy: {id, fn, name, of = these sounds}. It is for
-- what is selected now, in this project
local soon
-- the banner of this region was closed; why nothing can be changed
local calm, blocked
local G = {} -- sizes of this pass
-- functions that draw, and others that need no name of their own
local D = {}
local function alive(p, kind)
  return p and r.ValidatePtr2(0, p, kind)
end
local function playing()
  return r.GetPlayState() & 1 == 1
end
local function here()
  return playing() and r.GetPlayPosition2() or r.GetCursorPosition()
end
local function copy(t)
  if type(t) ~= "table" then
    return t
  end
  local o = {}
  for k, v in pairs(t) do
    o[k] = copy(v)
  end
  return o
end
local function round(v)
  return floor(v + 0.5)
end
local function item(it, k)
  return r.GetMediaItemInfo_Value(it, k)
end
local function audio(it)
  local tk = r.GetActiveTake(it)
  return tk and not r.TakeIsMIDI(tk) and r.GetMediaItemTake_Source(tk) and tk or nil
end
local function find_track()
  local t = r.GetLastTouchedTrack()
  if not (alive(t, "MediaTrack*") and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack2(0, 0, false)
  end
  return t
end

-- what the panel is for now, a list of sets. Without any: nil and a sentence
local function target()
  -- many hundred regions: to ask each one 16 times a second is too much. As long as nothing
  -- happened in the project, twice a second is enough. A command always asks
  local n, count, time =
    r.CountSelectedMediaItems(0), r.GetProjectStateChangeCount(0), r.time_precise()
  if
    n > 100
    and sets
    and not D.sure
    and n == D.many
    and count == D.count
    and time < D.time + 0.6
  then
    return sets
  end
  D.many, D.count, D.time = n, count, time
  local l = {}
  for i = 0, n - 1 do
    l[#l + 1] = r.GetSelectedMediaItem(0, i)
  end
  if #l == 0 then
    local t, p = find_track(), here() + 1e-7
    -- fixed lanes: only a lane that is heard
    local fixed = t and r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 2
    if t then
      for i = 0, r.CountTrackMediaItems(t) - 1 do
        local it = r.GetTrackMediaItem(t, i)
        local a = item(it, "D_POSITION")
        if a > p then
          break
        end
        if
          a + item(it, "D_LENGTH") > p
          and not (fixed and item(it, "C_LANEPLAYS") == 0)
          and (audio(it) or not l[1])
        then
          l[1] = it
        end
      end
    end
  end
  local new, no = F.sets(l)
  D.no = no
  if #new == 0 then
    return nil, no or "Select an audio region to see its timing."
  end
  return new
end
-- which sound this is. The addresses alone do not tell: REAPER gives those of a deleted region to the next one
local function who(tk)
  local src = r.GetMediaItemTake_Source(tk)
  local s = src
  while s do
    local up = r.GetMediaSourceParent(s)
    if not up then
      break
    end
    s = up
  end
  return table.concat(
    {
      tostring(tk),
      tostring(src),
      select(2, r.GetSetMediaItemTakeInfo_String(tk, "GUID", "", false)),
      s and r.GetMediaSourceFileName(s, "") or "",
      src and r.GetMediaSourceLength(src) or 0,
    },
    " "
  )
end
-- a text with all that is shown of these regions. Their markers are read only when the project has
-- changed, and now and then
local deep, deep_count, deep_time, deep_for = "", nil, 0, nil
local function sign(list)
  if type(list) ~= "table" then
    return ""
  end
  -- what REAPER has locked
  local o, names = { tostring(list.frozen) }, {}
  for i, id in ipairs({ 1135, 40576, 41854 }) do
    o[i + 1] = r.GetToggleCommandState(id)
  end
  for i, it in ipairs(list) do
    local tk = r.GetActiveTake(it)
    local t = r.GetMediaItemTrack(it)
    o[#o + 1] = string.format(
      "%s %s %.9g %.9g %.9g %.9g %g %g %g %d %d",
      tostring(it),
      who(tk),
      item(it, "D_POSITION"),
      item(it, "D_LENGTH"),
      r.GetMediaItemTakeInfo_Value(tk, "D_PLAYRATE"),
      r.GetMediaItemTakeInfo_Value(tk, "D_STARTOFFS"),
      item(it, "C_LOCK"),
      item(it, "B_LOOPSRC"),
      r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT"),
      r.GetDisplayedMediaItemColor2(it, tk),
      r.GetTakeNumStretchMarkers(tk)
    )
    names[i] = r.GetTakeName(tk)
  end
  local s = table.concat(o, "\n") .. table.concat(names, "\n")
  local count, time = r.GetProjectStateChangeCount(0), r.time_precise()
  if count ~= deep_count or deep_for ~= s or time > deep_time + 0.7 then
    deep_count, deep_time, deep_for = count, time, s
    local q = {}
    for _, it in ipairs(list) do
      local tk = r.GetActiveTake(it)
      local h = 0
      for i = 0, r.GetTakeNumStretchMarkers(tk) - 1 do
        local _, p, x = r.GetTakeStretchMarker(tk, i)
        h = (h * 31 + p * 7 + x * 13 + r.GetTakeStretchMarkerSlope(tk, i)) % 1e9
      end
      q[#q + 1] = string.format("%.6f ", h)
        .. select(2, r.GetSetMediaItemTakeInfo_String(tk, "P_EXT:reapertino_flex", "", false))
    end
    local a = item(list[1], "D_POSITION")
    local b = a + item(list[1], "D_LENGTH")
    q[#q + 1] = string.format(
      "%d %.9g %.9g %.9g",
      r.CountTempoTimeSigMarkers(0),
      r.TimeMap2_timeToQN(0, a),
      r.TimeMap2_timeToQN(0, (a + b) / 2),
      r.TimeMap2_timeToQN(0, b)
    )
    deep = table.concat(q, "\n")
  end
  return s .. "\n" .. deep
end

-- the plan
-- --------------------------------------------------------------------------------------------------------------------------------
-- the hits of all members on the time line of the project
local function hits_of(d, l)
  local o = {}
  for i, m in ipairs(d.members) do
    o[i] = F.hits(d, m, ear.pick(l[i].job.hits, d.set.sense))
  end
  if #o == 1 then
    return o[1]
  end
  -- the ear calls the time s, the engine t
  for _, q in ipairs(o) do
    for _, h in ipairs(q) do
      h.s = h.t
    end
  end
  o = ear.merge(o)
  for _, h in ipairs(o) do
    h.t = h.s
  end
  return o
end
local heard -- the hits that were picked for: {sense}
local function pick()
  if heard ~= doc.set.sense then
    heard = doc.set.sense
    hits = hits_of(doc, lanes)
  end
end
local function refresh()
  if not ready then
    plan, D.fit, D.twice, D.feel = nil, nil, {}, nil
  else
    pick()
    plan = F.plan(doc, hits)
    if not work then
      stale = not F.same(doc, plan)
    end
    index = {}
    for i, p in ipairs(plan.points) do
      index[p.key] = i
    end
    -- does the grid fit, and where will an attack be heard twice: behind a piece that is much
    -- longer than it was recorded
    D.fit, D.twice, D.feel = F.fit(doc, plan), {}, F.feel(doc, plan)
    for i = 1, #plan.points do
      if F.twice(doc, plan, i - 1) then
        D.twice[i] = true
      end
    end
  end
  serial = serial + 1
  U.dirty = true
end
local function name_of(m)
  local n = r.GetTakeName(m.tk)
  if n == "" then
    n = select(2, r.GetTrackName(r.GetMediaItemTrack(m.it)))
  end
  return (n:gsub("%.%w%w%w%w?$", ""))
end
-- reads a set as it stands now, and finds out what there is still to hear
local function take_in(b)
  local it = b.set[1]
  b.name = alive(it, "MediaItem*") and audio(it) and name_of({ it = it, tk = audio(it) })
    or b.name
    or "?"
  b.due, b.no, b.lanes, b.ready = nil, nil, {}, true
  b.doc, b.no = F.read(b.set)
  if not b.doc then
    return
  end
  for i, m in ipairs(b.doc.members) do
    local id = who(m.tk)
    local z = jobs[id] or { id = id }
    jobs[id], b.lanes[i] = z, z
    z.name = name_of(m)
    z.long = m.loop and m.size > 0.01 and m.size or nil
    local p, q = F.src(m, m.pos), F.src(m, m.pos + m.len)
    if p ~= z.from or q ~= z.to then
      z.from, z.to, z.gain = p, q, nil
    end
    -- of a long file only the part of the region is heard, with some room for trimming. A loop needs all of it
    if not z.job or not z.whole and (z.long or p < z.heard_a or q > z.heard_b) then
      z.whole = z.long ~= nil
      if z.whole then
        z.job = ear.job(m.src)
      else
        z.heard_a, z.heard_b = p - 5, q + 5
        z.job = ear.job(m.src, max(0, z.heard_a), max(0, z.heard_b))
      end
    end
    b.ready = b.ready and z.job.done
  end
  b.shut = F.blocked(b.doc)
end
local function hear(b, till) -- how far it is, 0 to 1
  local sum = 0
  for _, z in ipairs(b.lanes) do
    while not z.job.done and not z.job.fault and r.time_precise() < till do
      z.job:step(till - r.time_precise())
    end
    if z.job.fault then
      b.no, b.ready = z.job.fault:gsub("%.?$", ".", 1), true
      return 1
    end
    sum = sum + (z.job.done and 1 or z.job.progress)
  end
  b.ready = sum >= #b.lanes
  return sum / max(1, #b.lanes)
end
-- and not: without audio, played backwards, no file
local function usable(b)
  take_in(b)
  if b.doc then
    hear(b, 0)
  end
  return b.doc and not b.no
end
-- works for about that many seconds: first for the set that is shown, then for the others
local function listen(time)
  if #all == 0 or rest == 0 and not D.due then
    return
  end
  local till, sum, left, due = r.time_precise() + time, 0, 0, false
  local b = all[shown]
  if doc and not ready then
    sum = hear(b, till)
    if b.no then
      doc, ready, why, seen = nil, false, b.no, nil
      U.dirty = true
    elseif b.ready then
      ready, heard = true, nil
      refresh()
    else
      left = 1
    end
  else
    sum = 1
  end
  for i, o in ipairs(all) do
    if i ~= shown then
      if o.due and left == 0 and r.time_precise() < till then
        take_in(o)
      end
      if o.due then
        due = true
        if o.ready then
          sum = sum + 1
        else
          left = left + 1
        end
      else
        sum = sum + (o.ready and 1 or hear(o, left == 0 and till or 0))
        if not o.ready then
          left = left + 1
        end
      end
    end
  end
  local p = floor(100 * sum / #all)
  if p ~= percent or left ~= rest then
    percent, rest, U.dirty = p, left, true
  end
  D.due = due
  -- lanes nobody needs any more are forgotten
  if left == 0 and not due then
    jobs = {}
    for _, o in ipairs(all) do
      for _, z in ipairs(o.lanes or {}) do
        jobs[z.id] = z
      end
    end
  end
end
-- seconds of a round for the ear: much while nobody waits for REAPER, little while it plays,
-- records or something is dragged
local function share()
  return (r.GetPlayState() & 5 ~= 0 or M.down or (M.gap or 0) > 0.09) and 0.01 or 0.03
end
function D.sounds()
  local o = {}
  for _, b in ipairs(all) do
    for _, it in ipairs(b.set) do
      local tk = alive(it, "MediaItem*") and audio(it)
      o[#o + 1] = tk and who(tk) or ""
    end
  end
  table.sort(o)
  return table.concat(o, "\n")
end
function D.drop(reason)
  if soon then
    say("Not done: " .. soon.name .. ". " .. reason .. " while Flex was listening.", true, 10)
  end
  soon = nil
end
local function guid(it)
  return select(2, r.GetSetMediaItemInfo_String(it, "GUID", "", false))
end
-- Regions that sound together may be the microphones of one take, or several players. The engine
-- can tell when their hits are known (F.parts). Its last answer is kept for each
-- set, so that nothing jumps to and fro while it is asked again: [the regions] = {[GUID of a
-- region] = number of its part}
-- When it is in doubt it leaves them together and says which groups it would make: D.maybe[the regions] = these groups
D.apart, D.maybe, D.asked = {}, {}, setmetatable({}, { __mode = "k" })
local function key_of(s)
  local o = {}
  for i, it in ipairs(s) do
    o[i] = guid(it)
  end
  table.sort(o)
  return table.concat(o)
end
local function parted(s) -- the parts of a set, as far as we know
  -- without hits: what is certain, at once
  local part = #s > 1 and next(D.apart) and D.apart[key_of(s)]
  if not part then
    return #s > 1 and F.parts(s, {}) or { s }
  end
  local o, at = {}, {}
  for i, it in ipairs(s) do
    local n = part[guid(it)] or 0
    local q = at[n]
    if not q then
      q = { added = {}, frozen = s.frozen, whole = s }
      at[n] = q
      o[#o + 1] = q
    end
    q[#q + 1] = it
    if i > #s - #s.added then
      q.added[#q.added + 1] = it
    end
  end
  return o
end
-- asks for each set that was heard. true: something is sorted otherwise now. D.far: the engine
-- still compares, the same question goes on in the next round
function D.part()
  if not sets or work or S or U.edit then
    return false
  end
  local at, new
  D.far = nil
  for _, s in ipairs(sets) do
    if #s > 1 and not D.asked[s] then
      if not at then
        at = {}
        for _, b in ipairs(all) do
          if b.doc and b.ready and not b.due and not b.no then
            for i, m in ipairs(b.doc.members) do
              at[m.it] = { b, m, b.lanes[i] }
            end
          end
        end
      end
      local h, n = {}, 0
      for i, it in ipairs(s) do
        local x = at[it]
        n = n + (x and 1 or 0)
        h[i] = x and F.hits(x[1].doc, x[2], ear.pick(x[3].job.hits, 50))
      end
      -- one of them cannot be read: then it stays with what is certain
      if n < #s then
        D.asked[s] = rest == 0 and not D.due or nil
      else
        local l, far = F.parts(s, h, share())
        if not l then
          D.far = far or 0
          break
        end
        D.asked[s] = true
        local k = key_of(s)
        local part, was = #l > 1 and {} or nil, D.apart[k]
        local same = (part == nil) == (was == nil)
        for n, q in ipairs(l) do
          local g = key_of(q)
          if (q.maybe == nil) ~= (D.maybe[g] == nil) then
            U.dirty = true
          end
          D.maybe[g] = q.maybe
          for _, it in ipairs(q) do
            local g = guid(it)
            if part then
              part[g] = n
              same = same and was[g] == n
            end
            if #l > 1 and at[it][1].set.whole then
              at[it][1].set.frozen = q.frozen
            end
          end
        end
        if not same then
          D.apart[k], new = part, true
        end
      end
    end
  end
  if new then
    D.sort()
  end
  return new or false
end
-- the engine has sorted anew: something was selected or changed
local function gather(new)
  local ids, was, lead = {}, {}, all[shown] and all[shown].lead
  for _, b in ipairs(all) do
    was[b.lead] = b
  end
  sets, all = new, {}
  rest = 0
  local l = {}
  for _, s in ipairs(new or {}) do
    for _, q in ipairs(parted(s)) do
      l[#l + 1] = q
    end
  end
  for i, s in ipairs(l) do
    local g = guid(s[1])
    local b = was[g] or {}
    all[i] = {
      set = s,
      lead = g,
      doc = b.doc,
      lanes = b.lanes,
      ready = b.ready,
      no = b.no,
      shut = b.shut,
      due = true,
    }
    if not b.ready then
      rest = rest + 1
    end
    for k = 1, #s - #s.added do
      ids[#ids + 1] = guid(s[k])
    end
  end
  D.due = true
  local now = table.concat(ids)
  -- players told apart: they sound at the same time, on tracks of their own. Several regions in a row are none
  local from, till, tracks = -math.huge, math.huge, {}
  D.players = #all > 1
  for _, s in ipairs(l) do
    local a, b, t = math.huge, 0, r.GetMediaItemTrack(s[1])
    for _, it in ipairs(s) do
      local p = item(it, "D_POSITION")
      a, b = min(a, p), max(b, p + item(it, "D_LENGTH"))
    end
    from, till = max(from, a), min(till, b)
    D.players = D.players and not tracks[t] and till - from > 0.1
    tracks[t] = true
  end
  if now == picked then
    for i, b in ipairs(all) do
      if b.lead == lead then
        shown = i
        return
      end
    end
  end
  -- another selection: the first one is shown, or the one under the playhead
  picked, soon, shown = now, nil, 1
  local p = here() + 1e-7
  for i, b in ipairs(all) do
    for k = 1, #b.set - #b.set.added do
      local a = item(b.set[k], "D_POSITION")
      if a <= p and a + item(b.set[k], "D_LENGTH") > p then
        shown = i
        return
      end
    end
  end
end
local function load(no, s) -- the shown set, or the sentence why there is none
  local b = all[shown]
  doc = nil
  -- one that cannot be flexed is not shown as long as another one can
  if b and not usable(b) then
    for i, o in ipairs(all) do
      if i ~= shown and usable(o) then
        shown, b, s = i, o, sign(o.set)
        break
      end
    end
  end
  seen = s
  if b then
    if b.no or not b.doc then
      why = b.no or "This region cannot be shown."
    else
      doc = b.doc
    end
  else
    why = no
  end
  if not doc then
    lanes, plan, ready, sel, work, S, soon, known = {}, nil, false, {}, nil, nil, nil, nil
    U.dirty = true
    return
  end
  lanes, ready = b.lanes, b.ready
  local id = {}
  for i, m in ipairs(doc.members) do
    local z = lanes[i]
    id[i] = z.id
    local c = { r.ColorFromNative(r.GetDisplayedMediaItemColor2(m.it, m.tk) & 0xFFFFFF) }
    if c[1] + c[2] + c[3] == 0 then
      c = { 150, 150, 150 }
    end
    z.colour, z.ink = c, U.track_ink(c)
  end
  local now = table.concat(id, " ")
  if now ~= known then
    known, sel, last, fit, calm, percent = now, {}, nil, true, nil, 0
  end
  -- the next time somebody else changes the markers it is said again
  if not doc.foreign then
    calm = nil
  end
  if soon and soon.of ~= D.sounds() then
    D.drop("The region got another sound")
  end
  heard, blocked = nil, b.shut
  if ready then
    refresh()
  else
    plan = nil
    rest = max(1, rest)
  end
  listen(share())
  U.dirty = true
end

-- the same selection, other parts
function D.sort()
  gather(sets)
  seen = nil
  D.signature()
end

-- changes
-- ------------------------------------------------------------------------------------------------------------------------------------
-- One rule for all that is dragged or typed: it belongs to the regions it began on. These stay on
-- the screen until it is written
-- old: before a point was added that is still dragged
local function restore(w)
  w = w.old or w
  doc.set, doc.hand = copy(w.set), copy(w.hand)
  heard = nil
  refresh()
end
local function cancel()
  local w = work
  work, S = nil, nil
  if w and doc then
    restore(w)
  end
  M.held = nil
  U.dirty = true
end
local function text_of(set, hand)
  local o = {}
  for _, k in ipairs({
    "on",
    "quantize",
    "grid",
    "swing",
    "strength",
    "leave",
    "sense",
    "sound",
    "feel",
  }) do
    o[#o + 1] = tostring(set[k])
  end
  for _, h in ipairs(hand) do
    o[#o + 1] = string.format(
      "%.6f %s %s %s",
      h.t,
      h.to and string.format("%.6f", h.to) or "-",
      tostring(h.gone or false),
      tostring(h.own or false)
    )
  end
  return table.concat(o, "|")
end
local function untouched(d)
  for _, m in ipairs(d.members) do
    if m.mem then
      return false
    end
  end
  return true
end
local function left_out(l) -- says which sets were not changed, and why
  if #l == 0 then
    return
  elseif #all == 1 then
    say(l[1][2], true, 6)
    return
  end
  say(
    (
      #l == 1 and 'Left out: "%s". %s'
      or "Left out: " .. #l .. " of " .. #all .. ', the first is "%s". %s'
    ):format(l[1][1], l[1][2]),
    true,
    10
  )
end
-- does something with each of the selected sets, as one undo step. fn(d, plan, b) gives true, false
-- for nothing to do, or false and why not. plan only for the shown one
local function each(name, fn)
  local l, done = {}, false
  U.change(name, function()
    for i, b in ipairs(all) do
      local d = i == shown and doc or b.doc
      local ok, no = false, b.no
      if not no then
        no = F.blocked(d)
        if not no then
          ok, no = fn(d, i == shown and plan or nil, b)
        end
      end
      if no then
        l[#l + 1] = { b.name, no }
      elseif ok then
        done = true
      end
    end
    return done
  end, 4)
  seen = nil
  left_out(l)
end
-- the other sets as they stand now. false: the ear still needs time for one of them
local function everything()
  if not ready then
    return false
  end
  local left = 0
  for i, b in ipairs(all) do
    if i ~= shown then
      take_in(b)
      if b.doc then
        hear(b, 0)
      end
      if not b.ready then
        left = left + 1
      end
    end
  end
  rest = left
  return left == 0
end
local function commit() -- writes what is shown now, as one undo step
  local w = work
  work = nil
  if not w or not doc then
    return
  end
  U.dirty = true
  local o = w.old or w
  if
    not w.changed
    or text_of(o.set, o.hand) == text_of(doc.set, doc.hand) and not (w.always and #all > 1)
  then
    restore(w)
    return
  end
  local waits = w.fn and not w.always and (not everything() or D.far)
  if waits then
    restore(w)
  end
  if not waits and (not w.fn or #all == 1) then
    local ok, reason
    U.change(w.name, function()
      ok, reason = F.write(doc, plan)
      return ok
    end, 4)
    if not ok and reason then
      restore(w)
      say(reason, true, 6)
    end
    seen = nil
    return
  end
  if waits then
    soon = {
      id = w,
      name = "the new setting",
      fn = function()
        D.every(w.name, w.fn, w.how)
      end,
      of = D.sounds(),
    }
    return
  end
  local how, mine = w.how or {}, doc.set
  if w.shut then
    restore(w)
  end
  each(w.name, function(d, p, b)
    if p then
      return F.write(d, p)
    end
    if how.skip and how.skip(d) then
      return false
    end
    -- what was never flexed becomes like the one that is seen
    if how.like and untouched(d) then
      for _, k in ipairs({ "grid", "swing", "strength", "leave", "sense", "feel" }) do
        d.set[k] = mine[k]
      end
    end
    local on = d.set.on
    d.set.on = true
    w.fn(d, on)
    return F.write(d, F.plan(d, hits_of(d, b.lanes)))
  end)
end
-- the arrow keys: what they moved waits a moment, so that many presses are one undo step
local function flush()
  if work and work.nudge then
    commit()
  end
end
-- wide: for all that is selected. Then it does not matter that the shown one is locked
local function begin(name, wide)
  flush()
  if work or not ready or not doc or wide and rest > 0 then
    return false
  end
  local no = F.blocked(doc)
  if no and not (wide and #all > 1) then
    say(no, true, 6)
    return false
  end
  work = { name = name, set = copy(doc.set), hand = copy(doc.hand), wide = wide, shut = no }
  return true
end
-- shows a change of what there was at the beginning of the drag. Whoever changes something wants to
-- hear it: Flex goes on
-- hands: fn moves points, so it needs a plan that belongs to this copy of what was done by hand
local function preview(fn, hands)
  doc.set, doc.hand = copy(work.set), copy(work.hand)
  doc.set.on = true
  if hands then
    work.plan = F.plan(doc, hits)
  end
  fn(doc, work.set.on)
  work.changed = true
  if work.wide then
    work.fn = fn
  end
  if work.shut then
    U.dirty = true
  else
    refresh()
  end
end
-- the regions that are selected at this moment. A command must not wait for the next look at the
-- project: it would change those of before
local function fresh(keep)
  D.sure = true
  D.look(keep)
  D.sure = nil
end
-- keep: more presses of the arrow keys belong to the same undo step
function D.look(keep)
  if D.drawing then
    return
  end
  if proj ~= r.EnumProjects(-1, "") then
    D.signature()
    return
  end
  if U.edit or work and not work.nudge then
    return
  end
  if work then
    if keep and target() == sets and all[shown] and sign(all[shown].set) == seen then
      return
    end
    flush()
  end
  D.signature()
end
local function once(name, fn, hands)
  fresh()
  if begin(name) then
    preview(fn, hands)
    commit()
  end
end
-- while the ear is busy: the command is done as soon as all is heard. Given again it is taken back
local function later(id, name, fn)
  if not doc then
    return false
  end
  if everything() and (not D.part() or everything()) and not D.far then
    return false
  end
  if not doc then
    return true
  end
  if #all == 1 then
    local no = F.blocked(doc)
    if no then
      say(no, true, 6)
      return true
    end
  end
  soon = not (soon and soon.id == id) and { id = id, name = name, fn = fn, of = D.sounds() } or nil
  U.dirty = true
  return true
end
-- a command for all that is selected. how: {like = sets that were never flexed get the settings of
-- the shown one, skip = for which ones it is nothing}
function D.every(name, fn, how)
  fresh()
  if later(fn, "the new setting", function()
    D.every(name, fn, how)
  end) then
    return
  end
  if begin(name, true) then
    work.how, work.always = how, true
    preview(fn)
    commit()
  end
end
-- who changes one of these wants to hear it: Quantize goes on
local MOVES = { grid = true, strength = true, leave = true, swing = true }
local function set(k, v, name)
  D.every(name, function(d)
    d.set[k] = v
    if MOVES[k] then
      d.set.quantize = true
    end
  end, { like = MOVES[k] })
end
-- all of them are on. One that cannot be changed does not count, or the button would never switch
-- off
local function on_all(k)
  local n = 0
  for i, b in ipairs(all) do
    local d = i == shown and doc or b.doc
    if d and not b.shut then
      n = n + 1
      if not (d.set.on and d.set[k]) then
        return false
      end
    end
  end
  return n > 0 or doc ~= nil and doc.set.on and doc.set[k]
end
-- does it in the project it belongs to: another tab may be in front by now
local function home(fn)
  local front = r.EnumProjects(-1, "")
  if not proj or proj == front then
    return fn()
  end
  if not r.ValidatePtr(proj, "ReaProject*") then
    return
  end
  r.PreventUIRefresh(1)
  r.SelectProjectInstance(proj)
  local ok, e = xpcall(fn, debug.traceback)
  r.SelectProjectInstance(front)
  r.PreventUIRefresh(-1)
  if not ok then
    error(e, 0)
  end
end
local function settle()
  if U.edit or work then
    home(function()
      if U.edit then
        U.finish(true)
      end
      if work then
        commit()
      end
    end)
  end
  S, M.held = nil, nil
end
r.atexit(function()
  if work then
    pcall(settle)
  end
end)
local function type_in(id, text, fn)
  U.type(id, text, function(s)
    home(function()
      fn(s)
    end)
  end)
end
-- Another project is in front, or another file was opened in the same tab. Two versions of a song
-- have regions with the same GUID, and REAPER even gives them the same
-- addresses: so nothing is taken along, above all no command that waits
function D.leave(reason)
  D.drop(reason)
  if U.edit then
    U.finish(false)
  end
  work, S, M.held = nil, nil, nil
  sets, all, shown, picked, rest, doc, seen, known = nil, {}, 1, "", 0, nil, nil, nil
end
function D.signature()
  local front, file = r.EnumProjects(-1, "")
  local before = D.file
  D.file = file
  if proj and proj ~= front then
    settle()
    D.leave("Another project came to the front")
  -- before "": saved for the first time
  elseif proj and file ~= before and before ~= "" then
    D.leave("Another project file was opened")
  end
  proj = front
  -- busy: these regions stay, unless somebody takes them away or changes them
  if (work or S or U.edit) and doc then
    local ok = true
    for _, m in ipairs(doc.members) do
      ok = ok
        and alive(m.it, "MediaItem*")
        and alive(m.tk, "MediaItem_Take*")
        and r.GetActiveTake(m.it) == m.tk
    end
    if ok and sign(all[shown].set) == seen then
      return seen .. serial
    end
    if U.edit then
      U.finish(false)
    end
    work, S, M.held = nil, nil, nil
  end
  local new, no = target()
  if new ~= sets or not new then
    gather(new)
    if not doc then
      seen = nil
    end
  end
  local s = new and sign(all[shown].set) or no
  if s ~= seen then
    load(no, s)
  end
  return (seen or "") .. serial
end

-- what menus, buttons and keys do
-- ----------------------------------------------------------------------------------------------------------------
local A = {}
local function chosen()
  local o = {}
  for k in pairs(sel) do
    if index[k] then
      o[#o + 1] = index[k]
    end
  end
  table.sort(o)
  return o
end
local function off()
  return not (doc and ready)
end
-- for what changes all that is selected
local function wait()
  return off() or rest > 0
end
local function words(n, one, many)
  return n == 1 and one or many
end
-- puts points at p.t1 + by. One alone stops at its neighbours; several go together, the engine makes room for them
local function shift(d, l, by)
  if #l == 1 then
    F.move(d, work.plan, l[1], work.plan.points[l[1]].t1 + by)
    return
  end
  for _, i in ipairs(l) do
    local p = work.plan.points[i]
    local e = p.e
    if not e then
      e = { t = p.t0 - d.pos }
      d.hand[#d.hand + 1] = e
    end
    e.to, e.gone = p.t1 + by - d.pos, nil
  end
end
function A.power()
  if later("power", on_all("on") and "Flex off" or "Flex on", A.power) or off() then
    return
  end
  local on = not on_all("on")
  D.every(on and "Flex on" or "Flex off", function(d)
    d.set.on = on
  end, { skip = untouched })
end
function A.quantize()
  if
    later("quantize", on_all("quantize") and "Quantize off" or "Quantize", A.quantize) or off()
  then
    return
  end
  local on = not on_all("quantize")
  D.every(on and "Quantize audio" or "Quantize off", function(d)
    d.set.quantize = on
  end, { like = on })
end
function A.to_grid()
  local l = chosen()
  if #l > 0 then
    once(words(#l, "Quantize hit", "Quantize hits"), function(d)
      for _, i in ipairs(l) do
        F.move(d, work.plan, i, work.plan.points[i].grid)
      end
    end, true)
  end
end
function A.leave()
  local l = chosen()
  if #l > 0 then
    once(words(#l, "Leave hit alone", "Leave hits alone"), function(d)
      for _, i in ipairs(l) do
        F.move(d, work.plan, i, work.plan.points[i].t0)
      end
    end, true)
  end
end
-- the points one after another: the numbers of the plan stay those of the beginning
function A.reset()
  local l = chosen()
  if #l > 0 then
    once(words(#l, "Reset hit", "Reset hits"), function(d)
      for _, i in ipairs(l) do
        F.free(d, work.plan, i)
      end
    end, true)
  end
end
function A.remove()
  local l = chosen()
  if #l > 0 then
    once(words(#l, "Remove flex point", "Remove flex points"), function(d)
      for _, i in ipairs(l) do
        F.remove(d, work.plan, i)
      end
    end, true)
  end
end
-- a hit that was moved goes back first; one that is where it belongs, and a point set by hand, goes away
function A.delete()
  local l = chosen()
  if #l == 0 then
    return
  end
  local moved = false
  for _, i in ipairs(l) do
    local p = plan.points[i]
    if p.e and p.e.to and not p.own then
      moved = true
    end
  end
  if moved then
    A.reset()
  else
    A.remove()
  end
end
function A.reset_all()
  once("Reset all hits", function(d)
    d.hand = {}
  end)
end
-- writes what is shown once more, and all others that need it
function D.again()
  local k = known .. picked
  fresh()
  if not doc or k ~= known .. picked or later("again", "the update", D.again) or not plan then
    return
  end
  each("Update flex", function(d, p, b)
    if p then
      return F.write(d, p)
    end
    if untouched(d) or d.foreign or d.mixed then
      return false
    end
    return F.write(d, F.plan(d, hits_of(d, b.lanes)))
  end)
end
function A.clear()
  if later("clear", "Remove Flex", A.clear) or off() then
    return
  end
  each("Remove flex", function(d)
    return F.clear(d)
  end)
  sel = {}
end
-- The user knows better which regions are one take. Those that sound at the same time as the shown
-- one and are not flexed with it:
function D.mates()
  local o, d = {}, doc
  if not d then
    return o
  end
  for i, b in ipairs(all) do
    if i ~= shown and b.doc and min(d.stop, b.doc.stop) - max(d.pos, b.doc.pos) > 0.1 then
      for _, it in ipairs(b.set) do
        o[#o + 1] = it
      end
    end
  end
  return o
end
-- fn says it to the engine. Then each group is written anew when it was flexed before: its plan may
-- be another one now
local function decide(name, fn)
  local by, l = {}, {}
  for _, b in ipairs(all) do
    for i, m in ipairs(b.doc and b.doc.members or {}) do
      by[m.it] = b.lanes[i]
    end
  end
  U.change(name, function()
    local groups, no = fn(function(d)
      local z = {}
      for i, m in ipairs(d.members) do
        z[i] = by[m.it]
      end
      return hits_of(d, z)
    end)
    if not groups then
      l[1] = { "", no }
      return false
    end
    for _, g in ipairs(groups) do
      local d = F.read(g)
      if d and not untouched(d) then
        local z = {}
        for i, m in ipairs(d.members) do
          z[i] = by[m.it]
        end
        local p = F.plan(d, hits_of(d, z))
        if not F.same(d, p) or d.mixed then
          F.write(d, p)
        end
      end
    end
    return true
  end, 4)
  seen = nil
  if l[1] and l[1][2] then
    say(l[1][2], true, 6)
  end
end
-- the groups of the shown set, when they may be several players
function D.doubt()
  local l = doc and next(D.maybe) and D.maybe[key_of(all[shown].set)]
  if not l then
    return
  end
  for _, q in ipairs(l) do
    for _, it in ipairs(q) do
      if not alive(it, "MediaItem*") then
        return
      end
    end
  end
  return l
end
function A.apart(groups) -- without groups: each region for itself
  if wait() or #all[shown].set < 2 then
    return
  end
  local g = groups or {}
  if not groups then
    for i, it in ipairs(all[shown].set) do
      g[i] = { it }
    end
  end
  decide("Flex separately", function(hits)
    local h = {}
    for i, q in ipairs(g) do
      local d = F.read(q)
      h[i] = d and hits(d) or {}
    end
    local ok, no = F.apart(g, h)
    return ok and g, no
  end)
end
-- alone it only answers the question whether these are several players
function A.together()
  if wait() then
    return
  end
  local s, more = { table.unpack(all[shown].set) }, D.mates()
  if #more == 0 and not D.doubt() then
    return
  end
  for _, it in ipairs(more) do
    s[#s + 1] = it
  end
  decide("Flex together", function()
    local ok, no = F.together(s)
    return ok and { s }, no
  end)
end
-- the grid that fits better. What is not quantized does not move by that
function A.fit()
  local b = D.fit and D.fit.better
  if b then
    D.every("Flex grid", function(d, on)
      d.set.grid, d.set.swing = b.grid, b.swing
      if not d.set.quantize then
        d.set.on = on
      end
    end)
  end
end
-- the shown set and the other selected ones that touch it, or touch one that does: they move
-- together, or there would be a gap. Second value: how many regions
function D.row()
  local c, now = D.rowed, r.GetProjectStateChangeCount(0)
  if c and c.all == all and c.shown == shown and c.now == now then
    return c.row, c.n
  end
  local row, there, n, i = { all[shown].set }, { [shown] = true }, #all[shown].set, 1
  local function touches(s, q)
    for _, x in ipairs(s) do
      for _, y in ipairs(q) do
        if alive(x, "MediaItem*") and alive(y, "MediaItem*") and F.beside(x, y) then
          return true
        end
      end
    end
  end
  while row[i] do
    for k, b in ipairs(all) do
      if not there[k] and touches(row[i], b.set) then
        there[k], row[#row + 1], n = true, b.set, n + #b.set
      end
    end
    i = i + 1
  end
  D.rowed = { all = all, shown = shown, now = now, row = row, n = n }
  return row, n
end
-- all hits are early or late by the same: the whole region goes, nothing is stretched. Other
-- selected ones that do not touch it have hits of their own
function A.move()
  local by = D.fit and D.fit.shift
  if wait() or not by then
    return
  end
  local row, l = D.row(), {}
  for _, s in ipairs(row) do
    for _, it in ipairs(s) do
      l[#l + 1] = it
    end
  end
  decide("Move region to grid", function()
    local ok, no = F.shift(l, by)
    return ok and row, no
  end)
end
function A.safe()
  set("sound", "default", "Flex sound")
end
function A.next(by) -- the next one that can be flexed
  if #all < 2 then
    return
  end
  flush()
  local i = shown
  repeat
    i = (i - 1 + by) % #all + 1
  until i == shown or usable(all[i])
  if i ~= shown then
    shown = i
    S, seen = nil, nil
    D.signature()
  end
end
function A.select_all()
  sel = {}
  for _, p in ipairs(plan and plan.points or {}) do
    sel[p.key] = true
  end
  U.dirty = true
end
function A.select_off()
  sel = {}
  for _, p in ipairs(plan and plan.points or {}) do
    if abs(p.left) > max(5, doc.set.leave) and not (p.second and p.how ~= "hand") then
      sel[p.key] = true
    end
  end
  if not next(sel) then
    say("No hit is further off than " .. max(5, doc.set.leave) .. " ms.", false, 4)
  end
  U.dirty = true
end
local function show_time(t)
  local w = G.w / pps
  if t < v0 + w * 0.04 or t > v0 + w * 0.96 then
    fit = false
    v0 = t - w / 2
  end
  U.dirty = true
end
function A.step(by) -- to the hit before or after
  if off() or #plan.points == 0 then
    return
  end
  flush()
  local at = last and index[last]
  if not at then
    local p = max(v0, min(v0 + G.w / pps, here()))
    at = by > 0 and #plan.points or 1
    for i, q in ipairs(plan.points) do
      if by > 0 and q.t1 >= p - 1e-6 then
        at = i - 1
        break
      elseif by < 0 and q.t1 <= p + 1e-6 then
        at = i + 1
      end
    end
  end
  local p = plan.points[max(1, min(#plan.points, at + by))]
  sel, last = { [p.key] = true }, p.key
  show_time(p.t1)
end
function A.nudge(ms)
  local l = chosen()
  if #l == 0 or off() then
    return
  end
  if not (work and work.nudge) then
    if not begin(words(#l, "Nudge hit", "Nudge hits")) then
      return
    end
    work.nudge, work.by = l, 0
  end
  local by = work.by + ms / 1000
  work.by, work.at = by, r.time_precise()
  preview(function(d)
    shift(d, work.nudge, by)
  end, true)
end

-- whoever calls: the keys, the menus, the buttons
for name, fn in pairs(A) do
  A[name] = function(...)
    fresh(name == "nudge")
    return fn(...)
  end
end

-- the time line
-- ------------------------------------------------------------------------------------------------------------------------------------
local FIT = 14 -- space beside the region when all of it is shown
local function least()
  return max(1e-3, (G.w - 2 * px(FIT)) / max(0.01, doc.stop - doc.pos))
end
local function most()
  return max(least() * 1.5, px(6000))
end
-- from the left edge of the picture
local function X(t)
  return (t - v0) * pps
end
local function set_view() -- keeps the view on the region
  if not doc then
    return
  end
  local a, b = least(), most()
  if pps <= a * 1.001 then
    fit = true
  end
  if fit then
    pps = a
  end
  pps = max(a, min(b, pps))
  local m = px(FIT) / pps
  v0 = max(doc.pos - m, min(doc.stop + m - G.w / pps, v0))
end
local function zoom(to, x)
  x = x or G.w / 2
  local t = v0 + x / pps
  pps = max(least(), min(most(), to))
  fit = pps <= least() * 1.001
  v0 = t - x / pps
  U.dirty = true
end
local function zoom_fit()
  fit = true
  U.dirty = true
end
-- its goal is not the line but where this beat usually lies
local function felt(p)
  return p.goal and abs(p.goal - p.grid) > 5e-4
end
-- what is always late or early: "2 and 4 are 13 ms late", and a sentence that explains
function D.feeling()
  local f = D.feel
  if not f then
    return
  end
  local n, x = doc.set.grid:match("^1/(%d+)(.?)$")
  local per = n / 4 * (x == "T" and 1.5 or x == "D" and 2 / 3 or 1)
  local _, beat = r.TimeMap_GetTimeSigAtTime(0, doc.pos)
  local on, late, early, upto = {}, false, false, false
  for _, q in ipairs(f.steps) do
    local b = (q.step - 1) / per + 1
    if on and beat == 4 and abs(b - round(b)) < 1e-6 then
      on[#on + 1] = round(b)
    else
      on = nil
    end
    upto = upto or abs(q.ms - f.ms) > 3
    if q.ms > 0 then
      late = true
    else
      early = true
    end
  end
  local side = late and early and "off" or late and "late" or "early"
  if on and (#on > 3 or side == "off") then
    on = nil
  end
  local name = on and table.concat(on, #on == 2 and " and " or ", ")
  local much = (upto and "up to " or "") .. round(abs(f.ms)) .. " ms " .. side
  local one = on and #on == 1
  return (one and "Beat " .. name .. " is " or (name or "Some hits") .. " are ") .. much,
    (one and "Beat " .. name .. " is" or on and "Beats " .. name .. " are" or "Some hits are")
      .. " nearly always "
      .. much
end
local function grid_name(g)
  local n, x = g:match("^(1/%d+)(.?)$")
  return (n or g) .. (x == "T" and " Triplet" or x == "D" and " Dotted" or " Note")
end
-- [text] = grid lines, for the grid of Quantize and the one of Snap
local lines = {}
local function lines_of(name, s, a, b)
  local l = lines[name]
  local key = table.concat({ s.grid, s.swing, a, b, deep_count or 0, seen or "" }, " ")
  if not l or l.key ~= key then
    l = { key = key, list = F.grid_lines(s, a, b) }
    lines[name] = l
  end
  return l.list
end
local function snapped(t, reach) -- the line of the snap grid near a time, or nil
  local s = copy(doc.set)
  if snap_grid ~= "" then
    s.grid = snap_grid
    s.swing = 50
  end
  local best
  for _, l in ipairs(F.grid_lines(s, t - reach, t + reach)) do
    local v = l[1] or l.t
    if abs(v - t) <= reach and (not best or abs(v - t) < abs(best - t)) then
      best = v
    end
  end
  return best
end
local function bars(t)
  return r.format_timestr_pos(t + 1e-7, "", 2)
end
-- the point whose line is under the mouse, x from the left edge of the picture. None where the
-- lines are not drawn
local function near(x)
  if G.far then
    return
  end
  local P = plan and plan.points or {}
  local t = v0 + x / pps
  local lo, hi = 0, #P + 1
  while hi - lo > 1 do
    local m = (lo + hi) // 2
    if P[m].t1 <= t then
      lo = m
    else
      hi = m
    end
  end
  local best, d = nil, px(5) + 0.5
  for _, i in ipairs({ lo, hi }) do
    if P[i] and abs(X(P[i].t1) - x) <= d then
      best, d = i, abs(X(P[i].t1) - x)
    end
  end
  return best
end

-- the point whose old place, the dashed line, is under the mouse
local function was_at(x)
  if G.far or not see.ghosts then
    return
  end
  local best, d = nil, px(3) + 0.5
  for i = G.first or 1, G.final or 0 do
    local p = plan.points[i]
    if p and round(X(p.t0)) ~= round(X(p.t1)) and abs(X(p.t0) - x) <= d then
      best, d = i, abs(X(p.t0) - x)
    end
  end
  return best
end

-- the picture
-- ------------------------------------------------------------------------------------------------------------------------------------------
local WHITE, BLACK = { 255, 255, 255 }, { 0, 0, 0 }
local function mix(a, b, t)
  return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end
-- when the hits do not follow the grid, near to a line is not good and far from it not bad
local function fits()
  return not D.fit or (D.fit.fit or 0) <= 0.6 and not D.fit.better
end
-- beside a louder hit that has the line: it goes along with it, so it is no mistake
local function echo(p)
  return p.second and p.how ~= "hand"
end
-- quiet while a hit is close enough, then amber, then red
local function heat(ms)
  if not fits() then
    return C.fx_good
  end
  local t = (abs(ms) - max(6, doc.set.leave)) / 30
  if t <= 0 then
    return C.fx_good
  end
  return t < 0.5 and mix(C.fx_good, C.fx_off, min(1, 0.35 + t * 1.3))
    or mix(C.fx_off, C.fx_bad, min(1, (t - 0.5) * 2))
end
-- brings the waveform between two source times, with some room for scrolling
local function columns(z, m, a, b)
  local want = min(48000, pps * 2 / max(0.05, m.rate))
  if z.hi and z.a <= a and z.b >= b and z.res >= want * 0.8 and z.res <= want * 3.2 then
    return
  end
  local room = (b - a) * 0.4
  local from, to = max(z.from - 0.05, a - room), min(z.to + 0.05, b + room)
  from, to = min(from, a), max(to, b)
  local res = min(48000, want * 1.25)
  local n = max(2, ceil((to - from) * res))
  res = n / (to - from)
  local hi, lo = {}, {}
  local function piece(p, q, shift, i, count)
    if count < 1 then
      return
    end
    local h, l, final = ear.wave(m.src, p - shift, q - shift, count)
    if final == false then
      z.due = r.time_precise() + 0.1
    end
    for k = 1, count do
      hi[i + k], lo[i + k] = h[k] or 0, l[k] or 0
    end
  end
  if not z.long then -- silence before and behind the file
    local k1, k2 = max(0, min(n, ceil(-from * res))), max(0, min(n, floor((m.size - from) * res)))
    for k = 1, n do
      if k <= k1 or k > k2 then
        hi[k], lo[k] = 0, 0
      end
    end
    if k2 > k1 then
      piece(from + k1 / res, from + k2 / res, 0, k1, k2 - k1)
    end
  else
    local i, p = 0, from
    while p < to - 1e-9 and i < n do
      local round_ = floor(p / z.long + 1e-9)
      local q = min(to, (round_ + 1) * z.long)
      local e = q >= to - 1e-9 and n or min(n, round((q - from) * res))
      piece(p, q, round_ * z.long, i, e - i)
      i, p = e, q
    end
  end
  z.hi, z.lo, z.a, z.b, z.res, z.n = hi, lo, from, to, res, n
end
local function loudness(z, m) -- a quiet recording is drawn larger
  if z.gain then
    return z.gain
  end
  local a, b = max(0, z.from), min(m.size, z.to)
  if z.long then
    a, b = 0, z.long
  end
  local h, l, final = ear.wave(m.src, a, max(a + 0.01, b), 800)
  if final == false then
    z.due = r.time_precise() + 0.1
  end
  local v = 0
  for i = 1, #h do
    v = max(v, h[i], -l[i])
  end
  z.gain = v > 0 and min(12, 1 / v) or 1
  return z.gain
end
-- T[x] = time in the base at the left edge of column x
local function waveform(z, m, T, y, h)
  local x0, x1 =
    max(0, floor(X(max(doc.pos, m.pos)))), min(G.w, ceil(X(min(doc.stop, m.pos + m.len))))
  if x1 <= x0 then
    return
  end
  local src = F.src
  columns(z, m, src(m, T[x0]), src(m, T[x1]))
  local hi, lo, a, res, n = z.hi, z.lo, z.a, z.res, z.n
  local mid, half = y + h / 2, (h / 2 - px(2)) * loudness(z, m)
  local c = z.ink
  local rect = gfx.rect
  local top, low = y + 1, y + h - 1
  U.set(c, 0.45)
  rect(x0, floor(mid), x1 - x0, 1, 1)
  U.set(c)
  local i = max(1, min(n, floor((src(m, T[x0]) - a) * res) + 1))
  for x = x0, x1 - 1 do
    local j = max(1, min(n, floor((src(m, T[x + 1]) - a) * res) + 1))
    local u, d = hi[i], lo[i]
    for k = i + 1, j do
      local p, q = hi[k], lo[k]
      if p > u then
        u = p
      end
      if q < d then
        d = q
      end
    end
    -- a column with soft ends: at 100 % this makes the outline smooth
    local y1, y2 = max(top, mid - u * half), min(low, mid - d * half)
    local f1, f2 = ceil(y1), floor(y2)
    if f2 > f1 then
      gfx.a = 0.94
      rect(x, f1, 1, f2 - f1, 1)
      gfx.a = 0.94 * (f1 - y1)
      rect(x, f1 - 1, 1, 1, 1)
      gfx.a = 0.94 * (y2 - f2)
      rect(x, f2, 1, 1, 1)
    elseif y2 > y1 then
      gfx.a = 0.94 * min(1, y2 - y1)
      rect(x, floor(y1), 1, 1, 1)
    end
    i = j
  end
end
local function base_times() -- each column through the plan back to the base
  local T, e = {}, (plan or D.still).edges
  for x = 0, G.w do
    local t = max(e[2], min(e[4], v0 + x / pps))
    T[x] = plan and F.back(plan, t) or t
  end
  return T
end
function D.ruler(a, b) -- the ruler and the lines of the grid
  local w, top, y0, y1 = G.w, G.ruler, G.lanes, G.lanes + G.lh
  U.rect(0, 0, w, top, C.fx_ruler)
  U.rect(0, top - 1, w, 1, C.fx_edge)
  local q0 = r.TimeMap2_timeToQN(0, a)
  local quarter = pps * (b - a) / max(1e-6, r.TimeMap2_timeToQN(0, b) - q0)
  local s = doc.set
  local fine = quarter
      / 16
      * (s.grid:match("^1/(%d+)") and 64 / tonumber(s.grid:match("^1/(%d+)")) or 4)
    >= px(7)
  -- too narrow for the grid: beats and bars only
  if not fine then
    s = { grid = "1/4", swing = 50 }
  end
  local l = lines_of("ruler", s, a, b)
  local wide = quarter >= px(9)
  local step, room = 1, quarter * 4
  while room * step < px(38) do
    step = step * 2
  end
  for _, q in ipairs(l) do
    local t, level = q[1] or q.t, q[2] or q.level
    local x = round(X(t))
    if x >= 0 and x < w and (level == 1 or level == 2 and wide or level == 3) then
      local bar = level < 3 and tonumber(bars(t):match("^(-?%d+)")) or 0
      if level > 1 or (bar - 1) % step == 0 or wide then
        U.rect(
          x,
          y0,
          max(1, px(level == 1 and 1 or 0.5)),
          G.lh,
          level == 1 and C.fx_bar or level == 2 and C.fx_beat or C.fx_div
        )
        local tick = level == 1 and top or level == 2 and px(8) or px(4)
        U.rect(x, top - tick, 1, tick, level == 1 and C.fx_bar or C.fx_beat)
      end
      if level == 1 and (bar - 1) % step == 0 then
        U.text(tostring(bar), x + px(4), 0, px(60), top - px(4), 11, C.fx_number)
      elseif level == 2 and quarter >= px(46) then
        U.text(
          (bars(t):match("^(-?%d+%.%d+)")) or "",
          x + px(4),
          0,
          px(60),
          top - px(4),
          10,
          C.fx_good,
          nil,
          0.75
        )
      end
    end
  end
end
-- From far away the hits have no room for lines of their own. Then the rail shows how the timing
-- goes through the piece: for every few pixels how far the worst hit is off, taller and warmer
-- the more. The tints show what is squeezed or pulled on the whole there, not each of the narrow parts
function D.skyline(P, first, final)
  if not see.numbers then
    return
  end
  local cell, top = px(3), G.lanes - G.ruler - px(3)
  local worst = {}
  for i = first, final do
    local p = P[i]
    local c = floor(X(p.t1) / cell)
    local v = abs(p.left)
    if v > (worst[c] or 0) and not echo(p) then
      worst[c] = v
    end
  end
  for c, v in pairs(worst) do
    local x = c * cell
    if x >= 0 and x < G.w then
      local h = max(px(1), round(top * min(1, v / 40)))
      U.rect(
        x,
        G.lanes - px(1) - h,
        cell - max(1, px(0.5)),
        h,
        heat(v),
        v <= max(6, doc.set.leave) and 0.55 or 1
      )
    end
  end
end
function D.far_tints(P, first, final)
  local cell, e, sum = px(6), plan.edges, {}
  for i = max(0, first - 1), final do
    local q = math.log(max(0.01, F.ratio(plan, i)), 2)
    if abs(q) > 0.004 then
      local a, b =
        max(0, X(i > 0 and P[i].t1 or e[2])), min(G.w, X(P[i + 1] and P[i + 1].t1 or e[4]))
      local c = floor(a / cell)
      while a < b do
        local z = min(b, (c + 1) * cell)
        sum[c] = (sum[c] or 0) + q * (z - a) / cell
        a = z
        c = c + 1
      end
    end
  end
  for c, q in pairs(sum) do
    if abs(q) > 0.01 then
      local x = c * cell
      U.rect(
        x,
        G.lanes,
        min(cell, G.w - x),
        G.lh,
        q > 0 and C.fx_slow or C.fx_quick,
        min(0.42, 0.05 + abs(q) * 0.75)
      )
    end
  end
end
-- squeezed: two arrows that meet, pulled: two that part. For everybody who cannot tell the two tints from each other
function D.arrows(P, first, final)
  local w, h = U.size("fx_pulled")
  local e = plan and plan.edges
  if not plan then
    return
  end
  for i = max(0, first - 1), final do
    local q = math.log(max(0.01, F.ratio(plan, i)), 2)
    if abs(q) > 0.02 then
      local a, b = i > 0 and P[i].t1 or e[2], P[i + 1] and P[i + 1].t1 or e[4]
      local x, z = X(a), X(b)
      x, z = max(x, 0), min(z, G.w)
      if z - x >= w + px(24) then
        U.image(
          q > 0 and "fx_pulled" or "fx_squeezed",
          round((x + z - w) / 2),
          G.ruler + (G.lanes - G.ruler - h) // 2,
          min(1, 0.7 + abs(q) * 1.5)
        )
      end
    end
  end
end
-- below each hit how far it is off, the worst first; where there is no room one is left out. From
-- far away only those that are really off
function D.numbers(P)
  if not see.numbers then
    return
  end
  local y, h, l, used = G.foot, G.fh, {}, {}
  local far = G.far
  local least_ = far and max(15, doc.set.leave) or 0
  for i = G.first, G.final do
    if round(abs(P[i].left)) >= least_ and not echo(P[i]) then
      l[#l + 1] = P[i]
    end
  end
  table.sort(l, function(a, b)
    local p, q = round(abs(a.left)), round(abs(b.left))
    if p ~= q then
      return p > q
    end
    return a.t0 < b.t0
  end)
  local cell = px(6)
  for _, p in ipairs(l) do
    local v = round(p.left)
    local s = v == 0 and "0" or string.format("%+d", v)
    local w = U.width(s, 10)
    local x = round(X(p.t1)) - w // 2
    local room = px(far and 14 or 3)
    local a, b = (x - room) // cell, (x + w + room) // cell
    local free = x >= 0 and x + w <= G.w
    for i = a, b do
      free = free and not used[i]
    end
    if free then
      for i = a, b do
        used[i] = true
      end
      U.text(s, x, y, w + px(2), h, 10, heat(p.left), nil, v == 0 and 0.6 or 1)
    end
  end
end
function D.paint()
  local w, h = G.w, G.h
  gfx.dest = CANVAS
  gfx.setimgdim(CANVAS, w, h)
  gfx.mode = 0
  local a, b = max(doc.pos, v0), min(doc.stop, v0 + w / pps)
  local x0, x1 = max(0, round(X(doc.pos))), min(w, round(X(doc.stop)))
  local top = G.ruler
  U.rect(0, 0, w, h, C.fx_back)
  U.rect(0, top, w, G.lanes - top, C.fx_rail)
  U.rect(0, G.foot, w, G.fh, C.fx_foot)
  U.rect(x0, G.lanes, x1 - x0, G.lh, C.fx_lane)
  local P = plan and plan.points or {}
  local first, final = 1, #P
  while P[first] and P[first].t1 < v0 - 60 / pps do
    first = first + 1
  end
  while final >= first and P[final].t1 > v0 + (w + 60) / pps do
    final = final - 1
  end
  G.first, G.final = first, final
  local dense = final > first and (X(P[final].t1) - X(P[first].t1)) / (final - first) or w
  G.crowd = final > first and (final - first) / max(1e-3, P[final].t1 - P[first].t1) or 0
  G.far = dense < px(4.5)
  local far = G.far
  -- squeezed and pulled parts
  if plan and far then
    D.far_tints(P, first, final)
  elseif plan then
    for i = max(0, first - 1), final do
      local q = F.ratio(plan, i)
      local s = abs(math.log(max(0.01, q), 2))
      if s > 0.004 then
        local p, z = i > 0 and P[i].t1 or plan.edges[2], P[i + 1] and P[i + 1].t1 or plan.edges[4]
        local l, e = max(0, round(X(p))), min(w, round(X(z)))
        U.rect(
          l,
          G.lanes,
          e - l,
          G.lh,
          q > 1 and C.fx_slow or C.fx_quick,
          min(0.42, 0.05 + s * 0.75)
        )
      end
    end
  end
  D.ruler(max(doc.pos - 1, v0), min(doc.stop + 1, v0 + w / pps))
  if x0 > 0 then
    U.rect(0, G.lanes, x0, G.lh, C.fx_back, 0.8)
  end
  if x1 < w then
    U.rect(x1, G.lanes, w - x1, G.lh, C.fx_back, 0.8)
  end
  local T = base_times()
  for i = 1, G.count do
    local y = G.lanes + (i - 1) * G.one
    if i > 1 then
      U.rect(0, y, w, 1, C.fx_edge)
    end
    waveform(lanes[i], doc.members[i], T, y + (i > 1 and 1 or 0), G.one - (i > 1 and 1 or 0))
    -- a region that begins later or ends earlier than the others: beside it the lane is as empty as beside all of them
    local m = doc.members[i]
    local l, e = max(x0, min(x1, round(X(m.pos)))), max(x0, min(x1, round(X(m.pos + m.len))))
    local ly, lh = y + (i > 1 and 1 or 0), G.one - (i > 1 and 1 or 0)
    if l > x0 then
      U.rect(x0, ly, l - x0, lh, C.fx_back, 0.8)
      U.rect(l - 1, ly, 1, lh, C.fx_edge)
    end
    if e < x1 then
      U.rect(e, ly, x1 - e, lh, C.fx_back, 0.8)
      U.rect(e, ly, 1, lh, C.fx_edge)
    end
  end
  -- where the hits were, then the lines
  if far then
    D.skyline(P, first, final)
  end
  if see.ghosts and not far then
    for i = first, final do
      local p = P[i]
      local x, z = round(X(p.t0)), round(X(p.t1))
      if x ~= z then
        U.rect(min(x, z), top + (G.lanes - top) // 2, abs(x - z), max(1, px(1)), C.fx_ghost, 0.7)
        U.rect(x, top + px(4), 1, G.lanes - top - px(4), C.fx_ghost, 0.7)
        if dense >= px(6) then
          for y = G.lanes, G.lanes + G.lh - 1, px(6) do
            U.rect(x, y, 1, px(3), C.fx_ghost, 0.55)
          end
        end
      end
    end
  end
  local strength = dense >= px(10) and 0.62 or dense >= px(5) and 0.42 or 0.26
  if not far then
    D.arrows(P, first, final)
  end
  for i = first, far and 0 or final do
    local p = P[i]
    local hand = p.how == "hand"
    U.rect(
      round(X(p.t1)),
      G.lanes - px(2),
      max(1, px(1)),
      G.lh + px(2),
      hand and C.fx_hand or C.fx_line,
      hand and 0.85 or strength
    )
  end
  G.grips = dense >= px(9)
  for i = first, far and 0 or final do
    local p = P[i]
    if G.grips or p.how == "hand" then
      D.grip(p, p.how == "hand" and "fx_grip_hand" or "fx_grip")
    end
  end
  D.numbers(P)
  if #doc.members > 1 then
    for i = 1, G.count do
      local y = G.lanes + (i - 1) * G.one
      if G.one >= px(24) then
        local t = lanes[i].name
        if i == G.count and #doc.members > G.count then
          t = t .. "  and " .. #doc.members - G.count .. " more"
        end
        local tw = min(px(220), U.width(t, 10))
        U.box(px(5), y + px(4), tw + px(10), px(15), px(3), C.fx_back, 0.78)
        U.text(t, px(10), y + px(4), tw + px(2), px(15), 10, lanes[i].ink)
      end
    end
  end
  U.rect(0, G.foot, w, 1, C.fx_edge)
  gfx.dest = PAGE
end
function D.grip(p, name)
  local gw, gh = U.size(name)
  U.image(
    name,
    round(X(p.t1)) + max(1, px(1)) // 2 - gw // 2,
    G.ruler + (G.lanes - G.ruler - gh) // 2
  )
end

-- the playhead lies over everything: drawn straight on the window
local function playhead()
  if not doc or not G.y or U.covered then
    return
  end
  local x = X(here())
  if x < 0 or x >= G.w then
    return
  end
  return round(x)
end
function D.head(x)
  if not x then
    return
  end
  local bottom = min(G.y + G.h, G.bottom or U.h)
  local X0, t = G.x + x, max(1, px(1))
  gfx.dest = -1
  local function bar(a, b)
    if b > a then
      U.rect(X0, a, t, b - a, WHITE, 0.9)
    end
  end
  local c = D.card_at
  if c and X0 + t > c[1] and X0 < c[1] + c[3] then
    bar(G.y + G.ruler - px(6), c[2])
    bar(c[2] + c[4], bottom)
  else
    bar(G.y + G.ruler - px(6), bottom)
  end
  local n = px(5)
  for i = 0, n - 1 do
    U.rect(
      X0 - n + i + 1,
      G.y + G.ruler - px(6) - n + i,
      max(t, 2 * (n - i) - 2 + t),
      1,
      WHITE,
      0.95
    )
  end
end
function D.over()
  D.at = playhead()
  if not U.pop then
    D.head(D.at)
  end
end
-- each round: the finished page where the line was, and the line at its new place
function D.follow()
  if U.dirty or not G.y or U.pop or U.w ~= gfx.w or U.h ~= gfx.h then
    return
  end
  local x = playhead()
  if x == D.at then
    return
  end
  -- or REAPER would make the window black before anything is drawn on it, and all had to be copied:
  -- three times the work
  gfx.dest = -1
  gfx.a, gfx.mode = 1, 0
  gfx.clear = -1
  if D.at then
    local n = px(6)
    local a, b = max(0, G.x + D.at - n), min(U.w, G.x + D.at + n + px(1))
    gfx.blit(PAGE, 1, 0, a, G.y, b - a, U.h - G.y, a, G.y, b - a, U.h - G.y)
  end
  D.at = x
  D.head(x)
end

-- buttons
-- --------------------------------------------------------------------------------------------------------------------------------------------------
-- one box with one or more parts: {id, pic or text, fn, press, tip, on = colour, off = grey, still
-- = only a text, w, menu = arrow}
function D.group(x, y, h, parts, back)
  local w = 0
  for _, q in ipairs(parts) do
    w = w + q.w
  end
  U.box(x, y, w, h, px(4), back or C.sq_btn)
  local at = x
  for i, q in ipairs(parts) do
    local a = q.off and {} or U.hit(q.id, at, y, q.w, h, q.tip)
    local side = #parts > 1 and (i == 1 and "left" or i == #parts and "right" or "none") or nil
    local function fill(c, al)
      if side == "none" then
        U.rect(at, y, q.w, h, c, al)
      else
        U.box(at, y, q.w, h, px(4), c, al, side)
      end
    end
    if q.on and not q.off then
      fill(q.on)
    end
    if q.still then
      a = {}
    elseif a.held and a.over then
      fill(BLACK, 0.25)
    elseif a.over then
      fill(WHITE, 0.07)
    end
    if i > 1 and not q.on and not parts[i - 1].on then
      U.rect(at, y + px(5), 1, h - px(10), C.sq_btn_line)
    end
    local tw = q.menu and q.w - px(14) or q.w
    local ink = (q.off or q.still) and C.sq_dim or q.ink or C.sq_text
    if q.pic then
      U.icon(q.pic, at, y, tw, h, q.off and 0.3 or 0.92)
    else
      U.text(q.text, at + px(4), y, tw - px(7), h, 11, ink, "c", q.off and 0.6 or 1)
    end
    if q.menu then
      U.icon("b_chev", at + q.w - px(16), y, px(12), h, 0.75)
    end
    if a.press or a.click then
      U.dirty = true
    end
    if a.press and q.press then
      q.press(at, y + h)
    elseif a.click and q.fn then
      q.fn()
    end
    at = at + q.w
  end
  return x + w
end
-- a pop-up field: text with the two small arrows
function D.pop(id, x, y, w, h, text, open, tip, off_, back, dim)
  local a = off_ and {} or U.hit(id, x, y, w, h, tip)
  U.box(x, y, w, h, px(4), back or C.sq_btn)
  if a.over then
    U.box(x, y, w, h, px(4), WHITE, 0.07)
  end
  U.text(text, x + px(8), y, w - px(24), h, 11, (off_ or dim) and C.sq_dim or C.sq_text)
  U.icon("updown", x + w - px(15), y, px(11), h, off_ and 0.3 or 0.7)
  if a.press then
    flush()
    open(x, y + h)
  end
end
local function grid_menu(now, choose, first)
  local m = { first, first and { "-" } or nil }
  for i, g in ipairs(F.GRIDS) do
    if i == 5 or i == 9 then
      m[#m + 1] = { "-" }
    end
    m[#m + 1] = {
      grid_name(g),
      function()
        choose(g)
      end,
      on = now == g,
    }
  end
  return m
end
local function sound_name(s)
  return s:sub(1, 1):upper() .. s:sub(2)
end
local function quantize_menu()
  local s = doc.set
  return grid_menu(s.quantize and s.grid, function(g)
    set("grid", g, "Quantize audio")
  end, {
    "Off",
    function()
      D.every("Quantize off", function(d)
        d.set.quantize = false
      end, {
        skip = function(d)
          return not d.set.quantize
        end,
      })
    end,
    on = not s.quantize,
  })
end
local SOUND = {
  precise = "best for drums, bass, keys and voices",
  default = "as set in the project settings of REAPER",
  balanced = "for very long stretches",
  tonal = "for held notes, attacks get softer",
  rhythmic = "rougher, attacks get blurred",
}
local function sound_menu()
  local m = {}
  for _, q in ipairs(F.SOUNDS) do
    m[#m + 1] = {
      sound_name(q[1]) .. (SOUND[q[1]] and ": " .. SOUND[q[1]] or ""),
      function()
        set("sound", q[1], "Flex sound")
      end,
      on = doc.set.sound == q[1],
    }
  end
  return m
end
local function edit_menu(x, y)
  flush()
  local none = off() or #chosen() == 0
  U.menu(
    {
      { "Select All Hits", A.select_all, off = off() },
      { "Select Hits That Are Off", A.select_off, off = off() },
      {
        "Deselect All",
        function()
          sel = {}
        end,
        off = none,
      },
      { "-" },
      { "Quantize Selected Hits", A.to_grid, off = none },
      { "Leave Selected Hits Alone", A.leave, off = none },
      { "-" },
      { "Reset Selected Hits", A.reset, off = none },
      { "Remove Selected Points", A.remove, off = none },
      { "-" },
      { "Reset All Hits", A.reset_all, off = off() or #doc.hand == 0 },
    },
    x,
    y
  )
end
local function functions_menu(x, y)
  flush()
  local o, n = wait(), 0
  for _, b in ipairs(all) do
    n = n + #b.set
  end
  local m = {
    { "Flex", A.power, on = not o and on_all("on"), off = o },
    { "Quantize", sub = not o and quantize_menu() or { { "Off", off = true } } },
    { "Sound", sub = not o and sound_menu() or { { "Default", off = true } } },
    { "-" },
  }
  m[5] = {
    "Flex Separately",
    function()
      A.apart()
    end,
    off = o or #all[shown].set < 2,
  }
  m[6] = { "Flex Together", A.together, off = o or #D.mates() == 0 and not D.doubt() }
  m[7] = { "-" }
  m[#m + 1] = { words(n, "Remove Flex from Region", "Remove Flex from Regions"), A.clear, off = o }
  U.menu(m, x, y)
end
local function view_menu(x, y)
  local function tick(text, name)
    return {
      text,
      function()
        switch(name)
      end,
      on = see[name],
    }
  end
  U.menu(
    {
      tick("Settings", "side"),
      { "-" },
      tick("How Far Hits Are Off", "numbers"),
      tick("Where Hits Were", "ghosts"),
      { "-" },
      tick("Catch Playhead", "catch"),
      { "Zoom to Fit", zoom_fit, on = fit, off = not doc },
      { "-" },
      {
        "Show Next Selected",
        function()
          A.next(1)
        end,
        off = #all < 2,
      },
      {
        "Show Previous Selected",
        function()
          A.next(-1)
        end,
        off = #all < 2,
      },
    },
    x,
    y
  )
end
function D.bar()
  local y, h, x = px(7), px(22), px(9)
  U.rect(0, 0, U.w, px(36), C.sq_bar)
  U.rect(0, px(36) - 1, U.w, 1, C.sq_line)
  local W, o = U.w / U.k, off()
  local s = doc and doc.set or {}
  x = D.group(
    x,
    y,
    h,
    {
      { id = "m_edit", text = "Edit", menu = true, w = px(54), press = edit_menu },
      { id = "m_fn", text = "Functions", menu = true, w = px(86), press = functions_menu },
      { id = "m_view", text = "View", menu = true, w = px(56), press = view_menu },
    }
  ) + px(8)
  -- in a narrower window there is no room for them
  if W >= 520 then
    x = D.group(
      x,
      y,
      h,
      {
        {
          id = "side",
          pic = "sq_settings",
          w = px(27),
          on = see.side and C.sq_blue,
          tip = "Settings",
          fn = function()
            switch("side")
          end,
        },
      }
    ) + px(16)
  end
  local function label(t, need)
    if W < need then
      return
    end
    local w = U.width(t, 11)
    U.text(t, x, y, w + px(2), h, 11, C.sq_dim)
    x = x + w + px(6)
  end
  label("Flex:", 560)
  x = D.group(
    x,
    y,
    h,
    {
      {
        id = "power",
        pic = "power",
        w = px(27),
        on = (on_all("on") or soon and soon.id == "power") and C.sq_blue,
        off = not doc,
        tip = on_all("on") and "Flex off: hear the region as it was" or "Flex on",
        fn = A.power,
      },
    }
  ) + px(12)
  local q, qw = on_all("quantize") or soon and soon.id == "quantize", px(W < 760 and 29 or 70)
  if x + qw <= U.w - px(4) then
    x = D.group(
      x,
      y,
      h,
      {
        {
          id = "quantize",
          pic = W < 760 and "fx_quantize" or nil,
          text = "Quantize",
          w = qw,
          on = q and C.sq_blue,
          off = not doc,
          tip = "Move all hits to the grid (Q)",
          fn = A.quantize,
        },
      }
    ) + px(16)
  end
  if W >= 480 then
    label("Snap:", 700)
    x = D.group(
      x,
      y,
      h,
      {
        {
          id = "snap",
          pic = "power",
          w = px(27),
          on = see.snap and C.sq_blue,
          tip = "A line you drag jumps to the grid. Hold Ctrl for the opposite",
          fn = function()
            switch("snap")
          end,
        },
      }
    ) + px(2)
    if W >= 620 then
      local w = px(W >= 860 and 128 or 96)
      D.pop(
        "snap_grid",
        x,
        y,
        w,
        h,
        snap_grid == "" and "As Quantize" or grid_name(snap_grid),
        function(a, b)
          U.menu(
            grid_menu(snap_grid, function(g)
              snap_grid = g
              setting("snap_grid", g)
              U.dirty = true
            end, {
              "As Quantize",
              function()
                snap_grid = ""
                setting("snap_grid", "")
                U.dirty = true
              end,
              on = snap_grid == "",
            }),
            a,
            b
          )
        end,
        "Grid for dragging"
      )
      x = x + w
    end
  end
  if #all > 1 and W >= 940 then
    x = D.which(x + px(12), y, h)
  end
  -- the right side, from the right
  local rx = U.w - px(9)
  local sw = px(W >= 900 and 90 or 56)
  if doc and G.w and rx - sw - px(48) > x + px(8) then
    U.icon("fx_large", rx - px(12), y, px(12), h, 0.8)
    rx = rx - px(20)
    local sx = rx - sw
    local range = math.log(most() / least())
    local a = U.hit("zoom", sx - px(5), y, sw + px(10), h, "Zoom")
    if a.press or a.held then
      zoom(
        least() * math.exp(range * max(0, min(1, (M.x - sx) / sw))),
        D.zoom_at and max(0, min(G.w, X(D.zoom_at))) or nil
      )
    end
    if a.press then
      local p = here()
      D.zoom_at = p > v0 and p < v0 + G.w / pps and p or nil
    elseif a.release then
      D.zoom_at = nil
    end
    D.slider(sx, y, sw, h, math.log(max(1, pps / least())) / range)
    rx = sx - px(8)
    U.icon("fx_small", rx - px(10), y, px(10), h, 0.8)
    rx = rx - px(18)
  end
  if rx - px(58) > x then
    D.group(
      rx - px(58),
      y,
      h,
      {
        {
          id = "fit",
          pic = "fx_fit",
          w = px(29),
          on = fit and doc and C.sq_blue,
          off = not doc,
          tip = "Show the whole region",
          fn = zoom_fit,
        },
        {
          id = "catch",
          pic = "fx_catch",
          w = px(29),
          on = see.catch and C.sq_blue,
          tip = "Catch playhead: the view follows it",
          fn = function()
            switch("catch")
          end,
        },
      }
    )
  end
end
-- several are selected: which one is shown, and the way to the others
local function some(l)
  return table.concat(l, "\n", 1, min(8, #l)) .. (#l > 8 and "\nand " .. #l - 8 .. " more" or "")
end
function D.which(x, y, h, short)
  local function count(i)
    return (D.players and not short and "Player " or "") .. i .. " of " .. #all
  end
  local wide = count(#all) .. ", listening 99 %"
  local t = count(shown) .. ((short or D.players) and "" or " selected")
  if rest > 0 and ready and not short then
    t = count(shown) .. ", listening " .. percent .. " %"
  end
  local tw = short and U.width(t, 11) + px(4) or U.width(wide, 11) + px(8)
  local names = {}
  if D.players then
    for i, z in ipairs(lanes) do
      names[i] = z.name
    end
  end
  local tip = (
    D.players
      and "Player " .. shown .. " of " .. #all .. ":\n" .. some(names) .. "\nThe hits of one player"
    or "The hits of one"
  )
    .. " are shown. Quantize and the settings change all "
    .. #all
    .. (D.no and "\nLeft out: " .. D.no or "")
  for _, b in ipairs(all) do
    if b.no then
      tip = tip .. ('\nLeft out: "%s". %s'):format(b.name, b.no)
      break
    end
  end
  return D.group(
    x,
    y,
    h,
    {
      {
        id = "before",
        pic = "fx_before",
        w = px(20),
        tip = "Show the one before",
        fn = function()
          A.next(-1)
        end,
      },
      { id = "which", text = t, w = tw + px(7), tip = tip, still = true },
      {
        id = "next",
        pic = "fx_next",
        w = px(20),
        tip = "Show the next one",
        fn = function()
          A.next(1)
        end,
      },
    }
  )
end
function D.slider(x, y, w, h, v, dim)
  local my, t = y + h // 2, max(2, px(3))
  v = max(0, min(1, v))
  U.box(x, my - t // 2, w, t, t // 2, C.sq_btn2)
  U.box(x, my - t // 2, floor(w * v + 0.5), t, t // 2, dim and C.sq_btn_line or C.sq_blue)
  local d = px(10)
  U.box(
    x + floor(w * v + 0.5) - d // 2,
    my - d // 2,
    d,
    d,
    d // 2,
    dim and { 140, 140, 140 } or { 214, 214, 214 }
  )
end

-- the settings at the left
-- ---------------------------------------------------------------------------------------------------------------------------------------
local function ms(v)
  return string.format("%d ms", round(v))
end
-- a line with a slider
local function value(id, label, tip, x, y, w, h, k, low, high, show, name, dim, normal)
  local s, o = doc.set, wait()
  local lw, vw = px(74), px(46)
  local sx, sw = x + lw + px(5), w - lw - vw - px(10)
  local v = s[k]
  U.text(label, x, y, lw, h, 11, C.sq_text, nil, dim and 0.6 or 1)
  local a = o and {} or U.hit("s_" .. id, sx - px(6), y, sw + px(12), h, tip)
  if a.press and M.alt then
    set(k, normal, name)
    M.held = nil
  elseif a.press then
    local at = sx + (v - low) * sw / (high - low)
    flush()
    S = { kind = "slider", id = id, at = abs(M.x - at) <= px(6) and at or M.x, x = M.x }
  end
  if a.held and S and S.id == id then
    S.at = S.at + (M.x - S.x) * (M.shift and 0.1 or 1)
    S.x = M.x
    local n = max(low, min(high, round(low + (S.at - sx) * (high - low) / sw)))
    if n ~= doc.set[k] and (work or begin(name, true)) then
      work.how = { like = MOVES[k] }
      preview(function(d)
        d.set[k] = n
        if k ~= "sense" then
          d.set.quantize = true
        end
      end)
    end
  end
  v = doc.set[k]
  D.slider(sx, y, sw, h, (v - low) / (high - low), dim or o)
  local vx = x + w - vw
  if U.typing("t_" .. id, vx + px(4), y, vw - px(6), h, 11, C.sq_text, "r") then
    return
  end
  local b = o and {} or U.hit("t_" .. id, vx, y, vw, h, "Double-click to type")
  U.text(show(v), vx, y, vw - px(2), h, 11, b.over and WHITE or C.sq_text, "r", dim and 0.6 or 1)
  if b.double then
    type_in("t_" .. id, tostring(v), function(t)
      local n = tonumber((t:gsub("[^%d,.-]", ""):gsub(",", ".")))
      if n and doc then
        n = max(low, min(high, round(n)))
        if n ~= doc.set[k] then
          set(k, n, name)
        end
      end
    end)
  end
end
D.CALM = mix(C.sq_green, WHITE, 0.12)
-- how the hits lie around their lines: before (faint) and now (strong). Left is early, right is late
function D.timing(x, y, w, h)
  local P = plan and plan.points or {}
  local foot, head_ = px(15), px(17)
  U.box(x, y, w, h, px(5), C.fx_pic)
  if not ready then
    U.text("Listening … " .. percent .. " %", x, y, w, h, 11, C.sq_dim, "c")
    return
  end
  if #P == 0 then
    U.text(#hits == 0 and "No hits found" or "No hits inside", x, y, w, h, 11, C.sq_dim, "c")
    return
  end
  -- with a feel all is shown beside the line, and marks tell where the hits usually lie: so the
  -- late snare stays a hill of its own, only narrower
  local all_, Q, feel, usual = P, {}, false, {}
  for _, p in ipairs(P) do
    if not echo(p) then
      Q[#Q + 1] = p
      feel = feel or felt(p)
    end
  end
  if #Q > 0 then
    P = Q
  end
  local off, left = feel and "off_line" or "off", feel and "left_line" or "left"
  -- places that are nearly the same get one mark, those of a few hits none
  if feel then
    local l, g = {}, {}
    for i, p in ipairs(P) do
      l[i] = (p.goal - p.grid) * 1000
    end
    table.sort(l)
    for i, v in ipairs(l) do
      local q = g[#g]
      if q and v - q[1] / q[2] < 5 then
        q[1], q[2] = q[1] + v, q[2] + 1
      else
        g[#g + 1] = { v, 1 }
      end
    end
    for _, q in ipairs(g) do
      if q[2] >= max(2, #P * 0.03) then
        usual[#usual + 1] = q[1] / q[2]
      end
    end
  end
  local far = 0
  for _, p in ipairs(P) do
    far = max(far, abs(p[off]), abs(p[left]))
  end
  local reach = far <= 18 and 20 or far <= 36 and 40 or far <= 70 and 80 or 160
  local n = w - px(16)
  local ox, mid = x + px(8), n / 2
  local base = y + h - foot
  local room = h - foot - head_ - px(3)
  local function curve(k) -- a soft hill for all hits together
    local b, o, high, width = {}, {}, 0, max(px(2.2), n * 2.2 / reach / 2)
    local r_ = ceil(width * 2.6)
    for i = -r_, n + r_ do
      b[i] = 0
    end
    for _, p in ipairs(P) do
      local i = round(mid + max(-reach, min(reach, p[k])) * (mid - 2) / reach)
      b[i] = b[i] + 0.4 + 0.6 * (p.v or 1)
    end
    local g = {}
    for d = -r_, r_ do
      g[d] = math.exp(-d * d / (2 * width * width))
    end
    for i = 0, n do
      o[i] = 0
    end
    for i, v in pairs(b) do
      if v > 0 then
        for d = -r_, r_ do
          local q = i + d
          if q >= 0 and q <= n then
            o[q] = o[q] + v * g[d]
          end
        end
      end
    end
    for i = 0, n do
      high = max(high, o[i])
    end
    return o, high
  end
  local was, a = curve(off)
  local now, b = curve(left)
  local high = max(a, b)
  local moved = plan.stats.moved > 0
  local lw = not feel and (doc.set.quantize and doc.set.on) and doc.set.leave * (mid - 2) / reach
    or 0
  if lw > 0 then
    U.rect(ox + floor(mid - lw), y + head_, ceil(2 * lw), h - foot - head_, WHITE, 0.045)
  end
  local good = fits()
  local function colour(v)
    if not good then
      return C.fx_good
    end
    if usual[1] then
      local d = 1e9
      for _, g in ipairs(usual) do
        d = min(d, abs(v - g))
      end
      v = d
    end
    local t = (abs(v) - doc.set.leave * 0.6) / 30
    return t <= 0 and D.CALM
      or t < 0.5 and mix(D.CALM, C.fx_off, t * 2)
      or mix(C.fx_off, C.fx_bad, min(1, t * 2 - 1))
  end
  -- the root keeps the small hills visible beside a high one
  local function tall(v)
    return room * (v / high) ^ 0.6
  end
  if moved then
    local l = 0
    for i = 0, n do
      local t = floor(tall(was[i]))
      U.rect(ox + i, base - t, 1, t, WHITE, 0.09)
      if t > 0 or l > 0 then
        U.rect(ox + i, base - max(t, l), 1, max(1, abs(t - l)), WHITE, 0.34)
      end
      l = t
    end
  end
  for i = 0, n do
    local t = tall(now[i])
    local f = floor(t)
    if t > 0.3 then
      local c = colour((i - mid) * reach / (mid - 2))
      U.rect(ox + i, base - f, 1, f, c, 0.82)
      U.rect(ox + i, base - f - 1, 1, 1, c, 0.82 * (t - f))
    end
  end
  U.rect(ox, base, n, 1, C.fx_pic_line)
  U.rect(ox + floor(mid), y + head_, 1, h - foot - head_, WHITE, 0.5)
  for _, g in ipairs(usual) do
    local i = ox + round(mid + max(-reach, min(reach, g)) * (mid - 2) / reach)
    U.rect(i - px(3), y + head_ - px(1), 2 * px(3) + 1, max(1, px(2)), C.fx_hand)
    U.rect(i, y + head_, 1, h - foot - head_, C.fx_hand, 0.75)
  end
  U.text(reach .. " ms early", ox, base + 1, n // 2, foot, 10, C.sq_dim)
  U.text(reach .. " ms late", ox + n // 2, base + 1, n - n // 2, foot, 10, C.sq_dim, "r")
  local t = plan.stats
  local s = moved and ms(t.before) .. " → " .. ms(t.after) .. " off on average"
    or ms(t.after) .. " off on average"
  if feel then
    s = s:gsub("off on average", "off their usual place")
  end
  U.text(s, x, y + px(2), w, px(15), 11, C.sq_text, "c")
  U.hit(
    "timing",
    x,
    y,
    w,
    h,
    #all_
      .. (#all_ == 1 and " hit" or " hits")
      .. ". Faint: as played, strong: now"
      .. (feel and ". Amber: where hits usually lie" or "")
  )
end
-- one line under the picture, mostly empty: what would fit better. Its place is always kept, so that nothing jumps
-- only the most important one, and only what the engine tells
function D.hint(x, y, w, h)
  local f = D.fit
  if not plan or not f then
    return
  end
  local on = doc.set.on and doc.set.quantize
  local ink = on and C.fx_off or nil
  local function sentence(text, c, tip)
    U.text(text, x, y, w, h, 11, c or C.sq_dim, "c")
    U.hit("hint", x, y, w, h, tip)
  end
  local function button(text, c, fn, tip)
    D.group(
      x,
      y,
      h,
      { { id = "hint", text = text, w = w, fn = fn, tip = tip, ink = c, off = wait() } }
    )
  end
  local function short(grid)
    return (grid_name(grid):gsub(" Note$", ""))
  end
  -- in a narrow window the settings are narrower too
  local function room(long, less)
    return U.width(long, 11) <= w - px(8) and long or less
  end
  local b, n, groups = f.better, #all[shown].set, D.doubt()
  if not b and not f.loose and (f.fit or 0) > 0.6 then
    sentence(
      "These hits follow no grid",
      ink,
      on and "Quantize moves them, but not into time. Switch it off, or move single hits by hand"
        or "Quantize would move them, but not into time. Move single hits by hand, or leave them as they are"
    )
  elseif groups then
    local name, l = {}, {}
    for i, m in ipairs(doc.members) do
      name[m.it] = lanes[i].name
    end
    for i, q in ipairs(groups) do
      local o = {}
      for k, it in ipairs(q) do
        o[k] = name[it]
      end
      l[i] = table.concat(o, ", ")
    end
    button(
      "Several players: flex separately",
      nil,
      function()
        A.apart(groups)
      end,
      some(l)
        .. "\nClick, and each one gets their own timing. Microphones of one kit must stay together: Functions > Flex Together"
    )
  elseif b then
    button(
      "Fits "
        .. short(b.grid)
        .. (b.swing ~= 50 and ", swing " .. b.swing .. " %" or "")
        .. " better",
      ink,
      A.fit,
      doc.set.quantize and "Click to use this grid" or "Click to use this grid. Quantize stays off"
    )
  elseif f.shift then
    local much, late = round(abs(f.shift)) .. " ms ", f.shift > 0
    local _, many = D.row()
    local what = words(many, "region", "regions")
    button(
      "All " .. much .. (late and "late" or "early") .. ": move " .. what,
      nil,
      A.move,
      "All hits are "
        .. (late and "late" or "early")
        .. " by about the same. Click to move the "
        .. what
        .. " "
        .. much
        .. (late and "to the left" or "to the right")
        .. ": nothing is stretched"
        .. (
          many > n
            and ". " .. (many - n == 1 and "The selected region that touches it goes along" or "The " .. many - n .. " selected regions that touch it go along")
          or ""
        )
    )
  elseif f.loose then
    sentence(
      "Too loose for " .. short(doc.set.grid),
      nil,
      "The hits lie so far from the lines that Quantize may take the wrong line for some of them. Try a coarser grid, or move those by hand"
    )
  elseif D.feel and not doc.set.feel then
    local much, says = D.feeling()
    button(
      room(much .. ": keep it", much:gsub("up to ", "") .. ": keep it"),
      ink,
      function()
        set("feel", true, "Flex feel")
      end,
      says
        .. ". Click to keep that: Quantize then brings each hit to its usual place, not to the line"
        .. (on and "" or ". It stays off")
    )
  elseif next(D.twice) then
    button(
      "Long stretches: use Default",
      nil,
      A.safe,
      "With "
        .. sound_name(doc.set.sound)
        .. " an attack after a very long stretch can be heard twice. Click to change the sound to Default"
    )
  end
end
function D.side()
  local x, y, w = px(12), px(36), G.cw - px(24)
  U.rect(0, y, G.cw, U.h - y, C.sq_side)
  U.rect(G.cw - 1, y, 1, U.h - y, C.sq_side_edge)
  if not doc then
    return
  end
  local s, many, o = doc.set, #doc.members, wait()
  y = y + px(8)
  U.box(x, y + px(2), px(4), px(16), px(2), lanes[1].ink)
  local short = #all > 1 and U.w / U.k < 940
  local tw = w - px(11) - (short and px(44) + U.width(#all .. " of " .. #all, 11) + px(7) or 0)
  U.text(
    many > 1
        and (doc.added > 0 and many - doc.added .. " selected, " .. doc.added .. " more move" .. (doc.added == 1 and "s" or "") .. " along" or many .. " regions as one")
      or lanes[1].name,
    x + px(11),
    y,
    tw,
    px(20),
    12,
    C.sq_text
  )
  if short then
    D.which(x + px(11) + tw, y, px(20), true)
  end
  local names, extra = {}, {}
  for i, m in ipairs(doc.members) do
    local l = m.added and extra or names
    l[#l + 1] = lanes[i].name
  end
  U.hit(
    "name",
    x,
    y,
    px(11) + tw,
    px(20),
    some(names)
      .. (#extra > 0 and "\nNot selected, but flexed together with it:\n" .. some(extra) or "")
  )
  y = y + px(25)
  local h = G.row
  local lw = px(74)
  local fx, fw = x + lw + px(5) - px(2), w - lw - px(3)
  local fh = min(h - px(3), px(20))
  local fy = (h - fh) // 2
  local q = s.quantize
  U.text("Quantize", x, y, lw, h, 11, C.sq_text)
  D.pop(
    "q_grid",
    fx,
    y + fy,
    fw,
    fh,
    q and grid_name(s.grid) or "Off (" .. s.grid .. ")",
    function(a, b)
      U.menu(quantize_menu(), a, b)
    end,
    "The grid for the hits",
    o,
    C.sq_side_box,
    not q
  )
  y = y + h
  value(
    "strength",
    "Strength",
    "How far the hits go to the grid. Alt-click: 100 %",
    x,
    y,
    w,
    h,
    "strength",
    0,
    100,
    function(v)
      return v .. " %"
    end,
    "Flex strength",
    not q,
    100
  )
  y = y + h
  value(
    "leave",
    "Leave alone",
    "A hit that is this close to the grid stays as it was played",
    x,
    y,
    w,
    h,
    "leave",
    0,
    60,
    function(v)
      return v == 0 and "Off" or ms(v)
    end,
    "Flex range",
    not q,
    F.defaults().leave
  )
  y = y + h
  U.text("Keep the feel", x, y, lw + px(4), h, 11, C.sq_text, nil, q and 1 or 0.6)
  D.group(
    fx,
    y + fy,
    fh,
    {
      {
        id = "feel",
        text = s.feel and "On" or "Off",
        w = px(42),
        on = s.feel and C.sq_blue,
        off = o,
        tip = "Beats that are always a little late or early stay so. Quantize only takes away what is loose",
        fn = function()
          set("feel", not s.feel, "Flex feel")
        end,
      },
    },
    C.sq_side_box
  )
  if D.feel then
    local _, says = D.feeling()
    U.text(
      round(abs(D.feel.ms)) .. " ms " .. (D.feel.ms > 0 and "late" or "early"),
      fx + px(48),
      y,
      fw - px(50),
      h,
      10,
      C.sq_dim,
      "r"
    )
    U.hit("felt", fx + px(48), y, fw - px(48), h, says)
  end
  y = y + h
  if F.can_swing(s.grid) then
    value(
      "swing",
      "Swing",
      "Every second line comes later. Alt-click: 50 %",
      x,
      y,
      w,
      h,
      "swing",
      50,
      75,
      function(v)
        return v .. " %"
      end,
      "Flex swing",
      not q,
      50
    )
  else
    U.text("Swing", x, y, lw, h, 11, C.sq_dim, nil, 0.6)
    U.text("only 1/8 and 1/16", fx, y, fw, h, 10, C.sq_dim, "r", 0.7)
  end
  y = y + h
  value(
    "sense",
    "Hits",
    "Fewer or more hits. Alt-click: the usual number",
    x,
    y,
    w,
    h,
    "sense",
    0,
    100,
    function(v)
      return ready and tostring(plan and #plan.points or 0) or ""
    end,
    "Flex hits",
    false,
    50
  )
  y = y + h
  U.text("Sound", x, y, lw, h, 11, C.sq_text)
  D.pop(
    "sound",
    fx,
    y + fy,
    fw,
    fh,
    sound_name(s.sound),
    function(a, b)
      U.menu(sound_menu(), a, b)
    end,
    "How REAPER stretches. "
      .. sound_name(s.sound)
      .. (SOUND[s.sound] and ": " .. SOUND[s.sound] or ""),
    o,
    C.sq_side_box
  )
  y = y + h + px(6)
  local room = U.h - y - px(9)
  local pic = G.pic and min(px(150), G.hint and room - px(24) or room) or 0
  if G.pic then
    D.timing(x, y, w, pic)
  end
  if G.hint then
    D.hint(x, y + pic + (G.pic and px(4) or 0), w, px(20))
  end
end

-- the main area
-- ------------------------------------------------------------------------------------------------------------------------------------------------------
-- a sentence above the ruler, a button beside it, or nil
local function banner()
  if not doc then
    return
  end
  if blocked then
    return blocked
  end
  if doc.foreign and not calm then
    return "These stretch markers were not set by Flex. It keeps them and starts from there.",
      "OK",
      function()
        calm = true
      end
  end
  if stale and ready and not work and doc.mixed then
    return "These regions have different Flex settings. You see those of the first one.",
      "Use for All",
      D.again
  end
  if stale and ready and not work then
    return "The region or the tempo has changed. You see the new fit, but still hear the old one.",
      "Update",
      D.again
  end
end
local function layout()
  local W = U.w / U.k
  G.note, G.answer, G.fn = banner()
  G.cw = doc and see.side and W >= 520 and px(W >= 760 and 250 or 220) or 0
  local rows, n = U.h - px(36 + 8 + 25 + 6), 7
  G.row = max(px(19), min(px(24), (rows - px(90)) // n))
  local left = rows - n * G.row
  G.pic = left >= px(62)
  G.hint = left >= px(86) or not G.pic and left >= px(22)
  G.x, G.w = G.cw, U.w - G.cw
  G.y = px(36) + (G.note and px(26) or 0)
  G.h = max(px(40), U.h - G.y)
  G.ruler, G.fh = px(22), see.numbers and px(17) or 0
  G.lanes = G.ruler + px(14)
  G.foot = G.h - G.fh
  G.lh = max(1, G.foot - G.lanes)
  G.count = doc and max(1, min(6, #doc.members, max(1, G.lh // px(20)))) or 1
  G.one = G.lh // G.count
  if doc then
    D.still = { points = {}, edges = { doc.pos, doc.pos, doc.stop, doc.stop } }
  end
end
local HOW = {
  hand = "Moved by hand",
  near = "Close enough",
  with = "Goes with its neighbour",
  quantise = "Quantized",
}
local function lateness(v)
  local n = round(v)
  return n == 0 and "on the grid" or abs(n) .. " ms " .. (n > 0 and "late" or "early")
end
function D.card(i) -- the exact numbers of a point, beside its line
  local p = plan.points[i]
  local moved, feel = abs(p.t1 - p.t0) > 5e-5, felt(p) and p.left_line
  local ink = not echo(p) and heat(p.left) or nil
  -- how far from the line, and from where it usually lies: that is the number below it
  local l = { { "Position", bars(p.t1) } }
  if feel then
    local n = round(p.left)
    if moved then
      l[2] = { "Played", lateness(p.off_line) }
    end
    l[#l + 1] = { "Now", lateness(p.left_line) }
    l[#l + 1] = { "To the feel", n == 0 and "right on it" or lateness(n), ink }
  elseif moved then
    l[2] = { "Played", lateness(p.off) }
    l[3] = { "Now", lateness(p.left), ink }
  else
    l[2] = { "Now", lateness(p.left), ink }
  end
  local a, b = 100 * F.ratio(plan, i - 1), 100 * F.ratio(plan, i)
  if abs(a - 100) > 0.4 or abs(b - 100) > 0.4 then
    l[#l + 1] = { "Stretch", string.format("%.0f %%  |  %.0f %%", a, b) }
  end
  if D.twice[i] then
    l[#l + 1] = { "Sound", "may be heard twice", C.fx_off }
  end
  local lw = px(feel and 64 or 50)
  local w, how = 0, HOW[p.how] or doc.set.on and "As played" or "Flex is off"
  for _, q in ipairs(l) do
    w = max(w, U.width(q[2], 11))
  end
  w = max(w + lw + px(4), U.width(how, 11)) + px(20)
  local h = px(21) + #l * px(16) + px(6)
  local x = G.x + round(X(p.t1)) + px(12)
  if x + w > U.w - px(4) then
    x = G.x + round(X(p.t1)) - px(12) - w
  end
  x = max(G.x + px(2), x)
  local y = G.y + G.lanes + px(8)
  if y + h > G.bottom then
    y = max(G.y + px(2), G.bottom - h - px(2))
  end
  U.box(x - 1, y - 1, w + 2, h + 2, px(6), { 96, 96, 98 })
  U.box(x, y, w, h, px(5), { 24, 24, 26 })
  U.text(
    how,
    x + px(10),
    y + px(4),
    w - px(14),
    px(17),
    11,
    p.how == "hand" and C.fx_hand or C.sq_dim
  )
  for n, q in ipairs(l) do
    local ty = y + px(21) + (n - 1) * px(16)
    U.text(q[1], x + px(10), ty, lw, px(16), 11, C.sq_dim)
    U.text(q[2], x + lw + px(14), ty, w - lw - px(18), px(16), 11, q[3] or WHITE)
  end
  D.card_at = { x - 1, y - 1, w + 2, h + 2 }
end
local function point_menu(i)
  local p = plan.points[i]
  if not sel[p.key] then
    sel = { [p.key] = true }
  end
  last = p.key
  local n = #chosen()
  local one = n == 1
  U.menu({
    { one and "Quantize Only This Hit" or "Quantize Only These Hits", A.to_grid },
    { one and "Leave This Hit Alone" or "Leave These Hits Alone", A.leave },
    { "-" },
    { "Reset", A.reset },
    { one and "Remove Point" or "Remove Points", A.remove },
    { "-" },
    { "Select All Hits", A.select_all },
    { "Select Hits That Are Off", A.select_off },
  })
end
local function add_point(t) -- under the mouse, to be dragged at once
  if t <= doc.pos + 0.01 or t >= doc.stop - 0.01 or not begin("Add flex point") then
    return
  end
  local n = #plan.points
  t = F.back(plan, t)
  preview(function(d)
    F.add(d, work.plan, F.forth(work.plan, t))
  end, true)
  local best
  for i, p in ipairs(plan.points) do
    if not best or abs(p.t0 - t) < abs(plan.points[best].t0 - t) then
      best = i
    end
  end
  if #plan.points <= n or not best or abs(plan.points[best].t0 - t) > 0.02 then
    cancel()
    return
  end
  work.old = { set = work.set, hand = work.hand }
  work.set, work.hand = copy(doc.set), copy(doc.hand)
  local p = plan.points[best]
  sel, last = { [p.key] = true }, p.key
  return best
end
local function grab(i, x)
  local p = plan.points[i]
  S = { kind = "move", key = p.key, from = p.t1, at = p.t1, x = x }
end
local function drag_points()
  if not work and not begin(words(#chosen(), "Move hit", "Move hits")) then
    S = nil
    return
  end
  S.at = S.at + (M.x - S.x) * (M.shift and 0.1 or 1) / pps
  S.x = M.x
  local t = S.at
  S.line = nil
  if (see.snap and not M.ctrl or not see.snap and M.ctrl) and not M.shift then
    S.line = snapped(t, px(9) / pps)
    t = S.line or t
  end
  local l = {}
  for i, p in ipairs(plan.points) do
    if sel[p.key] then
      l[#l + 1] = i
    end
    if p.key == S.key then
      S.i = i
    end
  end
  preview(function(d)
    shift(d, l, t - work.plan.points[S.i].t1)
  end, true)
end
function D.mouse() -- the ruler and the lanes
  local hover
  local ox, oy = G.x, G.y
  local x, t = M.x - ox, v0 + (M.x - ox) / pps
  if U.inside(ox, oy, G.w, G.h) then
    if M.wheel ~= 0 and M.ctrl then
      zoom(pps * 1.25 ^ (M.wheel / 120), x)
    elseif M.wheel ~= 0 or M.hwheel ~= 0 then
      fit = false
      v0 = v0 - (M.wheel ~= 0 and M.wheel or -M.hwheel) / 120 * G.w * 0.12 / pps
      U.dirty = true
    end
    if M.wheel ~= 0 or M.hwheel ~= 0 then
      M.wheel, M.hwheel = 0, 0
      set_view()
      t = v0 + x / pps
    end
  end
  local a = U.hit("ruler", ox, oy, G.w, G.ruler)
  if a.held then
    local p = max(0, t)
    if see.snap and not M.ctrl then
      p = snapped(p, px(7) / pps) or p
    end
    if p ~= D.sought then
      D.sought = p
      r.SetEditCurPos2(0, p, false, a.press or false)
    end
  end
  if a.release then
    D.sought = nil
    if playing() then
      r.SetEditCurPos2(0, r.GetCursorPosition(), false, true)
    end
  end
  if not plan then
    return
  end
  local b = U.hit(
    "lanes",
    ox,
    oy + G.ruler,
    G.w,
    G.h - G.ruler,
    G.far and "Too many hits here to show each one. Double-click: closer" or nil
  )
  local i = b.over and not S and near(x) or nil
  if b.press then
    U.keep = true
    flush()
    i = near(x)
    local old = not i and (M.alt or b.double) and was_at(x)
    if old then
      local k = plan.points[old].key
      sel, last = { [k] = true }, k
      A.reset()
    elseif i then
      local k = plan.points[i].key
      if M.alt or b.double then
        if not sel[k] then
          sel = { [k] = true }
        end
        last = k
        if plan.points[i].own then
          A.remove()
        else
          A.reset()
        end
      elseif M.shift then
        S = { kind = "toggle", key = k, x = x }
      else
        if not sel[k] then
          sel = { [k] = true }
        end
        last = k
        grab(i, M.x)
      end
    -- the second press may drag what it has made
    elseif b.double and M.y < oy + G.foot then
      if G.far then
        pps = max(pps * 1.5, px(30) * G.crowd)
        fit = false
        v0 = t - x / pps
        set_view()
      else
        local n = add_point(t)
        if n then
          grab(n, M.x)
        end
      end
    else
      S = { kind = "band", from = t, x = x, had = M.shift and copy(sel) or {} }
    end
    U.dirty = true
  elseif b.right then
    flush()
    i = near(x)
    if i then
      point_menu(i)
    else
      U.menu({
        {
          "Add Flex Point Here",
          function()
            if add_point(t) then
              commit()
            end
          end,
          off = t <= doc.pos or t >= doc.stop,
        },
        { "-" },
        { "Select All Hits", A.select_all },
        { "Select Hits That Are Off", A.select_off },
        {
          "Deselect All",
          function()
            sel = {}
          end,
          off = not next(sel),
        },
        { "-" },
        { "Zoom to Fit", zoom_fit, on = fit },
      })
    end
    i = nil
  end
  if b.held and S and b.moved then
    if S.kind == "toggle" then
      local k = S.key
      if not sel[k] then
        sel[k] = true
      end
      local p = plan.points[index[k]]
      if p then
        last = k
        grab(index[k], M.sx)
      end
    end
    if S.kind == "move" then
      drag_points()
    elseif S.kind == "band" then
      local p, q = min(S.from, t), max(S.from, t)
      sel = copy(S.had)
      for _, z in ipairs(plan.points) do
        if z.t1 >= p and z.t1 <= q then
          sel[z.key] = true
        end
      end
      S.to = t
    end
  end
  if b.release and S and S.kind == "toggle" and not b.moved then
    sel[S.key] = not sel[S.key] or nil
    last = S.key
  elseif b.release and S and S.kind == "band" and not b.moved and not M.shift then
    sel = {}
  end
  if S and S.kind == "move" then
    hover = index[S.key]
  else
    hover = i
  end
  return hover
end
local function pointer(shape)
  if shape ~= D.shape then
    D.shape = shape
    gfx.setcursor(shape)
  end
end
function D.main()
  local w = G.w
  if w < px(60) then
    return
  end
  if not doc then
    U.rect(G.x, G.y, w, U.h - G.y, C.fx_back)
    local mid = G.y + (U.h - G.y) // 2
    if U.h - G.y > px(110) then
      U.icon("fx_wave", G.x, mid - px(46), w, px(30), 0.16)
    end
    U.text(why, G.x + px(12), mid - px(4), w - px(24), px(20), 12, C.sq_dim, "c")
    G.y = nil
    return
  end
  set_view()
  local hover = D.mouse()
  set_view()
  local key = table.concat(
    {
      serial,
      v0,
      pps,
      w,
      G.h,
      U.k,
      #doc.members,
      tostring(see.numbers),
      tostring(see.ghosts),
      known,
      seen or "",
      G.count,
    },
    " "
  )
  if key ~= D.painted then
    D.paint()
    D.painted = key
  end
  gfx.a, gfx.mode = 1, 0
  gfx.blit(CANVAS, 1, 0, 0, 0, w, G.h, G.x, G.y, w, G.h)
  -- what the mouse touches
  local ox, oy = G.x, G.y
  local thin = max(1, px(1))
  local P = plan and plan.points or {}
  local function line(p, name, alpha)
    local x = round(X(p.t1))
    if x >= 0 and x < w then
      U.rect(ox + x, oy + G.lanes - px(2), thin, G.lh + px(2), WHITE, alpha)
      local gw, gh = U.size(name)
      U.image(name, ox + x + thin // 2 - gw // 2, oy + G.ruler + (G.lanes - G.ruler - gh) // 2)
    end
  end
  if S and S.kind == "band" and S.to then
    local a, b = max(0, X(min(S.from, S.to))), min(w, X(max(S.from, S.to)))
    U.rect(ox + a, oy + G.lanes, b - a, G.lh, C.accent, 0.18)
    U.rect(ox + a, oy + G.lanes, 1, G.lh, C.accent, 0.8)
    U.rect(ox + b - 1, oy + G.lanes, 1, G.lh, C.accent, 0.8)
  end
  if S and S.line then
    local x = round(X(S.line))
    if x >= 0 and x < w then
      U.rect(ox + x - thin, oy + G.ruler, 3 * thin, G.foot - G.ruler, C.accent, 0.55)
    end
  end
  for _, p in ipairs(P) do
    if sel[p.key] then
      if not G.far then
        line(p, "fx_grip_on", 1)
      else
        local x = round(X(p.t1))
        if x >= 0 and x < w then
          U.rect(ox + x, oy + G.lanes, thin, G.lh, C.accent, 0.5)
        end
      end
    end
  end
  D.card_at = nil
  if hover and P[hover] then
    local p = P[hover]
    line(p, sel[p.key] and "fx_grip_on" or p.how == "hand" and "fx_grip_hand" or "fx_grip", 1)
    D.card(hover)
  end
  pointer((hover or S and S.kind == "move") and 32644 or 0)
  if not ready or soon then
    if not ready then
      for i = 1, G.count do
        local m, y = doc.members[i], oy + G.lanes + (i - 1) * G.one
        local a, b = max(0, X(max(doc.pos, m.pos))), min(w, X(min(doc.stop, m.pos + m.len)))
        local z = lanes[i].job
        local x = a + (b - a) * (z.done and 1 or z.progress)
        if b > x then
          U.rect(ox + floor(x), y, ceil(b - x), G.one, C.fx_back, 0.55)
        end
        if x > a and not z.done then
          U.rect(ox + floor(x), y, thin, G.one, C.accent, 0.9)
        end
      end
    end
    local bw = soon and px(270) or px(190)
    local x, y = ox + (w - bw) // 2, oy + G.lanes + G.lh // 2 - px(17)
    U.box(x, y, bw, px(34), px(6), { 24, 24, 26 }, 0.92)
    U.text(
      "Listening … " .. percent .. " %" .. (soon and ", then " .. soon.name or ""),
      x,
      y + px(2),
      bw,
      px(20),
      12,
      C.sq_text,
      "c"
    )
    U.box(x + px(14), y + px(24), bw - px(28), px(3), px(1), C.sq_btn2)
    U.box(x + px(14), y + px(24), (bw - px(28)) * percent // 100, px(3), px(1), C.sq_blue)
  elseif #P == 0 then
    local t = doc.set.sense < 100
        and "No hits found. Move Hits to the right, or double-click to set a point."
      or "No hits found. Double-click to set a point."
    local tw = min(w - px(20), U.width(t, 11) + px(24))
    U.box(ox + (w - tw) // 2, oy + G.lanes + px(8), tw, px(22), px(5), { 24, 24, 26 }, 0.9)
    U.text(
      t,
      ox + (w - tw) // 2 + px(8),
      oy + G.lanes + px(8),
      tw - px(16),
      px(22),
      11,
      C.sq_text,
      "c"
    )
  end
  if G.note then
    local y = px(36)
    U.rect(ox, y, w, px(26), mix(C.sq_amber, BLACK, 0.62))
    U.icon("i_info", ox + px(8), y, px(16), px(26), 0.9)
    local bw = G.answer and U.width(G.answer, 11) + px(22) or 0
    U.text(G.note, ox + px(30), y, w - px(48) - bw, px(26), 11, C.sq_text)
    if G.answer then
      D.group(
        U.w - px(9) - bw,
        y + px(3),
        px(20),
        { { id = "answer", text = G.answer, w = bw, fn = G.fn } },
        mix(C.sq_amber, BLACK, 0.25)
      )
    end
  end
end
local function draw()
  D.drawing = true
  G.bottom = U.note_hit(U.h)
  layout()
  D.main()
  if G.cw > 0 then
    D.side()
  end
  D.bar()
  -- the end of every drag, wherever the mouse is
  if work and not work.nudge and (M.released or not M.held and not M.down) then
    home(commit)
  end
  if M.released or not M.down then
    S = nil
  end
  -- the keyboard stays where the last click was: Delete must not reach a region while the hand is
  -- on a hit
  U.keep = doc and (U.keep or M.pressed or M.right) or nil
  U.note_draw()
  U.over = D.over
  D.drawing = nil
end

-- keys, everything else goes to REAPER
-- -------------------------------------------------------------------------------------------------------------------------------------
local function key(c)
  local K = U.KEY
  local cap = floor(gfx.mouse_cap)
  local shift, alt = cap & 8 ~= 0, cap & 16 ~= 0
  if c == K.escape then
    if work or S then
      cancel()
      return true
    end
    if next(sel) then
      sel = {}
      U.dirty = true
      return true
    end
    return false
  end
  -- in the middle of a drag
  if work and not work.nudge then
    return true
  end
  fresh(alt and (c == K.left or c == K.right))
  local quant = (c == 113 or c == 81) and cap & 52 == 0
  if quant and doc then
    A.quantize()
    return true
  end
  if off() then
    return false
  end
  if c == K.left or c == K.right then
    if cap & 36 ~= 0 then
      flush()
      return false
    end
    local by = c == K.left and -1 or 1
    if alt then
      A.nudge(by * (shift and 10 or 1))
    else
      A.step(by)
    end
    return true
  end
  flush()
  if c == K.delete or c == 8 then
    A.delete()
    return true
  end
  if c == 1 and cap & 32 == 0 then
    A.select_all()
    return true
  end
  return false
end

-- in the background: listening, the playhead, keys that wait to be written
-- ------------------------------------------------------------------------------------------------------
local function step()
  -- another project is in front: signature() finishes here first
  if proj ~= r.EnumProjects(-1, "") then
    return
  end
  -- what is pressed now belongs to what is selected now
  D.drawing = nil
  if M.pressed or M.right then
    fresh()
  end
  listen(share())
  D.part()
  -- the key for Flex on and off
  if r.GetExtState("ReaPertinoLive", "FlexPower") ~= "" then
    r.DeleteExtState("ReaPertinoLive", "FlexPower", false)
    A.power()
  end
  if soon and ready and rest == 0 and not D.far then
    local q = soon
    soon = nil
    q.fn()
  end
  if work and work.nudge and r.time_precise() - work.at > 0.45 then
    commit()
  end
  if not doc or U.covered then
    return
  end
  -- REAPER was still making the peaks of this file: ask again
  for _, z in ipairs(lanes) do
    if z.due and r.time_precise() > z.due then
      z.due, z.hi, z.gain, D.painted = nil, nil, nil, nil
      U.dirty = true
    end
  end
  if see.catch and playing() and not fit and not S and not work and G.w then
    local p = r.GetPlayPosition2()
    local w = G.w / pps
    if p >= doc.pos and p < doc.stop and (p < v0 or p > v0 + w * 0.97) then
      v0 = p - w * 0.04
      U.dirty = true
    end
  end
  D.follow()
end
U.run({
  name = "flex",
  title = "Flex",
  command = "FLEX",
  w = 900,
  h = 300,
  dock = 0,
  draw = draw,
  signature = D.signature,
  key = key,
  step = step,
})
