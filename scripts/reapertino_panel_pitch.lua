-- Flex Pitch: the notes of a sung or played line, as bars over a piano. The second side of the Flex panel, reapertino_panel_flex.lua opens it and gives it the window.
--
-- What was sung: reapertino_pitch_ear.lua. Where each note goes: reapertino_pitch_engine.lua. How a region gets it: reapertino_pitch_region.lua. This file only shows and asks.
--
-- As in the timing view: nothing is written while something is dragged, all shows what will come; the release writes it as one undo step, Escape takes it back. The picture is
-- an image of its own that is painted only when something in it changes, what the mouse touches lies over it.
local r = reaper
return function(U, T)                          -- T: what both views share, see the end of reapertino_panel_flex.lua
local HERE = T.here
local E = dofile(HERE .. "reapertino_pitch_engine.lua")
local ear = T.voice()
local R = dofile(HERE .. "reapertino_pitch_region.lua")(E, T.flex)
local C, M, px = U.c, U.mouse, U.px
local floor, ceil, max, min, abs = math.floor, math.ceil, math.max, math.min, math.abs
local PAGE, CANVAS = 2, 4
local WHITE, BLACK = {255, 255, 255}, {0, 0, 0}
local see, setting, say = T.see, T.setting, U.say
local V = {}                                   -- what the panel calls: draw, key, step, signature, leave

-- what is shown -------------------------------------------------------------------------------------------------------------
local all, shown, picked = {}, 1, ""           -- one entry for each selected region: {it, id, doc, job, ready, no, notes, curve, name, colour, ink}
local cur                                      -- the entry that is shown and can be worked with, or nil
local why = "Select a recording of one voice or one instrument to see its notes."
local sel, last = {}, nil                      -- [note] = true: the selected notes of the shown one; the one the arrow keys start from
local work                                     -- a change that is not written yet: {name, set, notes = as they were, wide, fn, changed, nudge, at}
local S                                        -- what the mouse does
local v0, pps, fit = 0, 100, true              -- the part of the time that is seen
local top, row, tall = 72, 14, nil             -- the pitch at the upper edge, the height of a semitone in pixels, tall: chosen by hand
local serial, seen = 0, ""
local jobs = {}                                -- [who a take is] = its job of the ear
local alone = {}                               -- [who a take is] = true: the user says that it is one voice, whatever the ear thinks
local soon                                     -- a command that waits until all is heard
local percent = 0
local G, D, A = {}, {}, {}
local function round(v) return floor(v + .5) end
local function words(n, one, many) return n == 1 and one or many end
local function mix(a, b, t) return {a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t} end
local function playing() return r.GetPlayState() & 1 == 1 end
local function here() return playing() and r.GetPlayPosition2() or r.GetCursorPosition() end
local function doc() return cur and cur.doc end
local function copy(t) local o = {}; for k, v in pairs(t) do o[k] = v end return o end

local function curve(b)                        -- the correction of an entry, for what its notes and settings say now
  b.curve = E.curve(b.track, b.notes, b.doc.set); return b.curve
end
local function refresh() serial = serial + 1; U.dirty = true; if cur and cur.ready then curve(cur); D.off = nil end end
local function measure(b) return function(x, y) local q = ear.measure(b.track, x, y); return q and q.p + b.doc.tune end end
local function heard(b)                        -- the ear is done with it: the notes that are known, and those that are new
  b.track = R.track(b.doc, b.job.track); local l = {}; for i, n in ipairs(b.job.notes) do l[i] = {a = n.s0, b = n.s1, p = n.p + b.doc.tune} end
  b.notes = b.doc.notes and E.merge(b.doc.notes, l) or l; b.ready = true; b.tune, b.key = E.listen(b.notes)
  b.refused = b.job.poly and not b.doc.notes
  if b.refused then b.no = "Several notes seem to sound at once here. Flex Pitch is for one voice or one instrument that plays single notes."
  elseif #b.notes == 0 then b.no = "No notes found here. Flex Pitch is for singing and for instruments that play single notes." end
  if not b.doc.text then local root, scale = R.key(); if root then b.doc.set.root, b.doc.set.scale = root, scale end end
  if not b.no then b.doc.changed = b.doc.text ~= nil and not R.same({strange = b.doc.strange, it = b.doc.it, tk = b.doc.tk, set = b.doc.set, notes = b.notes, now = b.doc.now, start = b.doc.start, from = b.doc.from, to = b.doc.to, rounds = b.doc.rounds, len = b.doc.len, rate = b.doc.rate}, curve(b), b.track) end
end
local function take_in(b)
  b.due, b.no, b.ready, b.curve, b.refused = nil, nil, false, nil, nil; b.doc, b.no = R.read(b.it); if not b.doc then return end
  local id = R.who(b.doc); if b.id ~= id then b.id, b.job = id, nil end b.name, b.colour = R.name(b.doc), R.colour(b.doc); b.ink = U.track_ink(b.colour)
  local d = b.doc; local j = jobs[id]; if j and j.job.fault then j = nil end          -- it may work now
  local one = alone[id] or d.notes ~= nil; if j and one and not j.alone and j.job.done and j.job.poly then j = nil end          -- who has notes already is not refused later
  if not j or not (j.a <= d.from and j.b >= d.to) then
    local a, z = d.from - 2, d.to + 2; if d.loop or a <= 0 and z >= d.size then a, z = 0, d.size end          -- a little more than the region, for trimming
    j = {a = d.loop and -math.huge or a, b = d.loop and math.huge or z, alone = one, job = d.loop and ear.job(d.src, nil, nil, one) or ear.job(d.src, max(0, a), min(d.size, z), one)}; if a <= 0 then j.a = -math.huge end if z >= d.size then j.b = math.huge end jobs[id] = j
  end
  b.job = j.job; if b.job.done and not b.job.fault then heard(b) end
end
local function show(i)
  shown = i; local b = all[i]; sel, last, work, S = {}, nil, nil, nil
  if b and b.due then take_in(b) end
  cur = b and b.doc and not b.no and b or nil; if not cur then why = b and b.no or why end
  if cur and D.showed ~= cur.id then D.showed = cur.id; fit, tall, D.low = true, nil, nil end
  refresh()
end
local function gather()                        -- something was selected or changed
  local l, no = R.pick(here()); local ids, was = {}, {}; for _, b in ipairs(all) do was[b.guid] = b end
  local lead = all[shown] and all[shown].guid; all = {}
  for i, it in ipairs(l) do local g = R.guid(it); ids[i] = g; local b = was[g] or {guid = g}; b.it, b.due = it, true; all[i] = b end
  local now = table.concat(ids); local at = 1; if now == picked then for i, b in ipairs(all) do if b.guid == lead then at = i end end else soon = nil end
  why = no or why; local keep, keep_last = sel, last; local same = now == picked; picked = now
  if #all > 1 and not same then for i, b in ipairs(all) do take_in(b); if b.doc and not b.no then at = i break end end end
  local keep_jobs = {}; for _, b in ipairs(all) do if b.id then keep_jobs[b.id] = jobs[b.id] end end jobs = keep_jobs          -- the ear itself remembers what it has heard
  show(at)
  if same and cur and cur.ready then           -- the selected notes stay selected, found again by their place
    for n in pairs(keep) do local i = E.at(cur.notes, (n.a + n.b) / 2); if i then sel[cur.notes[i]] = true; if n == keep_last then last = cur.notes[i] end end end end
end
local function listen(time)
  local till, sum = r.time_precise() + time, 0; local left = 0
  local function hear(b)
    if b.due then take_in(b) end if b.no or b.ready then return 1 end
    while not b.job.done and not b.job.fault and r.time_precise() < till do b.job:step(max(.001, till - r.time_precise())) end
    if b.job.fault then b.no, jobs[b.id] = b.job.fault:gsub("%.?$", ".", 1), nil elseif b.job.done then heard(b) else return b.job.progress or 0 end
    if b == all[shown] then show(shown) end return 1
  end
  if all[shown] then sum = hear(all[shown]); if sum < 1 then left = 1 end end
  for i, b in ipairs(all) do if i ~= shown then local p = (b.no and not b.due or b.ready and not b.due) and 1 or r.time_precise() < till and hear(b) or b.job and b.job.progress or 0; sum = sum + p; if p < 1 then left = left + 1 end end end
  local p = #all > 0 and floor(100 * sum / #all) or 100; if p ~= percent then percent = p; U.dirty = true end D.left = left
end
local function waiting() return (D.left or 0) > 0 end

-- changes --------------------------------------------------------------------------------------------------------------------
local function restore(w) cur.doc.set, cur.notes = copy(w.set), w.notes; local s = {}; for n in pairs(sel) do local i = E.at(cur.notes, (n.a + n.b) / 2); if i then s[cur.notes[i]] = true; if n == last then last = cur.notes[i] end end end sel = s; refresh() end
local function cancel() local w = work; work, S, M.held = nil, nil, nil; if w and cur then restore(w) end U.dirty = true end
local function store(b)                        -- writes one entry. true, or false and why not
  local no = R.blocked(b.doc); if no then return false, no end b.doc.notes = b.notes; return R.write(b.doc, curve(b), b.track)
end
local function commit()                        -- as one undo step
  local w = work; work = nil; if not w or not cur then return end U.dirty = true
  if not w.changed or not w.wide and E.text(cur.doc.set, cur.notes) == E.text(w.set, w.notes) then restore(w) return end
  local left, done = {}, false
  U.change(w.name, function()
    for i, b in ipairs(all) do if i == shown or w.wide then
      if i ~= shown and b.due then take_in(b) end
      local ok, no = false, b.no
      if w.again and not (b.doc and b.doc.changed) then no = nil          -- Update: only what needs it, each with its own settings
      elseif not no and b.doc and b.ready then if i ~= shown and not w.again then w.fn(b.doc.set, b.notes, b); b.doc.set.on = cur.doc.set.on end ok, no = store(b) end
      if ok then done = true elseif no then left[#left + 1] = {b.name or "?", no} end end end
    return done end, 4)
  if #left > 0 then if #all == 1 then restore(w); say(left[1][2], true, 6) else say(('Left out: "%s". %s'):format(left[1][1], left[1][2]) .. (#left > 1 and " And " .. #left - 1 .. " more." or ""), true, 10) end end
  seen = nil
end
local function flush() if work and work.nudge then commit() end end
local function begin(name, wide)
  flush(); if work or not cur or not cur.ready then return false end local no = R.blocked(cur.doc); if no and not (wide and #all > 1) then say(no, true, 6) return false end
  work = {name = name, set = copy(cur.doc.set), notes = E.copy(cur.notes), wide = wide}; work.pick = {}; for i, n in ipairs(cur.notes) do if sel[n] then work.pick[i] = true end if n == last then work.last = i end end return true
end
-- shows a change of what there was at the beginning. fn(set, notes): changes these copies. The numbers of the notes stay those of the beginning
local function preview(fn, cuts)
  cur.doc.set, cur.notes = copy(work.set), E.copy(work.notes); if not cuts then sel, last = {}, nil; for i, n in ipairs(cur.notes) do n.body = work.notes[i].body; if work.pick[i] then sel[n] = true end if work.last == i then last = n end end end
  if fn(cur.doc.set, cur.notes, cur) ~= false then work.changed = true end cur.doc.set.on = true; work.fn = fn; refresh()
end
local function fresh() local s = V.signature(); if s ~= seen then seen = s end end
local function later(id, name, fn)             -- while the ear is busy: done as soon as all is heard, given again it is taken back
  if not cur and not waiting() or not waiting() then return false end soon = not (soon and soon.id == id) and {id = id, name = name, fn = fn} or nil; U.dirty = true return true
end
local function every(id, name, fn)             -- for all selected regions
  fresh(); if later(id, name, function() every(id, name, fn) end) then return end if begin(name, true) then local on = cur.doc.set.on; preview(fn); if id == "power" then cur.doc.set.on = not on; refresh() end commit() end
end
local function chosen() local o = {}; if cur and cur.notes then for i, n in ipairs(cur.notes) do if sel[n] then o[#o + 1] = i end end end return o end
local function once(name, fn) fresh(); local l = chosen(); if #l > 0 and begin(name:format(words(#l, "note", "notes"))) then preview(function(s, notes) for _, i in ipairs(l) do fn(s, notes[i]) end end); commit() end end

function A.power()
  if not cur then return end local on = cur.doc.set.on
  fresh(); if later("power", on and "Flex Pitch off" or "Flex Pitch on", A.power) then return end
  if begin(on and "Flex Pitch off" or "Flex Pitch on", true) then local fn = function(s) s.on = not on end; preview(fn); cur.doc.set.on = not on; refresh(); commit() end
end
local CALM = 30                                -- so much Steady comes with Correct, unless another amount was chosen: enough to calm a note, and it still sounds sung
function A.correct()                           -- the button and Q: all notes to their notes, and back
  if not cur then return end local on = cur.doc.set.on and cur.doc.set.correct > 0; local v = cur.amount or 100
  every("correct", on and "Pitch correction off" or "Correct pitch", function(s) s.correct = on and 0 or max(1, v); if on then cur.calm = cur.calm or s == cur.doc.set and s.steady or nil; s.steady = 0 elseif s.steady <= 0 then s.steady = cur.calm or CALM end end)
end
function A.perfect() once("Set %s to perfect pitch", function(s, n) E.perfect(s, n) end) end
function A.as_sung() once("Leave %s as sung", function(s, n) E.as_sung(n) end) end
function A.reset() once("Reset %s", function(s, n) E.reset(n) end) end
function A.reset_all() fresh(); if begin("Reset all notes") then preview(function(s, l) for _, n in ipairs(l) do E.reset(n) end end); commit() end end
function A.flat() once("Take vibrato out of %s", function(s, n) E.change(n, "vib", 0) end) end
function A.alone()                             -- the ear thinks these are several notes at once, the user knows better
  for _, b in ipairs(all) do if b.refused then alone[b.id] = true; take_in(b) end end show(shown)
end
function A.select_all() sel = {}; if cur then for _, n in ipairs(cur.notes) do sel[n] = true end last = cur.notes[1] end U.dirty = true end
function A.select_off() sel = {}; if cur then for _, n in ipairs(cur.notes) do if abs(E.beside(cur.doc.set, n, true)) > .2 then sel[n] = true end end end U.dirty = true end
function A.same()                              -- every note on the pitch of the last one: A2, A2, A2 ...
  if not last then return end local s = cur.doc.set; local p = E.named(s, last) sel = {}; for _, n in ipairs(cur.notes) do if E.named(s, n) == p then sel[n] = true end end U.dirty = true
end
function A.step(by)                            -- the arrow keys left and right: from note to note
  if not cur or #cur.notes == 0 then return end local i; for k, n in ipairs(cur.notes) do if n == last then i = k end end
  if i then i = i + by else local s = cur.doc.fold(cur.doc.place(here())); i = 1; for k, n in ipairs(cur.notes) do if n.a <= s then i = k end end end
  i = max(1, min(#cur.notes, i)); local n = cur.notes[i]; sel, last = {[n] = true}, n; D.reveal(n); U.dirty = true
end
function A.nudge(by, fine)                     -- up and down: a step of the scale; fine: cents
  if #chosen() == 0 then return end if not (work and work.nudge) then if not begin(words(#chosen(), "Move note", "Move notes")) then return end work.nudge, work.by = true, 0 end
  work.by = work.by + by; local n = work.by; work.name = words(#chosen(), "Move note", "Move notes"); work.fine = fine
  preview(function(s, notes) for i in pairs(work.pick) do local q = notes[i]; local p = E.goal(s, q); if fine then p = p + n / 100 else p = E.target(s, q); for _ = 1, abs(n) do p = E.step(s, p, n > 0 and 1 or -1) end end E.put(q, p) end end); work.at = r.time_precise()
end
function A.split(t)
  local s = cur.doc.fold(cur.doc.place(t)); local i = E.at(cur.notes, s); if not i or not begin("Split note") then return end local m = measure(cur)
  local ok; preview(function(_, notes) ok = E.split(notes, i, s, m); return ok end, true); if ok then sel, last = {[cur.notes[i + 1]] = true}, cur.notes[i + 1]; commit() else cancel(); say("There is no room for a cut here.", true, 5) end
end
function A.join()
  local l = chosen(); if #l == 0 then return end local a, b = l[1], l[#l]; if a == b then b = a + 1 end if not cur.notes[b] or not begin("Join notes") then return end local m = measure(cur)
  local ok; preview(function(_, notes) for _ = a, b - 1 do ok = E.join(notes, a, m); if not ok then break end end return ok end, true); if ok then sel, last = {[cur.notes[a]] = true}, cur.notes[a]; commit() else cancel(); say("These notes are too far apart.", true, 5) end
end
function A.clear()
  fresh(); if not cur and #all == 0 then return end work, S = nil, nil; local left
  U.change(words(#all, "Remove Flex Pitch from region", "Remove Flex Pitch from regions"), function() local done = false; for _, b in ipairs(all) do if b.due then take_in(b) end if b.doc then local ok, no = R.clear(b.doc); done = done or ok; left = left or no end end return done end, 4)
  if left then say(left, true, 6) end seen = nil
end
function A.midi()
  if not cur or not cur.ready then return end local no; U.change("Create MIDI track from notes", function() local ok; ok, no = R.midi(cur.doc, cur.notes, cur.track); return ok end, -1); if no then say(no, true, 6) end
end
function A.next(by) flush(); if #all > 1 then local n = shown; for _ = 1, #all do n = (n + by - 1) % #all + 1; if all[n].due then take_in(all[n]) end if not all[n].no then break end end show(n) end end
function A.fit_key() local k = cur and cur.key; if k then every("key", "Scale " .. E.NAMES[k.root] .. " " .. k.scale, function(s, _, b) s.root, s.scale = k.root, k.scale; s.tune = A.tuning(b) end) end end
function A.tuning(b) local t = b and b.tune; return t and abs(t) >= 12 and round(max(-50, min(50, t))) or 0 end          -- how far the whole line is beside the pitch, when that is clear
function A.fit_tune() if cur then local on = cur.doc.set.tune == 0; every("tune", "Tuning of the singer", function(s, _, b) s.tune = on and A.tuning(b) or 0 end) end end

-- the view ----------------------------------------------------------------------------------------------------------------------
local FIT = 14
local function X(t) return (t - v0) * pps end
local function Y(p) return (top - p) * row end             -- from the upper edge of the lanes to the middle of the note p + half a row
local function least() local d = cur.doc; return max(1e-3, (G.w - 2 * px(FIT)) / max(.01, d.len)) end
local function most() return max(least() * 1.5, px(3000)) end
local function set_view()
  local d = cur.doc; local lo, hi = least(), most(); if fit then pps = lo end pps = max(lo, min(hi, pps)); local room = px(FIT) / pps
  v0 = max(d.pos - room, min(max(d.pos - room, d.pos + d.len + room - G.w / pps), v0))
  if not cur.ready or #cur.notes == 0 then if not D.low then D.low, D.high = 57, 69 end
  elseif not D.low or D.low_for ~= cur.id then
    D.low, D.high, D.low_for = 200, 0, cur.id; for _, n in ipairs(cur.notes) do D.low, D.high = min(D.low, n.p, n.to or 200), max(D.high, n.p, n.to or 0) end D.low, D.high = floor(D.low), ceil(D.high); tall = nil end
  local want = G.lh / (D.high - D.low + 4); row = tall or max(px(9), min(px(22), want)); local n = G.lh / row
  if not tall and not D.scrolled or D.for_h ~= G.lh then D.for_h = G.lh; if not D.scrolled then top = (D.high + D.low) / 2 + n / 2 end end
  top = max(min(n - .5, 127.5), min(127.5, top))
end
local function zoom(to, x) x = x or G.w / 2; local t = v0 + x / pps; pps = max(least(), min(most(), to)); fit = pps <= least() * 1.001; v0 = t - x / pps; U.dirty = true end
function D.reveal(n)                           -- brings a note into the view
  local d = cur.doc; local a, b = d.time(n.a), d.time(n.b); local w = G.w and G.w / pps or 1; if a < v0 or b > v0 + w then fit = false; v0 = (a + b) / 2 - w / 2 end
  local p, h = E.goal(d.set, n), (G.lh or 100) / row; if p > top - .5 then top, D.scrolled = p + 1.5, true elseif p < top - h + .5 then top, D.scrolled = p + h - 1.5, true end
end
local function rounds() return cur.doc.rounds end -- a loop plays its notes several times: the offsets of its rounds in the source
local function visible(f)                      -- f(note, number, left edge, right edge, offset) for all notes in the window
  local d, w = cur.doc, G.w; local stop = d.pos + d.len
  for _, o in ipairs(rounds()) do for i, n in ipairs(cur.notes) do
    local a, b = max(d.pos, d.time(n.a + o)), min(stop, d.time(n.b + o)); if b > a then local x, z = X(a), X(b); if z > 0 and x < w then f(n, i, x, z, o) end end end end
end
local function heat(c) c = abs(c); return c <= 12 and C.fx_good or c < 30 and mix(C.fx_good, C.fx_off, (c - 12) / 18) or mix(C.fx_off, C.fx_bad, min(1, (c - 30) / 20)) end
local function grid(a, b)                      -- lines of the bars and beats, {{time, level}}
  local quarter = pps * (b - a) / max(1e-6, r.TimeMap2_timeToQN(0, b) - r.TimeMap2_timeToQN(0, a)); return T.flex.grid_lines({grid = quarter > px(120) and "1/16" or quarter > px(60) and "1/8" or "1/4", swing = 50}, a, b), quarter
end
local function bars(t) return r.format_timestr_pos(t + 1e-7, "", 2) end
local BLACKS = {[1] = true, [3] = true, [6] = true, [8] = true, [10] = true}
-- a smooth line through points {x, y}, thick pixels wide
local function stroke(l, c, alpha, thick, from, to)          -- between from and to it is faint: a name stands there
  U.set(c, alpha); for i = 2, #l do local a, b = l[i - 1], l[i]; if a[1] and b[1] then if from then U.set(c, a[1] >= from and a[1] < to and alpha * .28 or alpha) end for k = 0, thick - 1 do gfx.line(a[1], a[2] + k - (thick - 1) / 2, b[1], b[2] + k - (thick - 1) / 2, 1) end end end
end
local function path(n, o, shifted)             -- the sung line of a note as points of the picture, thinned to one for each pixel
  local d, tr, cv = cur.doc, cur.track, cur.curve; local q = E.body(tr, n); local l, last_x = {}, -9
  for k = 1, q.m do local i = q.i + k - 1
    if tr.p[i] then local x = X(d.time(tr.t0 + (i - 1) * tr.dt + o)); if x - last_x >= .8 then l[#l + 1] = {x, G.lanes + Y(q.heard[k] + (shifted and cv.shift[i] or 0)) }; last_x = x end end end
  return l
end
local function loud(n, x, z, o, y, h)          -- the note as a body: thick where it is loud
  local d, tr = cur.doc, cur.track; local c = {}; local w = max(1, z - x)
  for k = 0, floor(w) do local i = floor((d.place(v0 + (x + k) / pps) - o - tr.t0) / tr.dt + 1.5); local e = tr.e[max(1, min(tr.n, i))] or -90; c[k] = max(.12, min(1, 1 + (e - cur.peak + (n.gain or 0)) / 34)) end
  return c
end
function D.paint()
  local w, h = G.w, G.h; gfx.dest = CANVAS; gfx.setimgdim(CANVAS, w, h); gfx.mode = 0; local d = cur.doc; local set = d.set
  local x0, x1 = max(0, round(X(d.pos))), min(w, round(X(d.pos + d.len))); local lanes, lh = G.lanes, G.lh
  U.rect(0, 0, w, h, C.fx_back); U.rect(x0, lanes, x1 - x0, lh, C.fx_lane)
  -- the rows of the piano: black keys darker, and what lies outside of the scale darker still
  local n = floor(top); local scaled = set.scale ~= "chromatic"
  for p = n + 1, floor(top - lh / row) - 1, -1 do local y, z = max(0, Y(p + .5)), min(lh, Y(p - .5)); if z > y then y, z = round(y), round(z)
    if scaled then if not E.in_scale(set, p) then U.rect(x0, lanes + y, x1 - x0, z - y, BLACK, .26) elseif p % 12 == set.root then U.rect(x0, lanes + y, x1 - x0, z - y, WHITE, .035) end
    elseif BLACKS[p % 12] then U.rect(x0, lanes + y, x1 - x0, z - y, BLACK, .2) end
    U.rect(x0, lanes + z - 1, x1 - x0, 1, (p % 12 == 0) and C.fx_beat or C.fx_div, p % 12 == 0 and .8 or .45) end end
  -- the ruler
  U.rect(0, 0, w, G.ruler, C.fx_ruler); U.rect(0, G.ruler - 1, w, 1, C.fx_edge)
  local l, quarter = grid(max(d.pos - 1, v0), min(d.pos + d.len + 1, v0 + w / pps)); local wide, step = quarter >= px(9), 1; while quarter * 4 * step < px(38) do step = step * 2 end
  for _, q in ipairs(l) do local x = round(X(q[1])); local level = q[2]; if x >= 0 and x < w and (level == 1 or wide) then
    local bar = level == 1 and tonumber(bars(q[1]):match("^(-?%d+)")) or 0; local on = (bar - 1) % step == 0
    if level > 1 or on or wide then U.rect(x, lanes, max(1, px(level == 1 and 1 or .5)), lh, level == 1 and C.fx_bar or level == 2 and C.fx_beat or C.fx_div, level == 1 and .8 or .6); local tick = level == 1 and G.ruler or level == 2 and px(8) or px(4); U.rect(x, G.ruler - tick, 1, tick, level == 1 and C.fx_bar or C.fx_beat) end
    if level == 1 and on then U.text(tostring(bar), x + px(4), 0, px(60), G.ruler - px(4), 11, C.fx_number) elseif level == 2 and quarter >= px(46) then U.text((bars(q[1]):match("^(-?%d+%.%d+)")) or "", x + px(4), 0, px(60), G.ruler - px(4), 10, C.fx_good, nil, .75) end end end
  if cur.ready then
    if not cur.peak then local v = -90; for _, q in ipairs(cur.notes) do local b = E.body(cur.track, q); for i = b.i, b.j do v = max(v, cur.track.e[i] or -90) end end cur.peak = v end
    local ink, bh = cur.ink, max(px(7), min(px(20), round(row) - 1)); G.bh = bh; G.boxes = {}; local names = {}
    visible(function(q, i, x, z, o)
      local g = set.on and E.goal(set, q) or q.p; local moved = abs(g - q.p) > .005; local y = lanes + round(Y(g)) - bh // 2; local xa, xz = floor(max(-px(4), x)), ceil(min(w + px(4), z)); if xz - xa < 2 then xz = xa + 2 end
      if y + bh > lanes - bh and y < lanes + lh + bh then
        -- where it was sung
        if see.ghosts and moved then local yy = lanes + round(Y(q.p)) - bh // 2; U.box(xa, yy, xz - xa, bh, px(3), C.fx_ghost, .13); if abs(yy - y) > px(5) then stroke(path(q, o), C.fx_ghost, .55, 1) end end
        local hand = E.touched(q); U.box(xa, y, xz - xa, bh, px(3), ink, .30); local c = loud(q, max(0, xa), min(w, xz), o, y, bh); local base = max(0, xa)
        for k = 0, #c do local t = max(1, bh * c[k]); if base + k < xz then U.rect(base + k, y + (bh - t) / 2, 1, t, ink, .62) end end
        if hand and xz - xa > px(6) then U.rect(xa + px(2), y + bh - max(1, px(1.5)), xz - xa - px(4), max(1, px(1.5)), C.fx_hand, .95) end
        G.boxes[#G.boxes + 1] = {q, i, xa, y, xz - xa, bh, o}
        if q ~= nil and xz - xa >= px(30) and bh >= px(12) then local s = E.name(E.named(set, q)); local tw = U.width(s, 10); if xz - xa >= tw + px(12) then names[#names + 1] = {s, xa + px(5), y, tw + px(2)}; names[q] = names[q] or {}; names[q][o] = names[#names] end end
      end end)
    visible(function(q, i, x, z, o) local s = names[q] and names[q][o]; stroke(path(q, o, true), WHITE, .85, max(1, round(px(1.4))), s and s[2] - px(2), s and s[2] + s[4]) end)
    for _, s in ipairs(names) do U.text(s[1], s[2], s[3], s[4], bh, 10, WHITE, nil, .95) end
    -- how far beside its note, in cents. The worst first, where there is no room one is left out
    if see.numbers then local l = {}; for _, b in ipairs(G.boxes) do l[#l + 1] = {b, round(E.beside(set, b[1], true) * 100)} end
      table.sort(l, function(a, b) if abs(a[2]) ~= abs(b[2]) then return abs(a[2]) > abs(b[2]) end return a[1][3] < b[1][3] end); local used, cell = {}, px(6)
      for _, q in ipairs(l) do local b, v = q[1], q[2]; local s = v == 0 and "0" or ("%+d"):format(v); local tw = U.width(s, 10); local x = b[3] + (b[5] - tw) // 2; local a, z = (x - px(3)) // cell, (x + tw + px(3)) // cell; local free = x >= 0 and x + tw <= w
        for k = a, z do free = free and not used[k] end if free then for k = a, z do used[k] = true end U.text(s, x, G.foot, tw + px(2), G.fh, 10, heat(v), nil, v == 0 and .6 or 1) end end end
  end
  if x0 > 0 then U.rect(0, lanes, x0, lh, C.fx_back, .8) end if x1 < w then U.rect(x1, lanes, w - x1, lh, C.fx_back, .8) end
  if G.fh > 0 then U.rect(0, G.foot, w, 1, C.fx_edge) end gfx.dest = PAGE
end
function D.piano()                             -- the keys at the left edge
  local x, y0, w = G.cw, G.y + G.lanes, G.kw; U.rect(x, G.y, w, G.h, C.fx_ruler); local on = D.sounding
  for p = floor(top) + 1, floor(top - G.lh / row) - 1, -1 do local y, z = max(0, round(Y(p + .5))), min(G.lh, round(Y(p - .5))); if z > y then
    local black = BLACKS[p % 12]; U.rect(x, y0 + y, w - 1, z - y - 1, black and {44, 44, 46} or {206, 206, 208}); if black then U.rect(x + floor(w * .64), y0 + y, w - 1 - floor(w * .64), z - y - 1, {206, 206, 208}); U.rect(x + floor(w * .64), y0 + (y + z) // 2, w - 1 - floor(w * .64), 1, {130, 130, 132}) end
    if p == on then U.rect(x, y0 + y, w - 1, z - y - 1, C.accent, .75) end
    if p % 12 == 0 and z - y >= px(9) then U.text(E.name(p), x, y0 + y, w - px(4), z - y - 1, 10, {40, 40, 42}, "r") end end end
  U.rect(x + w - 1, G.y, 1, G.h, C.fx_edge); U.rect(x, G.y, w, G.ruler, C.fx_ruler); U.rect(x, G.y + G.foot, w, G.fh, C.fx_foot)
end

-- the handles of a note, as in Logic: above it the beginning, the pitch and the end, below it loudness, vibrato and formants ------------------------------------
local HANDLES = {{"t0", 0, -1, "Bend the beginning"}, {"fine", .5, -1, "Fine pitch"}, {"t1", 1, -1, "Bend the end"}, {"gain", 0, 1, "Loudness"}, {"vib", .5, 1, "Vibrato"}, {"form", 1, 1, "Formants: bigger or smaller voice"}}
local function handles(b)                      -- their places: {kind, x, y, text}; a short note only has those in its middle
  local o, x, y, w, h = {}, b[3], b[4], b[5], b[6]; local short, gap = w < px(34), px(6)
  for _, q in ipairs(HANDLES) do if not short or q[2] == .5 then o[#o + 1] = {q[1], x + px(3) + (w - px(6)) * q[2], q[3] < 0 and y - gap or y + h + gap, q[4]} end end return o
end
local function box_at(x, y, wide)              -- the note under the mouse; wide: also around it, where its handles are
  local best, d; for _, b in ipairs(G.boxes or {}) do local e = wide and px(12) or px(1); if x >= b[3] - px(3) and x < b[3] + b[5] + px(3) and y >= b[4] - e and y < b[4] + b[6] + e then
    local q = abs(y - b[4] - b[6] / 2) + (x < b[3] and b[3] - x or x > b[3] + b[5] and x - b[3] - b[5] or 0) * 2; if not d or q < d then best, d = b, q end end end return best
end
local SHOW = {gain = function(v) return ("%+.1f dB"):format(v or 0) end, vib = function(v) return ("%d %%"):format(round((v or 1) * 100)) end, form = function(v) return ("%+.1f st"):format(v or 0) end, steady = function(v) return ("%d %%"):format(round(v or 0)) end, t0 = function(v) return ("%+d ct"):format(round((v or 0) * 100)) end}; SHOW.t1 = SHOW.t0
function D.card(b)                             -- the exact numbers of a note, beside it
  local n, set = b[1], cur.doc.set; local g = set.on and E.goal(set, n) or n.p; local l = {}
  if abs(g - n.p) > .005 then l[1] = {"Sung", E.name(n.p, true)} end l[#l + 1] = {abs(g - n.p) > .005 and "Now" or "Pitch", E.name(g, true), heat(E.beside(set, n, true) * 100)}
  for _, q in ipairs {{"t0", "Beginning"}, {"t1", "End"}, {"vib", "Vibrato"}, {"steady", "Steady"}, {"gain", "Loudness"}, {"form", "Formants"}} do if n[q[1]] or S and S.kind == q[1] then l[#l + 1] = {q[2], SHOW[q[1]](n[q[1]])} end end
  local lw, w = px(56), 0; for _, q in ipairs(l) do w = max(w, U.width(q[2], 11)) end w = w + lw + px(24); local h = #l * px(16) + px(8)
  local x, y = G.x + b[3] + b[5] + px(12), G.y + b[4] + b[6] // 2 - h // 2          -- beside the note, or below or above it where there is no room beside it
  if x + w > U.w - px(4) then x = G.x + b[3] - px(12) - w; if x < G.x + px(2) then x = max(G.x + px(2), min(U.w - w - px(4), M.x - w // 2)); y = G.y + b[4] + b[6] + px(18); if y + h > G.bottom - px(4) then y = G.y + b[4] - px(18) - h end end end
  y = max(G.y + G.lanes + px(2), min(G.bottom - h - px(4), y))
  U.box(x - 1, y - 1, w + 2, h + 2, px(6), {96, 96, 98}); U.box(x, y, w, h, px(5), {24, 24, 26})
  for i, q in ipairs(l) do local ty = y + px(4) + (i - 1) * px(16); U.text(q[1], x + px(10), ty, lw, px(16), 11, C.sq_dim); U.text(q[2], x + lw + px(14), ty, w - lw - px(18), px(16), 11, q[3] or WHITE) end
  D.card_at = {x - 1, y - 1, w + 2, h + 2}
end
local function note_menu(b, t)
  local n = b[1]; if not sel[n] then sel = {[n] = true} end last = n; local one = #chosen() == 1
  U.menu {{"Set to Perfect Pitch", A.perfect}, {"Leave as Sung", A.as_sung}, {"Take Vibrato Out", A.flat}, {"-"}, {"Reset", A.reset}, {"-"}, {"Split Here", function() A.split(t) end}, {one and "Join with Next Note" or "Join Notes", A.join}, {"-"}, {"Select All Notes", A.select_all}, {"Select Notes on the Same Pitch", A.same}, {"Select Notes That Are Off", A.select_off}}
end
local NAMES = {move = {"Move note", "Move notes"}, fine = {"Fine pitch", "Fine pitch"}, t0 = {"Bend beginning of note", "Bend beginning of notes"}, t1 = {"Bend end of note", "Bend end of notes"}, gain = {"Loudness of note", "Loudness of notes"}, vib = {"Vibrato of note", "Vibrato of notes"}, form = {"Formants of note", "Formants of notes"}}
local SPAN = {t0 = 1, t1 = 1, gain = 5, vib = 1.2, form = 2}          -- how much 40 pixels are
local function drag()
  if not work then if not begin(NAMES[S.kind][#chosen() == 1 and 1 or 2]) then S = nil return end end
  S.at = S.at + (S.y - M.y) * (M.shift and .1 or 1); S.y = M.y; local free = see.snap == (M.ctrl or false); local k, up = S.kind, S.at
  preview(function(s, notes)
    if k == "move" then local d = up / row; local lead = notes[S.i]; local from = E.goal(s, lead); local whole = not free and not M.shift; local steps = 0          -- a flat C two higher is a D, and so for all that are selected
      if whole then steps = E.nearest(s, from + d) - E.target(s, lead); if abs(up) < 3 then d = 0 end end
      for i in pairs(work.pick) do local q = notes[i]; local p = E.goal(s, q) + d; if whole then p = E.nearest(s, E.target(s, q) + steps) end if abs(d) > 1e-9 then E.put(q, p) end end
    elseif k == "fine" then for i in pairs(work.pick) do local q = notes[i]; if abs(up) >= 1 then E.put(q, E.goal(s, q) + up / px(120)) end end
    else for i in pairs(work.pick) do local q = notes[i]; E.change(q, k, (q[k] or k == "vib" and 1 or 0) + up / px(40) * SPAN[k]) end end end)
end
function D.mouse()
  local hover, handle; local ox, oy = G.x, G.y; local x, y = M.x - ox, M.y - oy; local t = v0 + x / pps; if not cur.ready then D.hands = nil end
  if U.inside(G.cw, oy, G.w + G.kw, G.h) and (M.wheel ~= 0 or M.hwheel ~= 0) then local on = M.x >= ox
    if M.wheel ~= 0 and (M.ctrl and M.shift or M.ctrl and not on) then local p = top - (y - G.lanes) / row; row = max(px(7), min(px(40), row * 1.15 ^ (M.wheel / 120))); tall, D.scrolled = row, true; top = p + (y - G.lanes) / row
    elseif M.wheel ~= 0 and M.ctrl then zoom(pps * 1.25 ^ (M.wheel / 120), x) elseif M.wheel ~= 0 and (M.shift or not on) then top, D.scrolled = top + M.wheel / 120 * 2, true
    else fit = false; v0 = v0 - (M.wheel ~= 0 and M.wheel or -M.hwheel) / 120 * G.w * .12 / pps end M.wheel, M.hwheel, U.dirty = 0, 0, true; set_view(); t = v0 + x / pps end
  local a = U.hit("ruler", ox, oy, G.w, G.ruler)
  if a.held then local p = max(0, t); if p ~= D.sought then D.sought = p; r.SetEditCurPos2(0, p, false, a.press or false) end end if a.release then D.sought = nil; if playing() then r.SetEditCurPos2(0, r.GetCursorPosition(), false, true) end end
  if not cur.ready then return end
  local b = U.hit("lanes", ox, oy + G.lanes, G.w, G.h - G.lanes)
  if b.over and not S then
    -- a handle first: those of the note the mouse came from
    if D.hands and D.hands.serial == serial then for _, q in ipairs(D.hands) do if abs(x - q[2]) <= px(6) and abs(y - q[3]) <= px(6) then handle, hover = q, D.hands.box end end end
    hover = hover or box_at(x, y) or box_at(x, y, true)
  end
  if b.press then U.keep = true; flush()
    if hover then local n = hover[1]; if not sel[n] and not (M.shift and not handle) then sel = {[n] = true} end last = n
      if (M.alt or b.double) and not handle then A.reset() elseif (M.alt or b.double) and handle then local k = handle[1]; once(NAMES[k][1], function(_, q) if k == "fine" then q.to = nil else E.change(q, k, k == "vib" and 1 or 0) end end)
      elseif M.shift and not handle then S = {kind = "toggle", n = n} else S = {kind = handle and handle[1] or "move", i = hover[2], o = hover[7], at = 0, y = M.y} end
    else S = {kind = "band", x = x, y = y, had = M.shift and copy(sel) or {}} end U.dirty = true
  elseif b.right then flush(); if hover then note_menu(hover, t) else U.menu {{"Select All Notes", A.select_all}, {"Select Notes That Are Off", A.select_off}, {"Deselect All", function() sel = {} end, off = not next(sel)}, {"-"}, {"Zoom to Fit", function() fit, tall, D.scrolled = true, nil, nil; U.dirty = true end}} end end
  if b.held and S and b.moved then
    if S.kind == "band" then S.x2, S.y2 = x, y; local xa, xb, ya, yb = min(S.x, x), max(S.x, x), min(S.y, y), max(S.y, y); sel = copy(S.had); for _, q in ipairs(G.boxes) do if q[3] < xb and q[3] + q[5] > xa and q[4] < yb and q[4] + q[6] > ya then sel[q[1]] = true; last = q[1] end end
    elseif S.kind ~= "toggle" then drag() end end
  if b.release and S and S.kind == "toggle" and not b.moved then sel[S.n] = not sel[S.n] or nil elseif b.release and S and S.kind == "band" and not b.moved and not M.shift then sel = {} end
  if S and S.i then for _, q in ipairs(G.boxes) do if q[2] == S.i and q[7] == S.o then hover = q end end end
  return hover, handle
end
local function outline(x, y, w, h, c, a) local t = max(1, px(1.25)); U.rect(x + px(2), y - t, w - px(4), t, c, a); U.rect(x + px(2), y + h, w - px(4), t, c, a); U.rect(x - t, y + px(2), t, h - px(4), c, a); U.rect(x + w, y + px(2), t, h - px(4), c, a) end
function D.main()
  local w = G.w; if w < px(60) then return end
  if not cur then U.rect(G.cw, G.y, U.w - G.cw, U.h - G.y, C.fx_back); local mid = G.y + (U.h - G.y) // 2; if U.h - G.y > px(110) then U.icon("fx_notes", G.cw, mid - px(46), U.w - G.cw, px(30), .16) end
    local l = U.wrap(waiting() and "Listening … " .. percent .. " %" or why, 12, min(px(460), U.w - G.cw - px(24)), 3); for i, s in ipairs(l) do U.text(s, G.cw + px(12), mid - px(4) + (i - 1) * px(18), U.w - G.cw - px(24), px(20), 12, C.sq_dim, "c") end
    local b = all[shown]; local y, wide = mid + px(6) + #l * px(18), px(190); if b and b.refused and not waiting() and y + px(24) < U.h and wide < U.w - G.cw then
      T.group(G.cw + (U.w - G.cw - wide) // 2, y, px(20), {{id = "alone", text = "It is one voice: show its notes", w = wide, fn = A.alone, tip = "For a voice in a room with much echo, which sounds like several. Look over the notes then: echo hides some and joins others"}}) end
    G.y = nil return end
  set_view(); local function paint() local key = table.concat({serial, v0, pps, top, row, w, G.h, U.k, tostring(see.numbers), tostring(see.ghosts), tostring(cur.ready), cur.id}, " "); if key ~= D.painted then D.paint(); D.painted = key end end
  paint(); local hover, handle = D.mouse(); set_view(); paint(); gfx.a, gfx.mode = 1, 0; gfx.blit(CANVAS, 1, 0, 0, 0, w, G.h, G.x, G.y, w, G.h); D.piano()
  local ox, oy = G.x, G.y; D.card_at = nil
  if cur.ready then
    if S and S.i then for _, q in ipairs(G.boxes) do if q[2] == S.i and q[7] == S.o then hover = q end end elseif hover then local h; for _, q in ipairs(G.boxes) do if q[1] == hover[1] and q[7] == hover[7] then h = q end end hover = h end
    U.clip_draw = nil
    for _, q in ipairs(G.boxes) do if sel[q[1]] then local xa, xz = max(0, q[3]), min(w, q[3] + q[5]); if q[4] >= G.lanes - 1 and q[4] + q[6] <= G.lanes + G.lh + 1 and xz > xa then outline(ox + xa, oy + q[4], xz - xa, q[6], WHITE, 1) end end end
    if S and S.kind == "band" and S.x2 then local xa, xb, ya, yb = max(0, min(S.x, S.x2)), min(w, max(S.x, S.x2)), max(G.lanes, min(S.y, S.y2)), min(G.foot, max(S.y, S.y2)); U.rect(ox + xa, oy + ya, xb - xa, yb - ya, C.accent, .16); outline(ox + xa, oy + ya, xb - xa, yb - ya, C.accent, .7) end
    D.hands = nil
    if hover and hover[4] >= G.lanes - px(2) and hover[4] + hover[6] <= G.lanes + G.lh + px(2) then
      if not sel[hover[1]] then local xa, xz = max(0, hover[3]), min(w, hover[3] + hover[5]); outline(ox + xa, oy + hover[4], xz - xa, hover[6], WHITE, .55) end
      if not S or S.i then D.hands = handles(hover); D.hands.box, D.hands.serial = hover, serial
        for _, q in ipairs(D.hands) do local on = S and S.kind == q[1] or handle and handle[1] == q[1]; if not (S and S.kind ~= "move" and not on) then local s = px(on and 9 or 7); if q[2] >= 0 and q[2] < w then U.box(ox + round(q[2]) - s // 2 - 1, oy + round(q[3]) - s // 2 - 1, s + 2, s + 2, (s + 2) // 2, BLACK, .7); U.box(ox + round(q[2]) - s // 2, oy + round(q[3]) - s // 2, s, s, s // 2, on and C.accent or WHITE) end end end end
      D.card(hover); if handle and not S then U.tip("h_" .. handle[1], handle[4] .. ": drag up or down. Double-click: take it back") end
    end
  else local bw = soon and px(270) or px(190); local x, y = ox + (w - bw) // 2, oy + G.lanes + G.lh // 2 - px(17); U.box(x, y, bw, px(34), px(6), {24, 24, 26}, .92); U.text("Listening … " .. percent .. " %" .. (soon and ", then " .. soon.name or ""), x, y + px(2), bw, px(20), 12, C.sq_text, "c")
    U.box(x + px(14), y + px(24), bw - px(28), px(3), px(1), C.sq_btn2); U.box(x + px(14), y + px(24), floor((bw - px(28)) * percent / 100), px(3), px(1), C.accent) end
  T.pointer(handle and 32645 or S and S.i and 32645 or 0)
  if G.note then local y = px(36); U.rect(G.cw, y, U.w - G.cw, px(26), mix(C.sq_amber, BLACK, .62)); U.icon("i_info", G.cw + px(8), y, px(16), px(26), .9); local bw = G.answer and U.width(G.answer, 11) + px(22) or 0; U.text(G.note, G.cw + px(30), y, U.w - G.cw - px(48) - bw, px(26), 11, C.sq_text)
    if G.answer then T.group(U.w - px(9) - bw, y + px(3), px(20), {{id = "answer", text = G.answer, w = bw, fn = G.fn}}, mix(C.sq_amber, BLACK, .25)) end end
end

-- the bar and the settings ---------------------------------------------------------------------------------------------------------------------
local function scale_menu(x, y)
  local s = cur.doc.set; local roots, m = {}, {}; for k = 0, 11 do roots[k + 1] = {E.NAMES[k], function() every("scale", "Scale", function(q) q.root = k; if q.scale == "chromatic" then q.scale = "major" end end) end, on = s.root == k and s.scale ~= "chromatic"} end
  local root, scale = R.key(); if root then m[1] = {"Key of the Project: " .. E.NAMES[root] .. " " .. scale, function() every("scale", "Scale", function(q) q.root, q.scale = root, scale end) end, on = s.root == root and s.scale == scale}; m[2] = {"-"} end
  if cur.key and cur.key.sure > .4 then table.insert(m, root and 2 or 1, {"Key of These Notes: " .. E.NAMES[cur.key.root] .. " " .. cur.key.scale, A.fit_key, on = s.root == cur.key.root and s.scale == cur.key.scale}); if not root then m[2] = {"-"} end end
  local t = s.tune ~= 0 and s.tune or A.tuning(cur); if t ~= 0 then m[#m + 1] = {"Allow for " .. abs(t) .. " Cents " .. (t > 0 and "Sharp" or "Flat"), A.fit_tune, on = s.tune ~= 0}; m[#m + 1] = {"-"} end
  m[#m + 1] = {"Root", sub = roots}; m[#m + 1] = {"-"}; for i, q in ipairs(E.SCALES) do m[#m + 1] = {q[2], function() every("scale", "Scale", function(z) z.scale = q[1] end) end, on = s.scale == q[1]}; if i == 1 then m[#m + 1] = {"-"} end end U.menu(m, x, y)
end
local function scale_name(s) if s.scale == "chromatic" then return "All Notes" end for _, q in ipairs(E.SCALES) do if q[1] == s.scale then return E.NAMES[s.root] .. " " .. q[2] end end end
local function edit_menu(x, y)
  flush(); local none, o = #chosen() == 0, not (cur and cur.ready)
  U.menu({{"Select All Notes", A.select_all, off = o}, {"Select Notes That Are Off", A.select_off, off = o}, {"Select Notes on the Same Pitch", A.same, off = not last}, {"Deselect All", function() sel = {} end, off = none}, {"-"},
    {"Set to Perfect Pitch", A.perfect, off = none}, {"Leave as Sung", A.as_sung, off = none}, {"Take Vibrato Out", A.flat, off = none}, {"-"}, {"Join Notes", A.join, off = none}, {"-"}, {"Reset Selected Notes", A.reset, off = none}, {"Reset All Notes", A.reset_all, off = o}}, x, y)
end
local function functions_menu(x, y)
  flush(); local o, none = not (cur and cur.ready), true; for _, b in ipairs(all) do if b.doc and b.doc.text then none = false end end U.menu({{"Flex Pitch", A.power, on = not o and cur.doc.set.on, off = o}, {"Correct Pitch", A.correct, on = not o and cur.doc.set.correct > 0, off = o}, {"-"}, {"Create MIDI Track from Notes", A.midi, off = o}, {"-"}, {words(#all, "Remove Flex Pitch from Region", "Remove Flex Pitch from Regions"), A.clear, off = none}}, x, y)
end
local function view_menu(x, y)
  local function tick(text, name) return {text, function() T.switch(name) end, on = see[name]} end
  U.menu({tick("Settings", "side"), {"-"}, tick("How Far Notes Are Off", "numbers"), tick("Where Notes Were", "ghosts"), {"-"}, tick("Catch Playhead", "catch"), {"Zoom to Fit", function() fit, tall, D.scrolled = true, nil, nil; U.dirty = true end, on = fit and not tall, off = not cur}, {"-"}, {"Show Next Selected", function() A.next(1) end, off = #all < 2}, {"Show Previous Selected", function() A.next(-1) end, off = #all < 2}}, x, y)
end
function D.which(x, y, h)
  local t = shown .. " of " .. #all; return T.group(x, y, h, {{id = "before", pic = "fx_before", w = px(20), tip = "Show the one before", fn = function() A.next(-1) end}, {id = "which", text = t, w = U.width(t, 11) + px(11), tip = "The notes of one region are shown. The settings change all " .. #all, still = true}, {id = "next", pic = "fx_next", w = px(20), tip = "Show the next one", fn = function() A.next(1) end}})
end
function D.bar()
  local y, h, x = px(7), px(22), px(9); U.rect(0, 0, U.w, px(36), C.sq_bar); U.rect(0, px(36) - 1, U.w, 1, C.sq_line); local W = U.w / U.k
  x = T.group(x, y, h, {{id = "m_edit", text = "Edit", menu = true, w = px(54), press = edit_menu}, {id = "m_fn", text = "Functions", menu = true, w = px(86), press = functions_menu}, {id = "m_view", text = "View", menu = true, w = px(56), press = view_menu}}) + px(8)
  if W >= 520 then x = T.group(x, y, h, {{id = "side", pic = "sq_settings", w = px(27), on = see.side and C.sq_blue, tip = "Settings", fn = function() T.switch("side") end}}) + px(16) end
  x = T.modes(x, y, h, W) + px(8); local on = cur and cur.doc.set.on
  x = T.group(x, y, h, {{id = "power", pic = "power", w = px(27), on = on and C.sq_blue, off = not cur, tip = on and "Flex Pitch off: hear the region as it was sung" or "Flex Pitch on", fn = A.power}}) + px(12)
  local q, qw = on and cur.doc.set.correct > 0 or soon and soon.id == "correct", px(66); if x + qw <= U.w - px(4) then x = T.group(x, y, h, {{id = "correct", text = "Correct", w = qw, on = q and C.sq_blue, off = not cur, tip = "Move all notes to the scale and calm them a little (Q)", fn = A.correct}}) + px(16) end
  if W >= 700 then local w = U.width("Snap:", 11); U.text("Snap:", x, y, w + px(2), h, 11, C.sq_dim); x = x + w + px(6) end
  if W >= 520 then x = T.group(x, y, h, {{id = "snap", pic = W >= 700 and "power" or nil, text = W < 700 and "Snap" or nil, w = px(W >= 700 and 27 or 42), on = see.snap and C.sq_blue, tip = "A note you drag jumps from note to note. Hold Ctrl for the opposite", fn = function() T.switch("snap") end}}) + px(12) end
  if #all > 1 and W >= 940 then x = D.which(x, y, h) end
  local rx, sw = U.w - px(9), px(W >= 900 and 90 or 56)
  if cur and G.w and G.w > 0 and G.y and rx - sw - px(48) > x + px(8) then
    U.icon("fx_large", rx - px(12), y, px(12), h, .8); rx = rx - px(20); local sx = rx - sw; local range = math.log(most() / least()); local a = U.hit("zoom", sx - px(5), y, sw + px(10), h, "Zoom")
    if a.press or a.held then zoom(least() * math.exp(range * max(0, min(1, (M.x - sx) / sw))), D.zoom_at and max(0, min(G.w, X(D.zoom_at))) or nil) end
    if a.press then local p = here(); D.zoom_at = p > v0 and p < v0 + G.w / pps and p or nil elseif a.release then D.zoom_at = nil end
    T.slider(sx, y, sw, h, math.log(max(1, pps / least())) / range); rx = sx - px(8); U.icon("fx_small", rx - px(10), y, px(10), h, .8); rx = rx - px(18)
  end
  if rx - px(58) > x then T.group(rx - px(58), y, h, {{id = "fit", pic = "fx_fit", w = px(29), on = fit and not tall and cur and C.sq_blue, off = not cur, tip = "Show the whole region", fn = function() fit, tall, D.scrolled = true, nil, nil; U.dirty = true end}, {id = "catch", pic = "fx_catch", w = px(29), on = see.catch and C.sq_blue, tip = "Catch playhead: the view follows it", fn = function() T.switch("catch") end}}) end
end
-- a line with a slider: get() the value, put(v) while it is dragged, normal: what an Alt-click brings
local function value(id, label, tip, x, y, w, h, low, high, normal, get, name, wide, fn, show, dim)
  local o = not (cur and cur.ready) or wide and waiting() or dim == "off"; local lw, vw = px(74), px(46); local sx, sw = x + lw + px(5), w - lw - vw - px(10); local v = get(); U.text(label, x, y, lw, h, 11, C.sq_text, nil, (dim or o) and .6 or 1)
  local a = o and {} or U.hit("s_" .. id, sx - px(6), y, sw + px(12), h, tip); local function put(n) if work or begin(name, wide) then preview(function(s, notes) fn(s, notes, n) end) return true end end
  if a.press and M.alt then flush(); if put(normal) then commit() end M.held = nil elseif a.press then local at = sx + (v - low) * sw / (high - low); flush(); S = {kind = "slider", id = id, at = abs(M.x - at) <= px(6) and at or M.x, x = M.x} end
  if a.held and S and S.id == id then S.at = S.at + (M.x - S.x) * (M.shift and .1 or 1); S.x = M.x; local n = max(low, min(high, round(low + (S.at - sx) * (high - low) / sw))); if n ~= round(v) then put(n) end end
  v = get(); T.slider(sx, y, sw, h, (v - low) / (high - low), dim or o); local vx = x + w - vw; if U.typing("t_" .. id, vx + px(4), y, vw - px(6), h, 11, C.sq_text, "r") then return end
  local b = o and {} or U.hit("t_" .. id, vx, y, vw, h, "Double-click to type"); U.text(show(v), vx, y, vw - px(2), h, 11, b.over and WHITE or C.sq_text, "r", (dim or o) and .6 or 1)
  if b.double then U.type("t_" .. id, ("%.4g"):format(v), function(t) local n = tonumber((t:gsub("[^%d,.-]", ""):gsub(",", "."))); if n and cur then n = max(low, min(high, n)); flush(); if put(n) then commit() end end end) end
end
local function pct(v) return round(v) .. " %" end
function D.picture(x, y, w, h)                 -- how the notes lie around their pitch: faint as sung, strong as they are now. Left is flat, right is sharp
  U.box(x, y, w, h, px(5), C.fx_pic); if not cur.ready then U.text("Listening … " .. percent .. " %", x, y, w, h, 11, C.sq_dim, "c") return end
  local set, foot, head = cur.doc.set, px(15), px(17); local n, ox = w - px(16), x + px(8); local mid, base, room = n / 2, y + h - foot, h - foot - head - px(3)
  local function hill(now) local o, high, g = {}, 0, n / 100 * 4; for i = 0, n do o[i] = 0 end
    for _, q in ipairs(cur.notes) do local c = E.beside(set, q, now) * 100; local at = mid + max(-50, min(50, c)) * (mid - 2) / 50; local d = min(1, q.b - q.a) + .05; for i = max(0, floor(at - 3 * g)), min(n, ceil(at + 3 * g)) do o[i] = o[i] + d * math.exp(-(i - at) ^ 2 / (2 * g * g)) end end
    for i = 0, n do high = max(high, o[i]) end return o, high end
  local was, a = hill(false); local now, b = hill(true); local high = max(a, b, 1e-9); local moved = set.on and E.off(set, cur.notes, true) ~= E.off(set, cur.notes)
  local function t(v) return room * (v / high) ^ .6 end
  if moved then for i = 0, n do local v = t(was[i]); U.rect(ox + i, base - v, 1, v, WHITE, .10); U.rect(ox + i, base - v, 1, 1, WHITE, .3) end end
  for i = 0, n do local v = t(now[i]); if v > .3 then local c = abs(i - mid) / (mid - 2) * 50; U.rect(ox + i, base - v, 1, v, c <= 10 and T.calm or c < 28 and mix(T.calm, C.fx_off, (c - 10) / 18) or mix(C.fx_off, C.fx_bad, min(1, (c - 28) / 20)), .82) end end
  U.rect(ox, base, n, 1, C.fx_pic_line); U.rect(ox + floor(mid), y + head, 1, h - foot - head, WHITE, .5); U.text("50 cents flat", ox, base + 1, n // 2, foot, 10, C.sq_dim); U.text("50 cents sharp", ox + n // 2, base + 1, n - n // 2, foot, 10, C.sq_dim, "r")
  local u, v = round(E.off(set, cur.notes)), round(E.off(set, cur.notes, true)); U.text(moved and u .. " → " .. v .. " cents off on average" or u .. " cents off on average", x, y + px(2), w, px(15), 11, C.sq_text, "c"); U.hit("picture", x, y, w, h, #cur.notes .. " notes. Faint: as sung, strong: now")
end
function D.hint(x, y, w, h)
  if not cur.ready then return end local s, k = cur.doc.set, cur.key
  if k and k.sure > .5 and s.scale == "chromatic" then T.group(x, y, h, {{id = "hint", text = "Sounds like " .. E.NAMES[k.root] .. " " .. k.scale .. ": use it", w = w, fn = A.fit_key, tip = "Click, and notes are only moved to those of this scale" .. (A.tuning(cur) ~= 0 and ". It also allows for " .. abs(A.tuning(cur)) .. " cents " .. (cur.tune > 0 and "sharp" or "flat") or ""), off = waiting()}})
  elseif A.tuning(cur) ~= 0 and s.tune == 0 then T.group(x, y, h, {{id = "hint", text = "All " .. abs(A.tuning(cur)) .. " cents " .. (cur.tune > 0 and "sharp" or "flat") .. ": allow for it", w = w, fn = A.fit_tune, tip = "Click, and each note goes to the one that was meant, not to the one that happens to be nearest", off = waiting()}}) end
end
function D.side()
  local x, y, w = px(12), px(36), G.cw - px(24); U.rect(0, y, G.cw, U.h - y, C.sq_side); U.rect(G.cw - 1, y, 1, U.h - y, C.sq_side_edge); if not cur then return end y = y + px(8)
  U.box(x, y + px(2), px(4), px(16), px(2), cur.ink); local short = #all > 1 and U.w / U.k < 940; local tw = w - px(11) - (short and px(51) + U.width(#all .. " of " .. #all, 11) or 0); U.text(cur.name, x + px(11), y, tw, px(20), 12, C.sq_text); if short then D.which(x + px(11) + tw, y, px(20)) end y = y + px(25)
  local h, s = G.row, cur.doc.set; local lw = px(74); local fx, fw = x + lw + px(3), w - lw - px(3); local fh = min(h - px(3), px(20)); local fy = (h - fh) // 2
  U.text("Scale", x, y, lw, h, 11, C.sq_text); T.pop("scale", fx, y + fy, fw, fh, scale_name(s), scale_menu, "The notes that are allowed", not cur.ready or waiting(), C.sq_side_box); y = y + h
  value("correct", "Correct", "How far all notes go to their pitch. Notes you moved by hand stay. Alt-click: 0 %", x, y, w, h, 0, 100, 0, function() return s.correct end, "Correct pitch", true, function(q, _, v) q.correct = v; if v > 0 and q == cur.doc.set then cur.amount = v end end, pct); s = cur.doc.set; y = y + h
  value("steady", "Steady", "Takes out how all notes wander and waver. A regular vibrato stays. The more, the more robotic. Alt-click: 0 %", x, y, w, h, 0, 100, 0, function() return cur.doc.set.steady end, "Steady pitch", true, function(q, _, v) q.steady = v; if q == cur.doc.set then cur.calm = v end end, pct); y = y + h
  -- the selected notes
  local l = chosen(); local n = l[1] and cur.notes[l[1]]; local off = not n and "off" or nil; U.rect(x, y + px(3), w, 1, C.sq_side_edge); y = y + px(6)
  local g = n and (s.on and E.goal(s, n) or n.p); U.text(#l == 0 and "No note selected" or #l == 1 and "Note" or #l .. " notes", x, y, w // 2, h, 11, C.sq_text, nil, n and 1 or .6); if #l == 1 then U.text(E.name(g, true), x + w // 2, y, w - w // 2 - px(2), h, 11, C.sq_text, "r") end y = y + h
  local function each(k, v) return function(_, notes, z) for i in pairs(work.pick) do E.change(notes[i], k, v(z)) end end end
  local function of(k, d, m) return function() local q = cur.notes and cur.notes[chosen()[1] or 0]; return ((q and q[k]) or d) * m end end
  value("vib", "Vibrato", "More or less of the vibrato. Alt-click: as sung", x, y, w, h, 0, 200, 100, of("vib", 1, 100), "Vibrato", false, each("vib", function(z) return z / 100 end), pct, off); y = y + h
  value("calm", "Steady", "How much these notes are calmed. Alt-click: as all others", x, y, w, h, 0, 100, -1, function() local q = cur.notes and cur.notes[chosen()[1] or 0]; return q and E.steady(cur.doc.set, q) or cur.doc.set.steady end, "Steady notes", false, function(_, notes, v) for i in pairs(work.pick) do if v < 0 then notes[i].steady = nil else E.change(notes[i], "steady", v) end end end, pct, off); y = y + h
  value("gain", "Loudness", "Alt-click: as sung", x, y, w, h, -24, 12, 0, of("gain", 0, 1), "Loudness", false, each("gain", function(z) return z end), function(v) return ("%.3g dB"):format(v) end, off); y = y + h
  if R.FORMANTS then value("form", "Formants", "A bigger or a smaller voice, on the same note. Alt-click: as sung", x, y, w, h, -12, 12, 0, of("form", 0, 1), "Formants", false, each("form", function(z) return z end), function(v) return ("%.3g st"):format(v) end, off); y = y + h end
  y = y + px(6); local room = U.h - y - px(9); local pic = G.pic and min(px(150), G.hint and room - px(24) or room) or 0; if G.pic then D.picture(x, y, w, pic) end if G.hint then D.hint(x, y + pic + (G.pic and px(4) or 0), w, px(20)) end
end
local function banner()
  if not cur then return end local no = R.blocked(cur.doc); if no then return no end
  if cur.doc.changed and cur.ready and not work then return "This region was changed after Flex Pitch. You see the notes, but may hear them beside their place.", "Update", function() if begin("Update Flex Pitch") then work.changed, work.wide, work.again = true, true, true; commit() end end end
end
local function layout()
  local W = U.w / U.k; G.note, G.answer, G.fn = banner(); G.cw = cur and see.side and W >= 520 and px(W >= 760 and 250 or 220) or 0
  local rows, n = U.h - px(36 + 8 + 25 + 12), R.FORMANTS and 8 or 7; G.row = max(px(19), min(px(24), (rows - px(90)) // n)); local left = rows - n * G.row - px(6); G.pic = left >= px(62); G.hint = left >= px(86) or not G.pic and left >= px(22)
  G.kw = cur and px(34) or 0; G.x, G.w = G.cw + G.kw, U.w - G.cw - G.kw; G.y = px(36) + (G.note and px(26) or 0); G.h = max(px(40), U.h - G.y); G.ruler, G.fh = px(22), see.numbers and px(17) or 0; G.lanes = G.ruler; G.foot = G.h - G.fh; G.lh = max(1, G.foot - G.lanes)
end

-- the playhead lies over everything: drawn straight on the window
local function playhead() if not cur or not G.y or U.covered then return end local x = X(here()); if x < 0 or x >= G.w then return end return round(x) end
function D.head(x)
  if not x then return end local bottom = min(G.y + G.h, G.bottom or U.h); local X0, t = G.x + x, max(1, px(1)); gfx.dest = -1; local function bar(a, b) if b > a then U.rect(X0, a, t, b - a, WHITE, .9) end end
  local c = D.card_at; if c and X0 + t > c[1] and X0 < c[1] + c[3] then bar(G.y + G.ruler - px(6), c[2]); bar(c[2] + c[4], bottom) else bar(G.y + G.ruler - px(6), bottom) end
  local n = px(5); for i = 0, n - 1 do U.rect(X0 - n + i + 1, G.y + G.ruler - px(6) - n + i, max(t, 2 * (n - i) - 2 + t), 1, WHITE, .95) end
end
local function over() D.at = playhead(); if not U.pop then D.head(D.at) end end
local function follow()
  if U.dirty or not G.y or U.pop or U.w ~= gfx.w or U.h ~= gfx.h then return end local x = playhead(); if x == D.at then return end gfx.dest = -1; gfx.a, gfx.mode = 1, 0; gfx.clear = -1
  if D.at then local n = px(6); local a, b = max(0, G.x + D.at - n), min(U.w, G.x + D.at + n + px(1)); gfx.blit(PAGE, 1, 0, a, G.y, b - a, U.h - G.y, a, G.y, b - a, U.h - G.y) end D.at = x; D.head(x)
end

-- what the panel calls ----------------------------------------------------------------------------------------------------------------------------------
function V.draw()
  G.bottom = U.note_hit(U.h); layout(); D.main(); if G.cw > 0 then D.side() end D.bar()
  if work and not work.nudge and (M.released or not M.held and not M.down) then T.home(function() commit() end); work = nil end
  if M.released or not M.down then S = nil end U.keep = cur and (U.keep or M.pressed or M.right) or nil; U.note_draw(); U.over = over
end
function V.key(c)
  local K = U.KEY; local cap = floor(gfx.mouse_cap); local ctrl, shift, alt = cap & 36 ~= 0, cap & 8 ~= 0, cap & 16 ~= 0
  if c == K.escape then if work or S then cancel() return true end if next(sel) then sel = {}; U.dirty = true return true end return false end
  if work and not work.nudge then return true end if (c == 113 or c == 81) and cap & 52 == 0 and cur then fresh(); A.correct() return true end
  if not cur or not cur.ready then return false end
  if (c == K.up or c == K.down) and not ctrl and #chosen() > 0 then local by = c == K.up and 1 or -1; if shift and not alt then by = by * 10 end A.nudge(by, alt or shift) return true end
  if (c == K.left or c == K.right) and not ctrl and not alt and not shift then flush(); A.step(c == K.left and -1 or 1) return true end
  flush(); if c == K.delete or c == 8 then A.reset() return true end if c == 1 and cap & 32 == 0 then A.select_all() return true end return false
end
function V.signature()
  if (work or S or U.edit) and cur and R.there(cur.doc) then return seen or "" end if work or S then work, S, M.held = nil, nil, nil end
  local s = R.sign(here()); if s ~= seen then seen = s; gather() end return s .. serial
end
function V.step()
  listen(T.share()); if soon and not waiting() then local q = soon; soon = nil; q.fn() end if work and work.nudge and r.time_precise() - work.at > .6 then commit() end
  if r.GetExtState("ReaPertinoLive", "FlexPower") ~= "" then r.DeleteExtState("ReaPertinoLive", "FlexPower", false); A.power() end
  if not cur or U.covered then return end
  local d = cur.doc; if see.catch and playing() and not fit and not S and not work and G.w then local p = r.GetPlayPosition2(); local w = G.w / pps; if p >= d.pos and p < d.pos + d.len and (p < v0 or p > v0 + w * .97) then v0 = p - w * .04; U.dirty = true end end
  local on; if playing() and cur.ready then local p = r.GetPlayPosition2(); if p >= d.pos and p < d.pos + d.len then local s = d.fold(d.place(p)); local i = E.at(cur.notes, s); on = i and E.named(d.set, cur.notes[i]) end end
  if on ~= D.sounding then D.sounding = on; U.dirty = true end follow()
end
function V.leave(drop)                         -- drop: these regions are gone, there is nothing to finish
  if U.edit then if drop then U.finish(false) else T.home(function() U.finish(true) end) end end if soon then say("Not done: " .. soon.name .. ". You went on while Flex was listening.", true, 10) end
  if work then if not drop and (work.nudge or work.changed) then T.home(commit) end work = nil end S, M.held, soon = nil, nil, nil; jobs = {}; all, cur, picked, seen, sel, shown = {}, nil, "", "", {}, 1; D.painted, D.hands = nil, nil
end
function V.view(a, b, c) if a then v0, pps, fit = a, b, c end return v0, pps, fit end
return V
end
