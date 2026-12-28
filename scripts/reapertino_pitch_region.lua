-- Flex Pitch: reads a region and writes one. Which notes it has and where they go says reapertino_pitch_engine.lua, how it sounds effects/reapertino_voice.jsfx.
--
-- The region gets one effect, "ReaPertino Voice", as the first of its take, and envelopes for its controls: how far each moment is shifted, which pitch was sung there, formants
-- and loudness. Where nothing is changed the effect gives the sound back as it is. The envelopes run in the time of the region, not in that of the file: with stretch
-- markers of Flex Time they are written anew (R.follow), from what the take remembers: P_EXT:reapertino_pitch = the text of the engine and how the region was tuned.
local r = reaper
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local huge = math.huge
return function(E, F)                          -- the engine of the pitch, the one of the timing: for the markers
local R = {FORMANTS = true}
local KEY, VOICE, IDENT = "P_EXT:reapertino_pitch", "JS:ReaPertino/reapertino_voice.jsfx", "reapertino_voice"
-- the controls of the effect in their order: name, value at rest, how far a line may be beside the curve, steps of the values (short numbers make a small project).
-- The pitch sung only tells the effect where to look for the next period, it finds that itself: a seventh of a semitone beside it changes nothing
local LANES = {{"shift", 0, .012, 1000}, {"pitch", 0, .15, 100}, {"form", 0, .02, 1000}, {"gain", 0, .05, 100}, {"back", 0, 0, 1000}}
local SAME, ROOM = 1e-6, 2                     -- ROOM: seconds beside the region that are written too, for pulling its edges
local function item(it, k) return r.GetMediaItemInfo_Value(it, k) end
local function take(tk, k) return r.GetMediaItemTakeInfo_Value(tk, k) end
local function on(id) return r.GetToggleCommandState(id) == 1 end
local function alive(p, kind) return p and r.ValidatePtr2(0, p, kind) end
function R.guid(it) return select(2, r.GetSetMediaItemInfo_String(it, "GUID", "", false)) end
function R.key() local _, s = r.GetProjExtState(0, "ReaPertino", "key"); local k = tonumber(s); if not k then return nil end k = floor(k) return k % 12, k >= 12 and "minor" or "major" end

-- which regions -----------------------------------------------------------------------------------------------------------
local function lead_track() local t = r.GetLastTouchedTrack(); if not (alive(t, "MediaTrack*") and r.IsTrackSelected(t)) then t = r.GetSelectedTrack2(0, 0, false) end return t end
function R.pick(p)                             -- the selected audio regions, or the one under the playhead on the selected track. Nothing: a sentence
  local l, midi = {}, false
  for i = 0, r.CountSelectedMediaItems(0) - 1 do local it = r.GetSelectedMediaItem(0, i); local tk = r.GetActiveTake(it); if tk and not r.TakeIsMIDI(tk) and r.GetMediaItemTake_Source(tk) then l[#l + 1] = it elseif tk then midi = true end end
  if #l == 0 and midi then return l, "This is a MIDI region. Flex Pitch works with audio regions." end
  if #l == 0 and r.CountSelectedMediaItems(0) == 0 then local t = lead_track()
    if t then local fixed = r.GetMediaTrackInfo_Value(t, "I_FREEMODE") == 2
      for i = 0, r.CountTrackMediaItems(t) - 1 do local it = r.GetTrackMediaItem(t, i); local a, tk = item(it, "D_POSITION"), r.GetActiveTake(it)
        if a > p + 1e-7 then break end if a + item(it, "D_LENGTH") > p + 1e-7 and tk and not r.TakeIsMIDI(tk) and not (fixed and item(it, "C_LANEPLAYS") == 0) then l[1] = it end end end end
  if #l == 0 then return l, "Select a recording of one voice or one instrument to see its notes." end return l
end
local function find(tk) for i = 0, r.TakeFX_GetCount(tk) - 1 do local ok, s = r.TakeFX_GetNamedConfigParm(tk, i, "fx_ident"); if ok and s:find(IDENT, 1, true) then return i end end end
-- an effect that was loaded before an update has no "way back" yet, there REAPER's own bypass stands at that place
local function has(tk, fx, k) return k < 5 or (select(2, r.TakeFX_GetParamName(tk, fx, k - 1)) or ""):find("^Way back") ~= nil end
local function lane(tk, fx, k, make) return has(tk, fx, k) and r.TakeFX_GetEnvelope(tk, fx, k - 1, make or false) or nil end
function R.who(d)                              -- which sound this is. The address alone does not tell: REAPER gives that of a deleted region to the next one
  local s = d.src; while s do local up = r.GetMediaSourceParent(s); if not up then break end s = up end
  return table.concat({tostring(d.tk), tostring(d.src), select(2, r.GetSetMediaItemTakeInfo_String(d.tk, "GUID", "", false)), s and r.GetMediaSourceFileName(s, "") or "", d.size}, " ")
end
-- Which part of the file it plays, and in which direction: {length of the file, where the part begins, how long it is, backwards}. Notes are remembered in seconds of that part
local function part(src)
  local ok, from, len, back = r.PCM_Source_GetSectionInfo(src); local s = src; while true do local up = r.GetMediaSourceParent(s); if not up then break end s = up end
  local size, whole = r.GetMediaSourceLength(s) or 0, r.GetMediaSourceLength(src) or 0; if not ok then return {size, 0, whole, false} end return {size, from, len > 0 and len or whole, back or false}
end
local function part_text(q) return ("%.6f:%.6f:%.6f:%d"):format(q[1], q[2], q[3], q[4] and 1 or 0) end
-- the notes of another part of the same file, put where they are in this one. nil: another file. A longer one of the same recording cannot be told from a stranger
local function carry(notes, was, now)
  if abs(was[1] - now[1]) > .02 then return nil end if part_text(was) == part_text(now) then return notes end
  local function at(s) s = was[4] and was[2] + was[3] - s or was[2] + s; return now[4] and now[2] + now[3] - s or s - now[2] end
  for _, n in ipairs(notes) do n.a, n.b = at(n.a), at(n.b); if n.a > n.b then n.a, n.b, n.t0, n.t1 = n.b, n.a, n.t1, n.t0 end end table.sort(notes, function(x, y) return x.a < y.a end) return notes
end
local function look(it, deep)                  -- a text with all of a region that matters here
  local tk = r.GetActiveTake(it); if not tk or r.TakeIsMIDI(tk) then return "-" end local h = 0
  if deep then local src = r.GetMediaItemTake_Source(tk); if src then for c in (tostring(src) .. part_text(part(src)) .. r.GetMediaSourceFileName(src, "")):gmatch(".") do h = (h * 31 + c:byte()) % 1e9 end end
    for i = 0, r.GetTakeNumStretchMarkers(tk) - 1 do local _, p, x = r.GetTakeStretchMarker(tk, i); h = (h * 31 + p * 7 + x * 13 + r.GetTakeStretchMarkerSlope(tk, i)) % 1e9 end
    local fx = find(tk); if fx then local e = lane(tk, fx, 1); local n = e and r.CountEnvelopePoints(e) or -1; h = (h * 31 + n) % 1e9; for i = 0, n - 1, max(1, n // 200) do local _, t, v = r.GetEnvelopePoint(e, i); h = (h * 31 + t * 7 + v * 13) % 1e9 end end end
  return ("%s %s %.9g %.9g %.9g %.9g %.9g %g %g %g %g %d %d %.6f %s"):format(tostring(it), tostring(tk), item(it, "D_POSITION"), item(it, "D_LENGTH"), take(tk, "D_PLAYRATE"), take(tk, "D_STARTOFFS"), take(tk, "D_PITCH"), take(tk, "B_PPITCH"), item(it, "C_LOCK"),
    item(it, "B_LOOPSRC"), r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(it), "I_FREEZECOUNT"), r.GetDisplayedMediaItemColor2(it, tk), r.TakeFX_GetCount(tk), h, deep and select(2, r.GetSetMediaItemTakeInfo_String(tk, KEY, "", false)) .. r.GetTakeName(tk) or "")
end
local deep, deep_for, deep_time = "", nil, 0
function R.sign(p)
  local l = R.pick(p); local o = {tostring(r.EnumProjects(-1, ""))}; for _, id in ipairs {1135, 40576} do o[#o + 1] = r.GetToggleCommandState(id) end for i, it in ipairs(l) do if i <= 50 then o[#o + 1] = look(it) else o[#o + 1] = tostring(it) end end
  local s = table.concat(o, "\n"); local count, time = r.GetProjectStateChangeCount(0), r.time_precise()
  if deep_for ~= s .. count or time > deep_time + .7 then deep_for, deep_time = s .. count, time; local q = {R.key() or "-", select(2, R.key()) or ""}; for i, it in ipairs(l) do if i <= 50 then q[#q + 1] = look(it, true) end end deep = table.concat(q, "\n") end
  return s .. "\n" .. deep
end
function R.there(d) return d and alive(d.it, "MediaItem*") and alive(d.tk, "MediaItem_Take*") and r.GetActiveTake(d.it) == d.tk or false end

-- reading ----------------------------------------------------------------------------------------------------------------------
-- Seconds of the file and the time of the project. In a loop the file goes on behind its end: the second round begins at its length
local function maps(d)
  d.now, d.bad = F.markers(d.tk, d.len * d.rate)
  function d.place(t) return F.source_at(d.now, d.start, (t - d.pos) * d.rate) end
  function d.time(s) return d.pos + F.place_of(d.now, d.start, s) / d.rate end
  d.from, d.to = d.place(d.pos), d.place(d.pos + d.len); if d.to < d.from then d.from, d.to = d.to, d.from end
  d.rounds = {0}; if d.loop then d.rounds = {}; for k = floor(d.from / d.size), floor((d.to - 1e-9) / d.size) do d.rounds[#d.rounds + 1] = k * d.size end end
  function d.fold(s) return d.loop and s % d.size or s end
end
function R.read(it)
  if not alive(it, "MediaItem*") then return nil, "The region is not there any more." end
  local tk = r.GetActiveTake(it); if not tk or r.TakeIsMIDI(tk) then return nil, "Flex Pitch works with audio regions." end
  local src = r.GetMediaItemTake_Source(tk); local size, quarters = 0, false; if src then size, quarters = r.GetMediaSourceLength(src) end
  if quarters or not size or size <= 0 or r.GetMediaSourceNumChannels(src) < 1 then return nil, "The audio file of this region cannot be read." end
  local d = {it = it, tk = tk, src = src, size = size, pos = item(it, "D_POSITION"), len = item(it, "D_LENGTH"), rate = take(tk, "D_PLAYRATE"), start = take(tk, "D_STARTOFFS")}
  if d.len <= .02 then return nil, "This region is too short." end
  maps(d); d.loop = item(it, "B_LOOPSRC") == 1 and (d.from < -.001 or d.to > size + .001); maps(d)
  if d.bad then return nil, "The stretch markers of this region play it backwards. Flex Pitch cannot work with it." end
  -- the region is transposed: its notes are shown as they are heard
  d.tune = take(tk, "D_PITCH") + (take(tk, "B_PPITCH") == 0 and 12 * math.log(d.rate, 2) or 0)
  local _, s = r.GetSetMediaItemTakeInfo_String(tk, KEY, "", false); d.text = s ~= "" and s or nil
  local tune, text = s:match("^tune=([^|]*)|(.*)$"); local was, rest = (text or ""):match("^part=([^|]*)|(.*)$"); if was then text = rest end d.part = part(src); local q, newer = E.parse(text or ""); if newer then return nil, "Flex Pitch was used here with a newer version of ReaPertino." end
  d.set = q and q.set or E.defaults(); d.notes = q and q.notes
  if d.notes and was then local a, b, c, back = was:match("^([^:]+):([^:]+):([^:]+):(%d)$"); a, b, c = tonumber(a), tonumber(b), tonumber(c); if a and b and c then d.notes = carry(d.notes, {a, b, c, back == "1"}, d.part); d.strange = not d.notes end end
  local by = d.tune - (tonumber(tune) or d.tune); if d.notes and abs(by) > 1e-6 then for _, n in ipairs(d.notes) do n.p = n.p + by; n.to = n.to and n.to + by end
    -- what was meant is transposed as well: the singer is flat by another amount now, and the scale moves by whole semitones. So it goes on sounding as it does
    local shift = by; if d.set.tune ~= 0 then local t = d.set.tune + by * 100; t = t - 100 * floor(t / 100 + .5); if abs(t) < .01 then t = 0 end shift = by - (t - d.set.tune) / 100; d.set.tune = t end
    d.set.root = (d.set.root + floor(shift + .5)) % 12 end
  return d
end
function R.name(d) local n = r.GetTakeName(d.tk); if n == "" then n = select(2, r.GetTrackName(r.GetMediaItemTrack(d.it))) end return (n:gsub("%.%w%w%w%w?$", "")) end
function R.colour(d) local c = {r.ColorFromNative(r.GetDisplayedMediaItemColor2(d.it, d.tk) & 0xFFFFFF)}; if c[1] + c[2] + c[3] == 0 then c = {150, 150, 150} end return c end
function R.track(d, track)                     -- the curve of the ear as this region is heard
  if abs(d.tune) < 1e-6 then return track end local p = {}; for i = 1, track.n do p[i] = track.p[i] and track.p[i] + d.tune end return {t0 = track.t0, dt = track.dt, n = track.n, p = p, c = track.c, e = track.e}
end
function R.blocked(d)
  if not R.there(d) then return "The region is not there any more." end
  if on(1135) and on(40576) then return "Regions are locked in REAPER's lock settings." end
  if r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(d.it), "I_FREEZECOUNT") > 0 then return "This track is frozen. Unfreeze it first." end
  if floor(item(d.it, "C_LOCK")) & 1 == 1 then return "This region is locked. Unlock it first." end
  if abs(item(d.it, "D_POSITION") - d.pos) > SAME or abs(item(d.it, "D_LENGTH") - d.len) > SAME or abs(take(d.tk, "D_PLAYRATE") - d.rate) > 1e-9 or abs(take(d.tk, "D_STARTOFFS") - d.start) > SAME then return "The region has changed meanwhile. Try again." end
end

-- writing ----------------------------------------------------------------------------------------------------------------------
-- The points of one lane, in the time of the envelope: seconds of the region times its speed. At rest between two notes it takes two points, not a slope
local function points(d, curve, track, k)
  local name, rest, tol, fine = LANES[k][1], LANES[k][2], LANES[k][3], LANES[k][4]; local v, first, final = {}, nil, nil
  if k > 2 then local any = false; for _, n in ipairs(d.notes) do any = any or n[name] end if not any then return {} end end
  for i = 1, track.n do local x = rest; local c = curve.owner[i]          -- a glide reaches into the next note, also into one that stays as it was
    if c and (curve.busy[c] or (curve.shift[i] or 0) ~= 0) then if name == "pitch" then x = track.p[i] or 0 else x = curve[name][i] or rest end end
    v[i] = x; if x ~= rest then first = first or i; final = i end end
  if not first then return {} end first, final = max(1, first - 1), min(track.n, final + 1); if name == "pitch" then for i = first + 1, final do if v[i] == 0 and v[i - 1] ~= 0 then v[i] = 0 end end end
  local o, a, b = {}, d.from - ROOM, d.to + ROOM
  local function add(s, x) local p = F.place_of(d.now, d.start, s); local l = o[#o]; if not l or p > l[1] + 1e-7 then o[#o + 1] = {p, floor(x * fine + .5) / fine} end end
  local l = E.points(v, first, final, tol); for _, shift in ipairs(d.rounds) do local s0, v0; for _, q in ipairs(l) do
    local s = track.t0 + (q[1] - 1) * track.dt + shift
    -- a long note may begin and end far beside the region: where the line crosses the limit it gets a point
    if s0 and s0 < a and s > a then add(a, v0 + (q[2] - v0) * (a - s0) / (s - s0)) end if s0 and s0 < b and s > b then add(b, v0 + (q[2] - v0) * (b - s0) / (s - s0)) end
    if s >= a and s <= b then add(s, q[2]) end s0, v0 = s, q[2] end end
  return o
end
-- The lane "way back": straight lines to 0, 1 where the glide begins. So the effect knows from value and slope how much time is left, at any speed of the region
local function way_back(d, curve)
  local o = {}; for _, shift in ipairs(d.rounds) do for _, q in ipairs(curve.back) do
    local function at(i) return F.place_of(d.now, d.start, curve.t0 + (i - 1) * curve.dt + shift) end
    local p, a, b = at(q[1] - 1), at(q[1]), at(q[3]); local s = curve.t0 + (q[1] - 1) * curve.dt + shift; if s > d.from - ROOM and s < d.to + ROOM and a > p + 1e-7 and b > a + 1e-7 and p > (o[#o] and o[#o][1] or -huge) - 1e-7 then
      if not o[#o] or p > o[#o][1] + 1e-7 then o[#o + 1] = {p, 0} end o[#o + 1] = {a, floor((q[3] - q[1]) / (q[3] - q[2]) * 1000 + .5) / 1000}; o[#o + 1] = {b, 0} end end end
  return o
end
local function busy(set, notes)                -- the notes with something to do
  local o = {}; if set.on then for i, n in ipairs(notes) do o[i] = E.touched(n) or set.steady > 0 or abs(E.goal(set, n) - n.p) > 1e-6 end end return o
end
local function put(e, list, rest)
  r.DeleteEnvelopePointRange(e, -1e9, 1e9); local n = r.CountEnvelopePoints(e)          -- one point always stays
  if #list == 0 then list = {{0, rest}} end
  if n > 0 then r.SetEnvelopePoint(e, 0, list[1][1], list[1][2], 0, 0, false, true) else r.InsertEnvelopePoint(e, list[1][1], list[1][2], 0, 0, false, true) end
  for i = 2, #list do r.InsertEnvelopePoint(e, list[i][1], list[i][2], 0, 0, false, true) end r.Envelope_SortPoints(e)
end
local function hide(e) r.GetSetEnvelopeInfo_String(e, "VISIBLE", "0", true) end
local function take_out(d) local fx = find(d.tk); if fx then r.TakeFX_Delete(d.tk, fx) return true end return false end
local function sound(d, curve, track)          -- the effect and its envelopes. true, or false and why not
  local any = false; for _, b in pairs(curve.busy) do any = any or b end local fx = find(d.tk)
  if not any then if fx then r.TakeFX_Delete(d.tk, fx) end return true end
  if not fx then fx = r.TakeFX_AddByName(d.tk, VOICE, -1000); if fx < 0 then return false, "The effect ReaPertino Voice is missing. Install ReaPertino again." end r.TakeFX_SetOpen(d.tk, fx, false) end
  for k, q in ipairs(LANES) do local l = k == 5 and way_back(d, curve) or k < 5 and points(d, curve, track, k); local e = lane(d.tk, fx, k, #l > 0)
    if e then put(e, l, q[2]); hide(e) end if #l == 0 and has(d.tk, fx, k) then r.TakeFX_SetParam(d.tk, fx, k - 1, q[2]) end end
  return true
end
function R.write(d, curve, track)              -- the caller makes the undo step: U.change(name, function() return (R.write(...)) end, 4)
  local why = R.blocked(d); if why then return false, why end
  curve.busy = busy(d.set, d.notes); local ok, no = sound(d, curve, track); if not ok then return false, no end
  d.text = ("tune=%.6f|part=%s|"):format(d.tune, part_text(d.part)) .. E.text(d.set, d.notes); r.GetSetMediaItemTakeInfo_String(d.tk, KEY, d.text, true); d.changed, d.strange = false, nil
  r.MarkTrackItemsDirty(r.GetMediaItemTrack(d.it), d.it); r.UpdateItemInProject(d.it) return true
end
-- Does the region sound like this? Asked in the middle of each note, not in the glides: a later version may draw those a little better, that is no change by somebody else
function R.same(d, curve, track)
  if d.strange then return false end          -- another file
  local todo = busy(d.set, d.notes); local any = false; for _, b in pairs(todo) do any = any or b end local fx = find(d.tk); if not fx or not any then return not fx == not any end
  if not r.TakeFX_GetEnabled(d.tk, fx) then return true end          -- switched off by somebody: not ours to say
  local size = d.len * d.rate; track = track or d.track; local function frame(s) return curve.t0 + floor((s - curve.t0) / curve.dt + .5) * curve.dt end          -- asked beside a frame, a hole in the voice next to it counts as well
  for k = 1, 4 do local e = lane(d.tk, fx, k); local v = k == 2 and track.p or curve[LANES[k][1]]          -- 2: the region was transposed
    for _, o in ipairs(d.rounds) do for i, n in ipairs(d.notes) do local s = frame((n.a + n.b) / 2); local p = F.place_of(d.now, d.start, s + o)
      if p < 0 or p > size then local a, b = max(0, F.place_of(d.now, d.start, n.a + o)), min(size, F.place_of(d.now, d.start, n.b + o)); if b - a > .2 then s = frame(F.source_at(d.now, d.start, (a + b) / 2) - o); p = F.place_of(d.now, d.start, s + o) end end          -- only a piece of it is seen
      if p >= 0 and p <= size then local at = v[floor((s - curve.t0) / curve.dt + .5) + 1]; local want = todo[i] and at or LANES[k][2]; local is = LANES[k][2]; if e then _, is = r.Envelope_Evaluate(e, p, 0, 0) end
        if not (k == 2 and todo[i] and not at) and abs(is - want) > (k == 1 and .06 or k == 2 and .5 or .2) then return false end end end end end
  return true
end
function R.clear(d)                            -- as it was before Flex Pitch
  local why = R.blocked(d); if why then return false, why end local had = take_out(d); if not d.text and not had then return false end
  r.GetSetMediaItemTakeInfo_String(d.tk, KEY, "", true); d.text, d.notes, d.set, d.changed = nil, nil, E.defaults(), false; r.MarkTrackItemsDirty(r.GetMediaItemTrack(d.it), d.it); r.UpdateItemInProject(d.it) return true
end
-- Flex Time has moved something: the envelopes go along. old: d.now, d.start and d.rate of before, by the region: R.before(items) gives them. Within the same undo step
function R.before(items) local o = {}; for _, it in ipairs(items) do local tk = alive(it, "MediaItem*") and r.GetActiveTake(it); if tk and find(tk) then local d = R.read(it); o[it] = d end end return o end
function R.follow(before)
  for it, old in pairs(before) do local d = R.read(it); local fx = d and d.tk == old.tk and find(d.tk)
    if fx then for k, q in ipairs(LANES) do local e = lane(d.tk, fx, k); if e then local l = {}
      for i = 0, r.CountEnvelopePoints(e) - 1 do local _, t, v = r.GetEnvelopePoint(e, i); l[#l + 1] = {F.place_of(d.now, d.start, F.source_at(old.now, old.start, t)), v} end
      table.sort(l, function(a, b) return a[1] < b[1] end); put(e, l, q[2]) end end r.UpdateItemInProject(it) end end
end

function R.midi(d, notes, track)               -- a new track below with these notes, as they are heard now
  local t = r.GetMediaItemTrack(d.it); local at = floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")); r.InsertTrackAtIndex(at, true); local new = r.GetTrack(0, at)
  r.GetSetMediaTrackInfo_String(new, "P_NAME", R.name(d) .. " Notes", true); local it = r.CreateNewMIDIItemInProj(new, d.pos, d.pos + d.len, false); if not it then return false, "The MIDI region could not be made." end local tk = r.GetActiveTake(it)
  local top = -90; for i = 1, track.n do top = max(top, track.e[i] or -90) end
  for _, o in ipairs(d.rounds) do for _, n in ipairs(notes) do local a, b = max(d.pos, d.time(n.a + o)), min(d.pos + d.len, d.time(n.b + o)); if b - a > .01 then
    local v = -90; for i = max(1, floor((n.a - track.t0) / track.dt) + 1), min(track.n, floor((n.b - track.t0) / track.dt) + 1) do v = max(v, track.e[i] or -90) end
    r.MIDI_InsertNote(tk, false, false, r.MIDI_GetPPQPosFromProjTime(tk, a), r.MIDI_GetPPQPosFromProjTime(tk, b), 0, max(0, min(127, E.named(d.set, n))), max(20, min(127, floor(110 + (v + (n.gain or 0) - top) * 2.2))), true) end end end
  r.MIDI_Sort(tk) return true
end
return R
end
