-- The step sequencer: a grid that writes normal MIDI regions, as the Step Sequencer of Logic. Drawn
-- with reapertino_ui.lua.
--
-- What a pattern is and which notes it makes: reapertino_pattern.lua. What the buttons do to it:
-- reapertino_pattern_edit.lua. This file is only the window.
--
-- It shows the pattern of the selected region, or of the region under the playhead on the selected
-- track. Nothing is written before the user changes something: each
-- change is one undo step, a stroke over several steps too. When somebody else has changed the
-- notes of the region, the panel says so and asks which ones count.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local E = dofile(HERE .. "reapertino_pattern.lua")
local X = dofile(HERE .. "reapertino_pattern_edit.lua")(E)
local F = dofile(HERE .. "reapertino_pattern_factory.lua")
local N = dofile(HERE .. "reapertino_track_names.lua")
local C, M, px = U.c, U.mouse, U.px
local floor, max, min = math.floor, math.max, math.min
local EXT = "ReaPertino"
U.em = true
local DARK = U.look.variant == "dark13"
local function setting(name, v)
  if v ~= nil then
    r.SetExtState(EXT, "steps_" .. name, tostring(v), true)
  end
  return r.GetExtState(EXT, "steps_" .. name)
end
local function flag(name, default)
  local v = setting(name)
  if v == "" then
    return default
  end
  return v == "1"
end
local function keep(name, v)
  setting(name, v and 1 or 0)
  U.dirty = true
  return v
end
local browser, inspector, fit, wide, sound, follow =
  flag("browser", false),
  flag("inspector", false),
  flag("fit", true),
  flag("wide", false),
  flag("sound", true),
  flag("follow", false)
local tall = max(26, min(90, tonumber(setting("tall")) or 41)) -- height of a row
-- when numbers stand on the steps
local values = setting("values")
if values ~= "edit" and values ~= "row" then
  values = "all"
end
local tab = setting("tab")
if tab ~= "Row" and tab ~= "Step" then
  tab = "Pattern"
end
-- the edit mode at the right side of the selector; its left side is lit
local other, only_on = X.MODE[setting("mode")] and setting("mode") or "vel", true

-- what is shown
-- ---------------------------------------------------------------------------------------------------------------------
local it, tk, track, P -- the region, its take and track, its pattern
-- "none", "audio", "plain" (MIDI without a pattern), "pattern"
local what = "none"
local state, phase, lead = "ok", 0, nil -- see E.check
-- while the mouse is down: {Q = the pattern as it will be, name = of the undo step}
local work
local sel -- {r1, i1 (where it began), r2, i2} selected steps
local chosen = {} -- ids of the selected rows
local opened = {} -- [pattern and row] = edit modes of its subrows
-- first pixel of the rows that is shown; first page of steps
local scroll, page = 0, 0
local clip_steps, clip_row, clip_page
-- "add" or "assign"; live record; MIDI in; the pattern that plays by itself
local learn, record, stepin, preview
local bubble -- the value above the step that is dragged
-- the stroke of the mouse, see start_stroke(); a row that is moved: {k, to}
local S, carry
-- recorded notes that are not written yet, one entry for each take: {tk, it, at = when the last one
-- came, notes}
local waits = {}
local proj -- the project of the region that is shown
local say = U.say
local function alive(k, t)
  return k and r.ValidatePtr2(0, k, t)
end
local function track_name(t)
  local _, n = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  return n ~= "" and n or "Track " .. floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER"))
end
local function playing()
  return r.GetPlayState() & 1 == 1
end
local function here()
  return playing() and r.GetPlayPosition2() or r.GetCursorPosition()
end
local function find_track()
  local t = r.GetLastTouchedTrack()
  if not (alive(t, "MediaTrack*") and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack2(0, 0, false)
  end
  if t == r.GetMasterTrack(0) then
    t = nil
  end
  return t
end
local function target() -- region, take, what
  local plain, audio
  for i = 0, min(r.CountSelectedMediaItems(0), 200) - 1 do
    local x = r.GetSelectedMediaItem(0, i)
    local k = r.GetActiveTake(x)
    if k and r.TakeIsMIDI(k) then
      if E.text(k) ~= "" then
        return x, k, "pattern"
      end
      plain = plain or x
    else
      audio = audio or x
    end
  end
  if plain then
    return plain, r.GetActiveTake(plain), "plain"
  end
  if audio then
    return audio, nil, "audio"
  end
  local t = find_track()
  if not t then
    return nil, nil, "none"
  end
  local p = here() + 1e-7
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local x = r.GetTrackMediaItem(t, i)
    local a = r.GetMediaItemInfo_Value(x, "D_POSITION")
    if a > p then
      break
    end
    if a + r.GetMediaItemInfo_Value(x, "D_LENGTH") > p then
      local k = r.GetActiveTake(x)
      if k and r.TakeIsMIDI(k) then
        return x, k, E.text(k) ~= "" and "pattern" or "plain"
      end
      return x, nil, "audio"
    end
  end
  return nil, nil, "none"
end
-- of the notes of this track, REAPER knows them (piano roll, .midnam files)
local names = {}
local function note_name(p, ch)
  local k = ch << 7 | p
  local n = names[k]
  if n == nil then
    n = track and alive(track, "MediaTrack*") and r.GetTrackMIDINoteNameEx(0, track, p, ch) or false
    if n == "" then
      n = false
    end
    names[k] = n
  end
  return n or nil
end
local memo, lit = {}, "" -- see E.now; which steps are lit now
local seen -- the signature this was read for
-- of the selection, when the pattern is another one now
local function repair()
  if sel and (sel.r1 > #P.rows or sel.r2 > #P.rows or max(sel.i1, sel.i2) > P.len) then
    sel = nil
  end
  for _, row in ipairs(P.rows) do
    if chosen[row.id] then
      return
    end
  end
  chosen = {}
  if P.rows[1] then
    chosen[P.rows[1].id] = true
  end
end
local function load(sign, x, k, w)
  seen = sign
  names, memo = {}, {}
  if k ~= tk then
    work, sel, chosen, scroll, page = nil, nil, {}, 0, 0
  end
  it, tk, what = x, k, w
  track = it and r.GetMediaItemTrack(it) or find_track()
  proj = r.EnumProjects(-1, "")
  P = nil
  if what == "pattern" then
    P = E.read(tk)
    if P then
      state, phase, lead = E.check(tk, P)
      repair()
    else
      what = (tonumber(E.text(tk):match("^(%d+)|")) or 1) > 1 and "newer" or "plain"
    end
  end
end
-- One rule for all that waits, is typed or dragged: it belongs to the take it began on. While
-- something is typed or dragged that take stays on the screen; recorded notes
-- are written before another take is shown and before anything is edited. When the take is gone, they are dropped
local function typing()
  return U.edit and U.edit.id ~= "find"
end
local function busy()
  return work or carry or typing() or P and M.held
end
local function drop()
  work, S, carry, bubble, M.held = nil, nil, nil, nil, nil
  if typing() then
    U.finish(false)
  end
  for i = #waits, 1, -1 do
    if waits[i].tk == tk then
      table.remove(waits, i)
    end
  end
  U.dirty = true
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
local flush, done
local function settle()
  home(function()
    if alive(tk, "MediaItem_Take*") and alive(it, "MediaItem*") then
      if typing() then
        U.finish(true)
      end
      if work then
        done()
      end
      flush(tk)
    end
    drop()
  end)
end
local function content(k)
  local _, h = r.MIDI_GetHash(k, false, "")
  return E.text(k) .. h
end
local function sign(x, k, w)
  local t = x and r.GetMediaItemTrack(x) or find_track()
  local o = { tostring(x), tostring(k), w, tostring(t), r.CountTracks(0) }
  if t then
    o[#o + 1] = track_name(t)
    o[#o + 1] = r.GetTrackColor(t)
    o[#o + 1] = r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT")
  end
  if x then
    for _, q in ipairs({ "D_POSITION", "D_LENGTH", "C_LOCK", "B_LOOPSRC" }) do
      o[#o + 1] = r.GetMediaItemInfo_Value(x, q)
    end
  end
  if k then
    if w == "pattern" then
      o[#o + 1] = E.text(k)
      local _, h = r.MIDI_GetHash(k, false, "")
      o[#o + 1] = h
      o[#o + 1] = r.GetMediaItemTakeInfo_Value(k, "D_PLAYRATE")
      o[#o + 1] =
        select(2, r.GetSetMediaItemTakeInfo_String(k, "P_EXT:reapertino_quantize", "", false))
    end
    o[#o + 1] = r.GetTakeName(k)
  end
  return table.concat(o, "\n")
end
local function signature()
  if proj and proj ~= r.EnumProjects(-1, "") then
    settle()
  end
  local x, k, w
  if busy() and alive(tk, "MediaItem_Take*") and alive(it, "MediaItem*") then
    x, k, w = it, tk, E.text(tk) ~= "" and "pattern" or "plain"
  else
    x, k, w = target()
    if k ~= tk then
      settle()
    end
  end
  local s = sign(x, k, w)
  if s ~= seen then
    if work and work.content ~= content(tk) then
      drop()
    end
    load(s, x, k, w)
  end
  return s .. (work and "w" or "") .. lit
end
-- the pattern as it is on the screen
local function now()
  return work and work.Q or P
end
local function key_of(row)
  return P.seed .. ":" .. row.id
end
local function subs(row)
  return opened[key_of(row)]
end

-- changes
-- ---------------------------------------------------------------------------------------------------------------------------
local function why_not(x, k) -- why this region cannot be changed now
  x, k = x or it, k or tk
  if not alive(x, "MediaItem*") or not alive(k, "MediaItem_Take*") then
    return "This region is gone."
  end
  if r.GetMediaItemInfo_Value(x, "C_LOCK") & 1 == 1 then
    return "This region is locked. Unlock it first."
  end
  if r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(x), "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
end
local ASK = {
  changed = "The notes of this region were changed elsewhere. Choose above which ones count.",
  stretch = "This region was stretched. Choose above what counts.",
}
local function can()
  if not P then
    return false
  end
  local no = why_not() or ASK[state]
  if no then
    say(no, true, 6)
    return false
  end
  return true
end
local function ready()
  flush()
  return can()
end
local restart -- the preview plays the new notes
-- fill: also the silent part of a region that is longer than its notes
local function write(Q, name, fill)
  local ok, k
  U.change(name, function()
    ok, k = E.write(tk, Q, phase, lead, not fill)
    if not ok then
      return false
    end
    tk = k
  end, 4)
  if not ok then
    seen = nil
    say("REAPER did not take the notes.", true, 6)
    return
  end
  P, memo = Q, {}
  state, phase, lead = E.check(tk, P)
  repair()
  seen = sign(it, tk, "pattern")
  if restart then
    restart()
  end
end
local function commit(Q, name)
  if E.encode(Q, true) == E.encode(P, true) then
    return false
  end
  write(Q, name)
  return true
end
local function edit(name, fn)
  if work or not ready() then
    return false
  end
  local Q = E.copy(P)
  fn(Q)
  U.dirty = true
  return commit(Q, name)
end
local function begin(name)
  if work or not ready() then
    return false
  end
  work = { Q = E.copy(P), name = name, from = E.copy(P), content = content(tk) }
  return true
end
done = function()
  local w = work
  work = nil
  U.dirty = true
  if w then
    home(function()
      if alive(tk, "MediaItem_Take*") and content(tk) == w.content and can() then
        commit(w.Q, w.name)
      end
    end)
  end
end
local function type_in(id, text, fn, live)
  U.type(id, text, function(s)
    home(function()
      fn(s)
    end)
  end, live)
end
-- rows that a button works on: all selected ones when its row is one of them
local function rows_of(Q, row)
  local o = {}
  if row and not chosen[row.id] then
    return { select(2, X.find(Q, row.id)) }
  end
  for _, q in ipairs(Q.rows) do
    if chosen[q.id] then
      o[#o + 1] = q
    end
  end
  return o
end
local function first_row()
  if P then
    for i, row in ipairs(P.rows) do
      if chosen[row.id] then
        return row, i
      end
    end
  end
end
local function choose(row)
  chosen = { [row.id] = true }
end
local function block()
  if not sel then
    return
  end
  return min(sel.r1, sel.r2), max(sel.r1, sel.r2), min(sel.i1, sel.i2), max(sel.i1, sel.i2)
end

-- sound
-- -------------------------------------------------------------------------------------------------------------------------------
local TEMP = r.GetResourcePath() .. "/Data/ReaPertino"
local voices, turn = {}, 0 -- previews that play: {handle, till}
local function hush()
  for _, v in ipairs(voices) do
    r.CF_Preview_Stop(v[1])
  end
  voices = {}
end
r.atexit(function()
  if flush then
    pcall(flush)
  end
  hush()
  if preview then
    r.CF_Preview_Stop(preview.h)
  end
  for i = 0, 3 do
    os.remove(TEMP .. "/steps" .. i .. ".mid")
  end
end)
-- plays them through the instrument of the track. The notes end by themselves, or with the handle
local function sing(notes, others, len, bpm, loop)
  if not r.CF_CreatePreview or not alive(track, "MediaTrack*") then
    return
  end
  r.RecursiveCreateDirectory(TEMP, 0)
  turn = (turn + 1) % 4
  local name = TEMP .. "/steps" .. turn .. ".mid"
  local f = io.open(name, "wb")
  if not f then
    return
  end
  f:write(X.midi(notes, others, len, bpm))
  f:close()
  local s = r.PCM_Source_CreateFromFile(name)
  if not s then
    return
  end
  local h = r.CF_CreatePreview(s)
  r.CF_Preview_SetOutputTrack(h, 0, track)
  if loop then
    r.CF_Preview_SetValue(h, "B_LOOP", 1)
  end
  r.CF_Preview_Play(h)
  r.PCM_Source_Destroy(s)
  return h
end
local function hear(row, i) -- one step, or the note of a row
  if not sound or playing() or preview or not row or row.kind ~= "note" then
    return
  end
  -- the file goes on after the note: a stop while it plays ends every note once more
  hush()
  local h = sing(
    {
      {
        a = 0,
        b = 360,
        c = E.ch(P, row) - 1,
        p = i and X.pitch(row, i) or row.num,
        v = i and E.get(row, i, "vel") or 100,
      },
    },
    nil,
    7680,
    120
  )
  if h then
    voices[1] = { h, r.time_precise() + 0.6 }
  end
end
-- quarters in a minute, also in 7/8
local function pace(t)
  t = t or it and alive(it, "MediaItem*") and r.GetMediaItemInfo_Value(it, "D_POSITION") or 0
  return (r.TimeMap2_timeToQN(0, t + 0.01) - r.TimeMap2_timeToQN(0, t)) * 6000
end
local function stop_preview()
  if preview then
    r.CF_Preview_Stop(preview.h)
    preview = nil
    memo = {}
    U.dirty = true
  end
end
local function start_preview(at)
  local Q, total = E.copy(P), 0
  local one = E.cycle(Q)
  local n = max(1, min(32, 122880 // one))
  total = n * one
  local notes, others = E.make(Q, { phase = 0, len = total, eff = 960, stop = total })
  local h = sing(notes, others, total, pace(), true)
  if not h then
    say("This needs the SWS extension.", true)
    return
  end
  if at then
    r.CF_Preview_SetValue(h, "D_POSITION", at)
  end
  preview = { h = h, bpm = pace(), len = total, tk = tk }
  memo = {}
  U.dirty = true
end
restart = function()
  if preview then
    local _, p = r.CF_Preview_GetValue(preview.h, "D_POSITION")
    r.CF_Preview_Stop(preview.h)
    preview = nil
    start_preview(p)
  end
end
local function toggle_preview()
  if preview then
    stop_preview()
  elseif P then
    hush()
    if playing() then
      r.OnStopButton()
    end
    start_preview()
  end
end
-- a time of the project -> ticks of the pattern, nil outside of the region z = {it, tk, P, phase}
-- functions that draw, and others that need no name of their own
local D = {}
function D.ticks(z, p)
  local w = z.P.w
  local a = r.GetMediaItemInfo_Value(z.it, "D_POSITION")
  if not w or p < a or p >= a + r.GetMediaItemInfo_Value(z.it, "D_LENGTH") then
    return
  end
  local t = r.MIDI_GetPPQPosFromProjTime(z.tk, p)
  if t >= w.len then
    t = t % w.len
  end
  return (t + z.phase) * 960 / w.eff
end
-- where in the pattern the music is now, in ticks. nil when it is somewhere else
local function position()
  if preview then
    local ok, p = r.CF_Preview_GetValue(preview.h, "D_POSITION")
    return ok and p * preview.bpm * 16 or nil
  end
  if playing() and P and alive(tk, "MediaItem_Take*") then
    return D.ticks({ it = it, tk = tk, P = P, phase = phase }, r.GetPlayPosition())
  end
end

-- new patterns, conversion
-- --------------------------------------------------------------------------------------------------------------
local DRUMS = {
  kick = 1,
  snare = 1,
  clap = 1,
  hihat = 1,
  cymbal = 1,
  tom = 1,
  drums = 1,
  percussion = 1,
  shaker = 1,
  tambourine = 1,
}
local function is_drums(t)
  if DRUMS[N.match(track_name(t)) or ""] then
    return true
  end
  local n = 0
  for p = 35, 60 do
    if note_name(p, 0) then
      n = n + 1
    end
  end
  return n >= 6
end
local function template(name)
  for _, q in ipairs(X.load_all()) do
    if q.kind == "template" and q.name == name then
      return E.decode(q.text)
    end
  end
end
local function start_pattern(t) -- what a new pattern has
  local drums = is_drums(t)
  local Q = template(drums and "Default Drums" or "Default Melodic")
  if Q then
    Q.seed = E.seed()
    return Q
  end
  for _, g in ipairs(F.list) do
    for _, d in ipairs(g[2]) do
      if d[1] == (drums and "Drum Kit" or "C Major Scale") then
        Q = F.build(E, d)
      end
    end
  end
  if drums then
    local own = {}
    for p = 0, 127 do
      if note_name(p, 0) and #own < 16 then
        own[#own + 1] = p
      end
    end
    if #own >= 4 then
      Q.rows = {}
      for _, p in ipairs(own) do
        E.add(Q, "note", p)
      end
    end
  end
  return Q
end
local function create(Q, name, t)
  t = t or track
  if not alive(t, "MediaTrack*") then
    say("Select an instrument track first.", true, 6)
    return
  end
  if r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT") > 0 then
    say("This track is frozen. Unfreeze it first.", true, 6)
    return
  end
  local why
  U.change("Create pattern region", function()
    local x, w = E.create(t, here(), Q or start_pattern(t), name)
    if not x then
      why = w
      return false
    end
    r.SelectAllMediaItems(0, false)
    r.SetMediaItemSelected(x, true)
  end)
  if why then
    say(why .. ".", true, 6)
  end
  seen = nil
end
-- the notes of a region -> pattern. Says first what that does
local function convert(k, old)
  flush()
  local notes = E.events(k)
  if not notes or #notes == 0 then
    say("There are no notes in this region.", true, 6)
    return
  end
  if #notes > 3000 then
    say("This region has too many notes for a pattern (" .. #notes .. ").", true, 6)
    return
  end
  local _, at = E.pace(k)
  if at then
    say("This region has a tempo of its own, a pattern cannot follow it.", true, 8)
    return
  end
  local Q, t, phase_, lead_ = E.from_region(k, old, track and is_drums(track))
  if not Q then
    say("These notes do not make a pattern.", true, 6)
    return
  end
  if not old and track and is_drums(track) then
    Q.drums = true
  end
  local text, good = X.report(t, E.foreign(k, Q))
  if
    not good
    and r.MB(
        text .. "\n\nThe pattern has " .. Q.len .. " steps of " .. E.RATE_NAME[Q.rate] .. ". Go on?",
        old and "Take Over the Changes" or "Convert to Pattern Region",
        1
      )
      ~= 1
  then
    return
  end
  if not alive(k, "MediaItem_Take*") then
    return
  end
  U.change(old and "Take over notes into the pattern" or "Convert to pattern region", function()
    local len = select(3, E.events(k)).t
    E.bake(k)
    local ok = E.write(k, Q, phase_, lead_, true)
    if not ok then
      return false
    end
    if not old and not E.silent(k, len) then
      r.SetMediaItemInfo_Value(r.GetMediaItemTake_Item(k), "B_LOOPSRC", 1)
    end
  end, 4)
  say(text, false, 6)
  seen = nil
end
local function to_plain()
  flush()
  local no = why_not()
  if no then
    say(no, true, 6)
    return
  end
  stop_preview()
  U.change("Convert to MIDI region", function()
    E.free(tk)
  end, 4)
  seen = nil
end
local function use_again()
  local no = why_not()
  if no then
    say(no, true, 6)
    return
  end
  if state == "stretch" then
    phase = floor(phase * E.pace(tk) / P.w.eff + 0.5)
  end
  write(E.copy(P), "Write the pattern again", true)
end
local function load_pattern(Q, name)
  if what == "none" then
    create(Q, name)
    return
  end
  if what ~= "pattern" then
    say("Select a pattern region, or a place without a region.", true, 6)
    return
  end
  if not ready() then
    return
  end
  Q.seed = E.seed()
  sel, chosen = nil, {}
  write(Q, "Load pattern " .. name)
  if Q.rows[1] then
    choose(Q.rows[1])
  end
end
local function ask_name(title, text)
  local ok, s = r.GetUserInputs(title, 1, "Name:,extrawidth=160", (text:gsub(",", " ")))
  return ok and X.clean(s) or nil
end
local saved -- the list of the browser
local function save(kind)
  if not P then
    return
  end
  local name = ask_name(
    kind == "template" and "Save Template" or "Save Pattern",
    alive(tk, "MediaItem_Take*") and r.GetTakeName(tk) or "Pattern"
  )
  if not name then
    return
  end
  for _, q in ipairs(X.load_all()) do
    if
      q.kind == kind
      and q.name == name
      and r.MB('"' .. name .. '" exists already. Replace it?', "Step Sequencer", 4) ~= 6
    then
      return
    end
  end
  local ok, why = X.save(kind, name, P)
  if ok then
    say('Saved: "' .. name .. '"', false, 4)
  else
    say("The pattern cannot be saved: " .. tostring(why), true)
  end
  saved = nil
end

-- what menus and keys do
-- ---------------------------------------------------------------------------------------------------------------------
local A = {} -- they are in one table: Lua allows 200 names
local function mode_now()
  return only_on and "on" or other
end
local function set_mode(m)
  if m == "on" then
    only_on = true
  else
    other, only_on = m, false
    setting("mode", m)
  end
  U.dirty = true
end
local function each(name, mode, fn)
  return edit(name, function(Q)
    for _, row in ipairs(rows_of(Q)) do
      fn(Q, row, mode)
    end
  end)
end
local function all(name, mode, fn)
  return edit(name, function(Q)
    for _, row in ipairs(Q.rows) do
      fn(Q, row, mode)
    end
  end)
end
local function steps(name, fn)
  if not sel then
    return false
  end
  return edit(name, function(Q)
    local a, b, c, d = block()
    for k = a, b do
      for i = c, d do
        fn(Q, Q.rows[k], i)
      end
    end
  end)
end
function A.toggle_steps()
  if not sel then
    return
  end
  local a, b, c, d = block()
  local on = false
  for k = a, b do
    for i = c, d do
      on = on or not E.get(P.rows[k], i, "on")
    end
  end
  steps("Steps on or off", function(_, row, i)
    E.put(row, i, "on", on)
  end)
end
function A.clear_block()
  if sel then
    edit("Clear steps", function(Q)
      X.clear_steps(Q, block())
    end)
  end
end
function A.copy_steps()
  if sel then
    clip_steps = X.cut_steps(P, block())
  end
end
function A.paste_steps()
  if sel and clip_steps then
    local a, _, c = block()
    edit("Paste steps", function(Q)
      X.paste_steps(Q, clip_steps, a, c)
    end)
  end
end
function A.repeat_step()
  if not sel then
    return
  end
  local a, b, c, d = block()
  local s = X.cut_steps(P, a, b, c, d)
  if d + 1 > P.len then
    return
  end
  edit("Repeat steps", function(Q)
    X.paste_steps(Q, s, a, d + 1)
  end)
  sel = { r1 = a, r2 = b, i1 = d + 1, i2 = min(P.len, 2 * d - c + 1) }
end
function A.copy_row()
  local row = first_row()
  if row then
    clip_row = E.copy(row)
  end
end
function A.paste_row(only)
  if not clip_row then
    return
  end
  each(only and "Paste row settings" or "Paste row", nil, function(Q, row)
    X.paste_row(Q, row, clip_row, only)
  end)
end
local function new_row(Q, row)
  chosen = { [row.id] = true }
  sel = nil
end
function A.paste_new()
  if clip_row and P then
    local _, i = first_row()
    edit("Paste to new row", function(Q)
      new_row(Q, X.new_row(Q, clip_row, (i or #Q.rows) + 1))
    end)
  end
end
function A.duplicate()
  local _, i = first_row()
  if i then
    edit("Duplicate row", function(Q)
      local q = X.duplicate(Q, i)
      if q then
        new_row(Q, q)
      end
    end)
  end
end
function A.delete_rows()
  local _, i = first_row()
  if i then
    edit("Delete row", function(Q)
      X.remove(Q, chosen)
    end)
    sel = nil
    local row = P.rows[min(i, #P.rows)]
    if row then
      choose(row)
    end
  end
end
function A.delete_unused()
  edit("Delete unused rows", function(Q)
    local ids = {}
    for _, i in ipairs(X.unused(Q)) do
      ids[Q.rows[i].id] = true
    end
    X.remove(Q, ids)
  end)
  sel = nil
end
function A.clear(mode, whole)
  return (whole and all or each)(
    mode and "Clear " .. X.MODE[mode][2]:lower() or whole and "Clear pattern" or "Clear row",
    mode,
    function(Q, row)
      X.clear(Q, row, mode)
    end
  )
end
function A.dice(mode, whole)
  (whole and all or each)("Randomize " .. X.MODE[mode][2]:lower(), mode, function(Q, row)
    X.random(Q, row, mode)
    if Q.mono and mode == "on" then
      X.mono(Q, row)
    end
  end)
end
function A.dice_steps()
  if not sel then
    return
  end
  local a, b, c, d = block()
  local only = {}
  for i = c, d do
    only[i] = true
  end
  local m = mode_now()
  edit("Randomize steps", function(Q)
    for k = a, b do
      X.random(Q, Q.rows[k], m, only)
    end
  end)
end
function A.rotate(by, mode, whole)
  (whole and all or each)("Rotate steps", mode, function(Q, row)
    X.rotate(Q, row, by, mode ~= "on" and mode or nil)
  end)
end
function A.bump(mode, by, whole)
  (whole and all or each)(X.MODE[mode][2] .. (by > 0 and " up" or " down"), mode, function(Q, row)
    X.bump(Q, row, mode, by)
  end)
end
function A.transpose(by)
  edit("Transpose pattern", function(Q)
    if not X.transpose(Q, Q.rows, by) then
      say("A row would leave the keyboard.", true, 5)
    end
  end)
end
function A.transpose_steps(by) -- the keys: the selected steps, without one the pattern
  if not sel then
    return A.transpose(by)
  end
  steps("Transpose steps", function(Q, row, i)
    if row.kind == "note" then
      local oct = by % 12 == 0 and "oct" or "note"
      X.set(Q, row, oct, i, X.get(Q, row, oct, i) + (oct == "oct" and by // 12 or by))
    end
  end)
end
function A.play_mode(m, row)
  if row then
    each("Playback mode", nil, function(_, q)
      q.mode = m
    end)
  else
    edit("Playback mode", function(Q)
      Q.mode = m or "fwd"
    end)
  end
end
function A.rate_step(by, row)
  local function step(t)
    for i, q in ipairs(X.AXIS) do
      if q == t then
        return X.AXIS[max(1, min(#X.AXIS, i + by))]
      end
    end
    return t
  end
  if row then
    each("Step rate", nil, function(Q, q)
      q.rate = step(E.rate(Q, q))
    end)
  else
    edit("Step rate", function(Q)
      Q.rate = step(Q.rate)
    end)
  end
end
function A.loop_step(a, b)
  each("Loop of the row", nil, function(Q, q)
    X.loop(Q, q, a and E.first(q) + a, b and E.last(Q, q) + b)
  end)
end
function A.switch(k)
  each(k == "mute" and "Mute row" or "Solo row", nil, function(_, q)
    q[k] = not q[k] or nil
  end)
end
local function default_subs(row)
  return { table.unpack(X.SUBS[row.kind == "note" and "note" or "auto"]) }
end
function A.unfold(open, whole)
  if not P then
    return
  end
  for _, row in ipairs(whole and P.rows or rows_of(P)) do
    opened[key_of(row)] = open and (subs(row) or default_subs(row)) or nil
  end
  U.dirty = true
end
function A.store_default()
  local drums = P and (P.drums or is_drums(track))
  if P then
    local ok, why = X.save("template", drums and "Default Drums" or "Default Melodic", P)
    say(
      ok
          and "New patterns on " .. (drums and "drum" or "melodic") .. " tracks begin with these rows."
        or "It cannot be saved: " .. tostring(why),
      not ok,
      6
    )
    saved = nil
  end
end
function A.revert_default()
  local drums = track and is_drums(track)
  X.delete("template", drums and "Default Drums" or "Default Melodic")
  saved = nil
  say("New patterns begin with the rows of this program again.", false, 5)
end
function A.rename_row(row)
  if row then
    type_in("row" .. row.id, X.name(P, row, note_name), function(s)
      local new = X.clean(s)
      if new == X.name(P, row, note_name) then
        return
      end
      edit("Rename row", function(Q)
        local _, q = X.find(Q, row.id)
        if q then
          q.name = new
        end
      end)
    end)
  end
end
local function select_step(dr, di, more)
  if not P or #P.rows == 0 then
    return
  end
  if not sel then
    local _, i = first_row()
    sel = { r1 = i or 1, r2 = i or 1, i1 = 1, i2 = 1 }
  else
    sel.r2, sel.i2 = max(1, min(#P.rows, sel.r2 + dr)), max(1, min(P.len, sel.i2 + di))
    if not more then
      sel.r1, sel.i1 = sel.r2, sel.i2
    end
  end
  choose(P.rows[sel.r2])
  sel.show = true
  U.dirty = true
  if not more then
    hear(P.rows[sel.r2], sel.i2)
  end
end

-- the assignment of a row
-- ------------------------------------------------------------------------------------------------------------------------
-- pick(kind, number, melodic); now_: the row that is changed, or nil for a new one
local function assign_menu(pick, now_)
  local Q = P
  local m, t, all_, own, drums = {}, X.taken(Q), {}, {}, {}
  local function tick(k, n)
    return now_ and now_.kind == k and (n == nil or now_.num == n) or false
  end
  for p = 127, 0, -1 do
    if note_name(p, 0) then
      table.insert(own, 1, {
        note_name(p, 0) .. "  (" .. E.pitch_name(p) .. ")",
        function()
          pick("note", p)
        end,
        on = tick("note", p),
      })
    end
  end
  for p = 35, 81 do
    drums[#drums + 1] = {
      E.DRUMS[p]
        .. "  ("
        .. E.pitch_name(p)
        .. ")"
        .. (t[p] and not tick("note", p) and "  •" or ""),
      function()
        pick("note", p)
      end,
      on = tick("note", p),
    }
  end
  for o = 10, 0, -1 do
    local s = {}
    for k = 11, 0, -1 do
      local p = o * 12 + k
      if p < 128 then
        s[#s + 1] = {
          E.pitch_name(p) .. (t[p] and not tick("note", p) and "  •" or ""),
          function()
            pick("note", p)
          end,
          on = tick("note", p),
        }
      end
    end
    all_[#all_ + 1] =
      { E.pitch_name(o * 12) .. " to " .. E.pitch_name(min(127, o * 12 + 11)), sub = s }
  end
  if #own > 0 then
    m[#m + 1] = { "Names of This Track", sub = own }
  end
  m[#m + 1] = { "Notes", sub = all_ }
  m[#m + 1] = { "Drums", sub = drums }
  if now_ and now_.kind == "note" then
    m[#m + 1] = {
      "Melodic",
      function()
        pick("note", now_.num, not now_.melodic)
      end,
      on = now_.melodic,
    }
  elseif not now_ then
    m[#m + 1] = {
      "Melodic",
      function()
        pick("note", 60, true)
      end,
    }
  end
  local a, more = {}, {}
  for _, n in ipairs({ 1, 2, 4, 5, 7, 10, 11, 64, 65, 66, 67, 71, 72, 73, 74, 91, 93 }) do
    a[#a + 1] = {
      E.CCS[n] .. "  (CC " .. n .. ")",
      function()
        pick("cc", n)
      end,
      on = tick("cc", n),
    }
  end
  a[#a + 1] = { "-" }
  a[#a + 1] = {
    "Pitch Bend",
    function()
      pick("bend", 0)
    end,
    on = tick("bend"),
  }
  a[#a + 1] = {
    "Channel Pressure",
    function()
      pick("press", 0)
    end,
    on = tick("press"),
  }
  a[#a + 1] = { "-" }
  for o = 0, 119, 10 do
    local s = {}
    for n = o, o + 9 do
      s[#s + 1] = {
        "CC " .. n .. (E.CCS[n] and "  " .. E.CCS[n] or ""),
        function()
          pick("cc", n)
        end,
        on = tick("cc", n),
      }
    end
    more[#more + 1] = { "CC " .. o .. " to " .. o + 9, sub = s }
  end
  a[#a + 1] = { "All Controllers", sub = more }
  m[#m + 1] = { "-" }
  m[#m + 1] = { "Automation", sub = a }
  return m
end
local function asks_foreign(Q)
  local n = E.foreign(tk, Q)
  return n == 0
    or r.MB(
        (n == 1 and "There is 1 event" or "There are " .. n .. " events")
          .. " of this kind in the region already. The row replaces them. Go on?",
        "Step Sequencer",
        1
      )
      == 1
end
local function add_row(kind, num, melodic)
  if not ready() then
    return
  end
  local Q = E.copy(P)
  local _, i = first_row()
  local row = E.add(Q, kind, num, i and i + 1)
  if melodic then
    row.melodic = true
  end
  if kind ~= "note" and not asks_foreign(Q) then
    return
  end
  new_row(Q, row)
  commit(Q, "Add row")
  hear(row)
end
local function assign(id, kind, num, melodic)
  if not ready() then
    return
  end
  local Q = E.copy(P)
  local _, row = X.find(Q, id)
  if not row then
    return
  end
  -- values of the other kind mean nothing here
  if (row.kind == "note") ~= (kind == "note") then
    for i = 1, 64 do
      for _, k in ipairs({ "note", "oct", "vel", "gate", "rep", "ramp", "curve", "dist", "val" }) do
        E.put(row, i, k, nil)
      end
    end
  end
  row.kind, row.num, row.name, row.icon = kind, num, nil, nil
  if melodic ~= nil then
    row.melodic = melodic or nil
    if not melodic then
      for i = 1, 64 do
        E.put(row, i, "note", nil)
        E.put(row, i, "oct", nil)
      end
    end
  end
  if kind ~= "note" and not asks_foreign(Q) then
    return
  end
  commit(Q, "Change row")
  hear(row)
end
local function set_learn(k)
  learn = learn ~= k and k or nil
  if learn then
    stepin = nil
    say(
      learn == "add"
          and "Play notes: each new one gets a row. Click the button again when you are done."
        or "Play a note: the selected row takes it, then the next row waits.",
      false,
      8
    )
  end
  U.dirty = true
end
local function add_menu(x, y)
  local m = assign_menu(add_row)
  table.insert(m, 1, {
    "Learn (Add)",
    function()
      set_learn("add")
    end,
    on = learn == "add",
  })
  table.insert(m, 2, {
    "Learn (Assign)",
    function()
      set_learn("assign")
    end,
    on = learn == "assign",
  })
  table.insert(m, 3, { "-" })
  U.menu(m, x, y)
end
local function rate_menu(now_, pick, inherit)
  local m, g = {}, { {}, {}, {} }
  if inherit then
    m[1] = {
      inherit,
      function()
        pick(nil)
      end,
      on = now_ == nil,
    }
    m[2] = { "-" }
  end
  for _, q in ipairs(E.RATES) do
    local k = q[1]:sub(-1) == "T" and 2 or q[1]:sub(-1) == "D" and 3 or 1
    g[k][#g[k] + 1] = {
      q[1],
      function()
        pick(q[2])
      end,
      on = now_ == q[2],
    }
  end
  for k = 1, 3 do
    for _, q in ipairs(g[k]) do
      m[#m + 1] = q
    end
    m[#m + 1] = { "-" }
  end
  return m
end
local function mode_menu(now_, pick, inherit)
  local m = {}
  if inherit then
    m[1] = {
      inherit,
      function()
        pick(nil)
      end,
      on = now_ == nil,
    }
    m[2] = { "-" }
  end
  for _, q in ipairs(E.MODES) do
    m[#m + 1] = {
      q[2],
      function()
        pick(q[1])
      end,
      on = now_ == q[1],
    }
  end
  return m
end
local function length_menu()
  local m = {}
  for _, g in ipairs(E.LENGTHS) do
    local s = {}
    for _, n in ipairs(g[2]) do
      s[#s + 1] = {
        n .. " Steps",
        function()
          edit("Pattern length", function(Q)
            X.length(Q, n)
          end)
          page = 0
        end,
        on = P.len == n,
      }
    end
    m[#m + 1] = { g[1], sub = s }
  end
  local s = {}
  for n = 1, 64 do
    s[#s + 1] = {
      n .. " Steps",
      function()
        edit("Pattern length", function(Q)
          X.length(Q, n)
        end)
        page = 0
      end,
      on = P.len == n,
    }
  end
  m[#m + 1] = { "-" }
  m[#m + 1] = { "Any Length", sub = s }
  return m
end

-- MIDI from the keyboard
-- -------------------------------------------------------------------------------------------------------------------------------
local last_event -- the newest event we know
local function row_for(Q, p, ch)
  for _, row in ipairs(Q.rows) do
    if row.kind == "note" and row.num == p then
      return row
    end
  end
  local row = E.add(Q, "note", p)
  return row
end
-- Live record. A note counts for the time it was heard at, and goes to the step that begins nearest
-- to it. In the last half step of a region or of the cycle that is
-- the first step of what comes next, also in another region. The notes wait in `waits` until the
-- player pauses, so that a phrase is one undo step
-- [pitch] = the recorded note whose key is still down; from the clock of the MIDI events to what is
-- heard, in seconds
local held, lag, lags = {}, 0, {}
-- p, turn: time of the event, how often the cycle was played
local function key_up(n, p, turn)
  local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  local d = p - n.at + (turn - n.turn) * (b - a)
  if d > 0 then
    n.gate = max(5, min(100, floor(d * pace(p) * 16 * 960 / n.eff * 100 / n.dur + 0.5)))
  end
end
-- writes what waits: all, or only the notes of this take
flush = function(only)
  if #waits == 0 or work then
    return
  end
  local l = waits
  waits = {}
  for _, w in ipairs(l) do
    if only and w.tk ~= only then
      waits[#waits + 1] = w
    else
      for q, n in pairs(held) do
        if n.w == w then
          local _, _, _, _, now_, turn = r.MIDI_GetRecentInputEvent(0)
          if playing() then
            key_up(n, r.GetPlayPosition2(), turn or n.turn)
          end
          held[q] = nil
        end
      end
      local function put(Q)
        for _, n in ipairs(w) do
          local row = row_for(Q, n.p)
          E.put(row, n.i, "on", true)
          E.put(row, n.i, "vel", n.v)
          if n.gate then
            E.put(row, n.i, "gate", n.gate)
          end
        end
      end
      if w.tk == tk then
        edit("Record steps", put)
      elseif not why_not(w.it, w.tk) then
        local Q = E.read(w.tk)
        if Q then
          local st, ph, ld = E.check(w.tk, Q)
          if not ASK[st] then
            put(Q)
            U.change("Record steps", function()
              return E.write(w.tk, Q, ph, ld, true)
            end, 4)
          end
        end
      end
    end
  end
end
function D.record_step(time)
  if record and playing() then
    local d = r.GetPlayPosition2() - r.GetPlayPosition()
    if d >= 0 and d < 0.5 then
      lag = E.usual(lags, d)
    end
  end
  for _, w in ipairs(waits) do
    local down = false
    for _, n in pairs(held) do
      down = down or n.w == w
    end
    if time - w.at > (down and 5 or 1) or not playing() then
      flush()
      break
    end
  end
end
-- which step of this pattern begins nearest to a time. -> step, its length in ticks, and when the
-- next one is nearer but not in this region any more: the time it begins
local function near(z, p, time)
  local t = D.ticks(z, time)
  if not t then
    return
  end
  local row
  for _, q in ipairs(z.P.rows) do
    if q.kind == "note" and q.num == p then
      row = q
      break
    end
  end
  row = row or { id = 0, kind = "note", num = p, steps = {} }
  local m = {}
  local i = E.now(z.P, row, t, m)
  if not i then
    return
  end
  local q = m[row.id]
  local dur = q.to - q.from
  if t - q.from <= q.to - t then
    return i, dur
  end
  local next_ = r.MIDI_GetProjTimeFromPPQPos(
    z.tk,
    r.MIDI_GetPPQPosFromProjTime(z.tk, time) + (q.to - t) * z.P.w.eff / 960
  ) + 0.0015
  local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  if b > a and r.GetSetRepeatEx(0, -1) == 1 and time < b and next_ >= b then
    return i, dur, a
  end
  t = D.ticks(z, next_)
  if not t then
    return i, dur, next_
  end
  m = {}
  local k = E.now(z.P, row, t, m)
  if not k then
    return i, dur
  end
  return k, m[row.id].to - m[row.id].from
end
local function record_note(p, v, at, turn)
  -- heard in the round before: it is early
  local time = at - lag
  local a, b = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  if r.GetSetRepeatEx(0, -1) == 1 and b > a and at >= a then
    time = max(time, a)
  end
  -- the next region has just begun
  if
    time >= r.GetMediaItemInfo_Value(it, "D_POSITION") + r.GetMediaItemInfo_Value(it, "D_LENGTH")
  then
    signature()
    if not P then
      return
    end
  end
  local from = r.GetMediaItemInfo_Value(it, "D_POSITION")
  if time < from and from - time < 0.15 then
    time = from
  end
  local z = { it = it, tk = tk, P = P, phase = phase }
  local i, dur, next_ = near(z, p, time)
  if not i or why_not() or ASK[state] then
    return
  end
  -- what comes next: this region again, or, when the panel follows the playhead, the next one of
  -- the track
  if next_ then
    local x
    if r.CountSelectedMediaItems(0) == 0 then
      for n = 0, r.CountTrackMediaItems(track) - 1 do
        local q = r.GetTrackMediaItem(track, n)
        local s = r.GetMediaItemInfo_Value(q, "D_POSITION")
        if s <= next_ + 0.003 and s + r.GetMediaItemInfo_Value(q, "D_LENGTH") > next_ + 0.003 then
          x = q
          break
        end
      end
    else
      x = it
    end
    local k = x and r.GetActiveTake(x)
    local Q = k and r.TakeIsMIDI(k) and (k == tk and P or E.read(k))
    if Q and Q.w and not why_not(x, k) then
      local st, ph = E.check(k, Q)
      local z2 = { it = x, tk = k, P = Q, phase = ph }
      local i2, dur2 = near(z2, p, max(next_, r.GetMediaItemInfo_Value(x, "D_POSITION")) + 0.0015)
      if i2 and not ASK[st] then
        z, i, dur = z2, i2, dur2
      end
    end
  end
  local w
  for _, q in ipairs(waits) do
    if q.tk == z.tk then
      w = q
    end
  end
  if not w then
    w = { tk = z.tk, it = z.it }
    waits[#waits + 1] = w
  end
  local n = { p = p, v = v, i = i, dur = dur, eff = z.P.w.eff, at = at, turn = turn, w = w }
  w[#w + 1] = n
  w.at = r.time_precise()
  held[p] = n
end
local function midi_in(status, p, v, at, turn)
  local on = status >> 4 == 9 and v > 0
  local off = status >> 4 == 8 or status >> 4 == 9 and v == 0
  if not on and not off or not P then
    return
  end
  if on and learn == "add" then
    local t = X.taken(P)
    if not t[p] then
      edit("Add row", function(Q)
        local row = E.add(Q, "note", p)
        chosen = { [row.id] = true }
      end)
    else
      choose(t[p])
    end
  elseif on and learn == "assign" then
    local row, i = first_row()
    if row then
      assign(row.id, "note", p)
      if P.rows[i + 1] then
        choose(P.rows[i + 1])
      else
        learn = nil
      end
    end
  -- into the selected step, then on to the next one
  elseif on and stepin and not playing() then
    if not sel then
      sel = { r1 = 1, r2 = 1, i1 = 1, i2 = 1 }
    end
    local i, id = sel.i2, nil
    edit("Step input", function(Q)
      local row = P.rows[sel.r2]
      row = row and row.melodic and select(2, X.find(Q, row.id)) or row_for(Q, p)
      if row.melodic then
        X.set(Q, row, "oct", i, 0)
        X.set(Q, row, "note", i, p - row.num)
      end
      E.put(row, i, "on", true)
      E.put(row, i, "vel", v)
      id = row.id
    end)
    if id and P then
      local k, row = X.find(P, id)
      if row then
        choose(row)
        sel = { r1 = k, r2 = k, i1 = i % P.len + 1, i2 = i % P.len + 1, show = true }
      end
    end
  elseif record and playing() then
    if at < 0 then
      at = r.GetPlayPosition2()
    end
    if on then
      record_note(p, v, at, turn)
    elseif held[p] then
      key_up(held[p], at, turn)
      held[p].w.at = r.time_precise()
      held[p] = nil
    end
  end
  U.dirty = true
end
local function listen()
  if not (learn or record or stepin) then
    last_event = nil
    return
  end
  local new, l = nil, {}
  for i = 0, 63 do
    local n, m, _, _, at, turn = r.MIDI_GetRecentInputEvent(i)
    if not n or n == 0 or n == last_event then
      break
    end
    new = new or n
    if last_event then
      l[#l + 1] = { m, at, turn }
    end
  end
  if not last_event then
    last_event = new or r.MIDI_GetRecentInputEvent(0) or 0
    return
  end
  if new then
    last_event = new
    for i = #l, 1, -1 do
      local m = l[i][1]
      if #m >= 3 then
        midi_in(m:byte(1), m:byte(2), m:byte(3), l[i][2], l[i][3])
      end
    end
  end
end

-- drawing: colours
-- ----------------------------------------------------------------------------------------------------------------------------------------------
local G = {} -- sizes of this pass, see layout()
local WHITE = { 255, 255, 255 }
local function mix(a, b, t)
  return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
end
-- of a row colour: on, off, half (above the line of a value), line, and the same for steps that are
-- off
local INK = {}
for i = 1, 8 do
  local c = C["sq_r" .. i]
  local off = mix({ 16, 16, 16 }, c, DARK and 0.17 or 0.15)
  INK[i] = {
    on = c,
    half = mix({ 0, 0, 0 }, c, 0.76),
    line = mix(c, WHITE, 0.72),
    off = off,
    off_on = mix(off, c, 0.11),
    off_line = mix(off, c, 0.24),
    number = mix(off, c, 0.62),
    lit = mix(c, WHITE, 0.3),
    lit_off = mix(off, c, 0.12),
    frame = mix(c, WHITE, 0.62),
  }
end
local KIND = {
  kick = 1,
  snare = 2,
  clap = 2,
  click = 2,
  hihat = 3,
  cymbal = 3,
  tom = 4,
  percussion = 7,
  shaker = 7,
  tambourine = 7,
  drums = 6,
}
local looks = {} -- [name] = symbol, so that names are looked up once
local function symbol(row)
  if row.icon then
    return row.icon
  end
  if row.kind ~= "note" then
    return "auto"
  end
  if row.melodic and not row.name then
    return "note"
  end
  local n = X.name(P, row, note_name)
  if looks[n] == nil then
    looks[n] = N.match(n) or false
  end
  local s = looks[n]
  if s and KIND[s] then
    return s
  end
  return P.drums and "drums" or "note"
end
local function ink(row)
  if row.color then
    return INK[row.color] or INK[5]
  end
  if row.kind ~= "note" then
    return INK[6]
  end
  return INK[KIND[symbol(row)] or 5]
end
D.LIT = mix(C.sq_btn, WHITE, 0.16) -- a button that is chosen but not coloured
D.COLOURS = { "Magenta", "Orange", "Cyan", "Green", "Violet", "Blue", "Yellow", "Red" }

-- buttons
-- -------------------------------------------------------------------------------------------------------------------------------------------------------
-- one box with one or more parts: {id, picture or text, function, tip, on = colour, off = grey, w}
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
    local c = q.on or nil
    local function fill(col, al)
      if side == "none" then
        U.rect(at, y, q.w, h, col, al)
      else
        U.box(at, y, q.w, h, px(4), col, al, side)
      end
    end
    if c then
      fill(c)
    end
    if a.held and a.over then
      fill({ 0, 0, 0 }, 0.25)
    elseif a.over then
      fill(WHITE, 0.07)
    end
    if i > 1 and not c and not parts[i - 1].on then
      U.rect(at, y + px(5), 1, h - px(10), C.sq_btn_line)
    end
    local tx = q.menu and q.w - px(14) or q.w
    if q.pic then
      U.icon(q.pic, at, y, tx, h, q.off and 0.3 or 0.92)
    else
      U.text(
        q.text,
        at + px(q.left or 4),
        y,
        tx - px((q.left or 4) + 3),
        h,
        11,
        q.off and C.sq_dim or C.sq_text,
        q.left and nil or "c",
        q.off and 0.6 or 1
      )
    end
    if q.menu then
      U.icon(q.menu, at + q.w - px(16), y, px(12), h, q.off and 0.3 or 0.75)
    end
    if a.press or a.click then
      U.dirty = true
    end
    if a.press and q.press then
      q.press(at, y + h)
    elseif a.click and q.fn then
      q.fn(a)
    elseif a.right and q.right then
      q.right(at, y + h)
    end
    if q.held then
      q.held(a)
    end
    at = at + q.w
  end
  return x + w
end
-- a pop-up field: text with the two small arrows
function D.pop(id, x, y, w, h, text, open, tip, off, back)
  local a = off and {} or U.hit(id, x, y, w, h, tip)
  U.box(x, y, w, h, px(4), back or C.sq_btn)
  if a.over then
    U.box(x, y, w, h, px(4), WHITE, 0.07)
  end
  if type(text) == "table" then
    U.icon(text[1], x, y, w - px(12), h, off and 0.3 or 0.92)
  else
    U.text(text, x + px(8), y, w - px(24), h, 11, off and C.sq_dim or C.sq_text)
  end
  U.icon("updown", x + w - px(15), y, px(11), h, off and 0.3 or 0.7)
  if a.press then
    open(x, y + h)
  end
end
-- "down" and "up" beside each other: a click is one step, a drag up or down many
function D.nudge(id, x, y, w, h, mode, rows, name, off)
  local function part(by)
    return function(a)
      if a.press then
        D.nudge_from = nil
      end
      if a.held and a.moved and not X.SWITCH[mode] and mode ~= "loop" and not off then
        if not work and not D.nudge_from then
          if begin(name) then
            D.nudge_from = {}
            for _, row in ipairs(rows(work.Q)) do
              if X.fits(row, mode) then
                local s = {}
                for i = E.first(row), E.last(work.Q, row) do
                  s[i] = X.get(work.Q, row, mode, i)
                end
                D.nudge_from[row.id] = s
              end
            end
          else
            D.nudge_from = {}
          end
        end
        if work then
          for _, row in ipairs(rows(work.Q)) do
            local s = D.nudge_from[row.id]
            if s then
              local v, u = next(s)
              X.shift(
                work.Q,
                row,
                s,
                mode,
                floor(-a.dy / px(X.field(row, mode) == "vel" and 2 or 6) + 0.5)
              )
              if v then
                bubble = nil
              end
            end
          end
        end
      elseif a.click and not off then
        edit(name, function(Q)
          for _, row in ipairs(rows(Q)) do
            X.bump(Q, row, mode, by)
          end
        end)
      end
    end
  end
  local up = X.SWITCH[mode] and (mode == "on" and "All steps on" or "On for all steps")
    or "Raise the values. Drag for more"
  D.group(
    x,
    y,
    h,
    {
      {
        id = id .. "-",
        pic = "sq_down",
        w = w // 2,
        held = part(-1),
        off = off,
        tip = X.SWITCH[mode] and "Off for all steps" or "Lower the values. Drag for more",
      },
      { id = id .. "+", pic = "sq_up", w = w - w // 2, held = part(1), off = off, tip = up },
    },
    G.btn
  )
end
-- what the dice do in this edit mode
function D.dice_popup(mode, x, y, go)
  local w, h = px(236), px(X.SWITCH[mode] and 92 or 122)
  local d = X.dice[mode]
  U.popup(x, y, w, h, function(x, y)
    local lx, fx, fw, rh = x + px(12), x + px(100), px(124), px(20)
    U.text("Randomize " .. X.MODE[mode][2], lx, y + px(8), w - px(24), rh, 12, C.sq_text)
    local yy = y + px(34)
    local function number(id, label, k, low, high, show)
      U.text(label, lx, yy, px(82), rh, 11, C.sq_dim, "r")
      U.box(fx, yy, fw, rh, px(4), C.sq_field)
      local a = U.hit("dice_" .. id, fx, yy, fw, rh, "Drag up or down")
      if a.press then
        D.dice_from = d[k]
      end
      if a.held and D.dice_from then
        d[k] = max(low, min(high, D.dice_from + floor(-a.dy * (high - low) / px(120) + 0.5)))
        U.dirty = true
      end
      U.text(show and show(d[k]) or d[k] .. "%", fx, yy, fw, rh, 11, C.sq_text, "c")
      yy = yy + rh + px(6)
    end
    if X.SWITCH[mode] then
      number("p", "Probability", "chance", 0, 100)
    else
      U.text("Mode", lx, yy, px(82), rh, 11, C.sq_dim, "r")
      D.group(
        fx,
        yy,
        rh,
        {
          {
            id = "dr",
            text = "Range",
            w = fw // 2,
            on = d.how == "range" and C.sq_blue,
            fn = function()
              d.how = "range"
            end,
          },
          {
            id = "dn",
            text = "Offset",
            w = fw - fw // 2,
            on = d.how == "near" and C.sq_blue,
            fn = function()
              d.how = "near"
            end,
          },
        }
      )
      yy = yy + rh + px(6)
      if d.how == "near" then
        number("o", "Offset", "near", 1, 100)
      else
        local low, high
        if mode == "rate" then
          low, high = 1, #X.AXIS
        else
          local f = E.F[mode]
          low, high = f and f.low or 0, f and f.high or 127
          if mode == "note" then
            low, high = -24, 24
          end
        end
        local save = fw
        fw = (fw - px(6)) // 2
        local show = function(v)
          return mode == "rate" and E.RATE_NAME[X.AXIS[v]] or tostring(v)
        end
        local top = yy
        number("l", "Range", "low", low, high, show)
        fx = fx + fw + px(6)
        yy = top
        number("h", "", "high", low, high, show)
        fx, fw = x + px(100), save
      end
    end
    D.group(
      x + w - px(92),
      y + h - px(28),
      rh,
      { { id = "dgo", text = "Randomize", w = px(80), on = C.sq_blue, fn = go } }
    )
  end)
end

-- the bars at the top
-- --------------------------------------------------------------------------------------------------------------------------------------------------
local function edit_menu(x, y)
  local s, row, off = sel ~= nil, first_row(), not P
  U.menu({
    {
      "Cut Steps",
      function()
        A.copy_steps()
        A.clear_block()
      end,
      off = not s,
    },
    { "Copy Steps", A.copy_steps, off = not s },
    { "Paste Steps", A.paste_steps, off = not s or not clip_steps },
    { "Repeat Steps", A.repeat_step, off = not s },
    { "-" },
    { "Copy Row", A.copy_row, off = not row },
    {
      "Paste Row",
      function()
        A.paste_row()
      end,
      off = not row or not clip_row,
    },
    {
      "Paste Row Settings",
      function()
        A.paste_row(true)
      end,
      off = not row or not clip_row,
    },
    { "Paste to New Row", A.paste_new, off = off or not clip_row },
    { "Duplicate Row with Next Assignment", A.duplicate, off = not row },
    {
      "Rename Row",
      function()
        A.rename_row(row)
      end,
      off = not row,
    },
    { "Delete Row", A.delete_rows, off = not row },
    { "Delete Unused Rows", A.delete_unused, off = off or #X.unused(P) == 0 },
    { "-" },
    {
      "Sort Rows",
      sub = {
        {
          "By Pitch, Low to High",
          function()
            edit("Sort rows", function(Q)
              X.sort(Q, "up")
            end)
          end,
          off = off,
        },
        {
          "By Pitch, High to Low",
          function()
            edit("Sort rows", function(Q)
              X.sort(Q, "down")
            end)
          end,
          off = off,
        },
        {
          "By Name",
          function()
            edit("Sort rows", function(Q)
              X.sort(Q, "name")
            end)
          end,
          off = off,
        },
      },
    },
    { "-" },
    {
      "Learn (Add)",
      function()
        set_learn("add")
      end,
      on = learn == "add",
      off = off,
    },
    {
      "Learn (Assign)",
      function()
        set_learn("assign")
      end,
      on = learn == "assign",
      off = off,
    },
    { "-" },
    { "Store as Default Pattern Template", A.store_default, off = off },
    { "Revert to Default Pattern Template", A.revert_default },
    {
      "Save Pattern…",
      function()
        save("pattern")
      end,
      off = off,
    },
    {
      "Save Template…",
      function()
        save("template")
      end,
      off = off,
    },
    { "-" },
    what == "plain" and {
      "Convert to Pattern Region…",
      function()
        local no = why_not()
        if no then
          say(no, true, 6)
        else
          convert(tk)
        end
      end,
    } or { "Convert to MIDI Region", to_plain, off = off },
  }, x, y)
end
local function functions_menu(x, y)
  local m, off, row, s = mode_now(), not P, first_row(), sel ~= nil
  local name = X.MODE[m][2]
  local function modes(fn, now_)
    local o = {}
    for _, q in ipairs(E.MODES) do
      o[#o + 1] = {
        q[2],
        function()
          fn(q[1])
        end,
        on = now_ == q[1],
        off = off,
      }
    end
    return o
  end
  U.menu(
    {
      {
        "Transpose +1 Semitone",
        function()
          A.transpose(1)
        end,
        off = off,
      },
      {
        "Transpose -1 Semitone",
        function()
          A.transpose(-1)
        end,
        off = off,
      },
      {
        "Transpose +1 Octave",
        function()
          A.transpose(12)
        end,
        off = off,
      },
      {
        "Transpose -1 Octave",
        function()
          A.transpose(-12)
        end,
        off = off,
      },
      { "-" },
      { "Clear Step", A.clear_block, off = not s },
      {
        "Clear Row",
        function()
          A.clear()
        end,
        off = not row,
      },
      {
        "Clear Pattern",
        function()
          A.clear(nil, true)
        end,
        off = off,
      },
      {
        "Clear " .. name .. " for Row",
        function()
          A.clear(m)
        end,
        off = not row,
      },
      {
        "Clear " .. name .. " for All Rows",
        function()
          A.clear(m, true)
        end,
        off = off,
      },
      { "-" },
      { "Randomize " .. name .. " for Selected Steps", A.dice_steps, off = not s },
      {
        "Randomize " .. name .. " for Selected Rows",
        function()
          A.dice(m)
        end,
        off = not row,
      },
      {
        "Randomize " .. name .. " for Pattern",
        function()
          A.dice(m, true)
        end,
        off = off,
      },
      {
        "Roll Chance and Random Orders Again",
        function()
          edit("Roll again", E.roll)
        end,
        off = off,
      },
      { "-" },
      {
        "Rotate Pattern Left",
        function()
          A.rotate(-1, nil, true)
        end,
        off = off,
      },
      {
        "Rotate Pattern Right",
        function()
          A.rotate(1, nil, true)
        end,
        off = off,
      },
      {
        "Rotate Row Left",
        function()
          A.rotate(-1)
        end,
        off = not row,
      },
      {
        "Rotate Row Right",
        function()
          A.rotate(1)
        end,
        off = not row,
      },
      {
        "Rotate " .. name .. " Values Left",
        function()
          A.rotate(-1, m)
        end,
        off = not row,
      },
      {
        "Rotate " .. name .. " Values Right",
        function()
          A.rotate(1, m)
        end,
        off = not row,
      },
      { "-" },
      { "Pattern Playback Mode", sub = modes(function(q)
        A.play_mode(q)
      end, P and P.mode) },
      { "Row Playback Mode", sub = modes(function(q)
        A.play_mode(q, true)
      end, row and row.mode) },
    },
    x,
    y
  )
end
local function set_tall(v)
  tall = max(26, min(90, floor(v + 0.5)))
  setting("tall", tall)
  U.dirty = true
end
local function view_menu(x, y)
  local v = {}
  for _, q in ipairs({
    { "edit", "Only When Editing Values" },
    { "row", "Always for Selected Row" },
    { "all", "Always for All Rows" },
  }) do
    v[#v + 1] = {
      q[2],
      function()
        values = q[1]
        setting("values", values)
        U.dirty = true
      end,
      on = values == q[1],
    }
  end
  local function c(i)
    return {
      i and D.COLOURS[i] or "By Sound",
      function()
        each("Row colour", nil, function(_, q)
          q.color = i
        end)
      end,
      on = first_row() and first_row().color == i,
    }
  end
  local colours = { c(nil), { "-" } }
  for i = 1, 8 do
    colours[#colours + 1] = c(i)
  end
  U.menu(
    {
      {
        "Pattern Browser",
        function()
          browser = keep("browser", not browser)
        end,
        on = browser,
      },
      {
        "Inspector",
        function()
          inspector = keep("inspector", not inspector)
        end,
        on = inspector,
      },
      { "-" },
      { "Values on Steps", sub = v },
      { "Row Color", sub = colours },
      { "-" },
      {
        "Show Subrows for All Rows",
        function()
          A.unfold(true, true)
        end,
        off = not P,
      },
      {
        "Hide Subrows for All Rows",
        function()
          A.unfold(false, true)
        end,
        off = not P,
      },
      { "-" },
      {
        "Fit Rows to Window",
        function()
          fit = keep("fit", not fit)
        end,
        on = fit,
      },
      {
        "Wide Steps",
        function()
          wide = keep("wide", not wide)
          page = 0
        end,
        on = wide,
      },
      {
        "Follow Playback",
        function()
          follow = keep("follow", not follow)
        end,
        on = follow,
      },
      { "-" },
      {
        "Play Notes While Editing",
        function()
          sound = keep("sound", not sound)
        end,
        on = sound,
      },
      {
        "MIDI In: Step Input",
        function()
          stepin = not stepin
          learn = nil
          U.dirty = true
        end,
        on = stepin,
        off = not P,
      },
    },
    x,
    y
  )
end
function D.bar1()
  local y, h, x = px(7), px(22), px(9)
  U.rect(0, 0, U.w, px(36), C.sq_bar)
  local W = U.w / U.k
  x = D.group(
    x,
    y,
    h,
    {
      { id = "m_edit", text = "Edit", menu = "b_chev", w = px(54), press = edit_menu },
      { id = "m_fn", text = "Functions", menu = "b_chev", w = px(86), press = functions_menu },
      { id = "m_view", text = "View", menu = "b_chev", w = px(56), press = view_menu },
    }
  ) + px(8)
  x = D.group(
    x,
    y,
    h,
    {
      {
        id = "browser",
        pic = "sq_browser",
        w = px(27),
        on = browser and C.sq_blue,
        tip = "Pattern browser",
        fn = function()
          browser = keep("browser", not browser)
        end,
      },
      {
        id = "insp",
        pic = "sq_settings",
        w = px(27),
        on = inspector and C.sq_blue,
        tip = "Inspector",
        fn = function()
          inspector = keep("inspector", not inspector)
        end,
      },
    }
  ) + px(8)
  if W >= 680 then
    x = D.group(
      x,
      y,
      h,
      {
        {
          id = "midiin",
          pic = "sq_midiin",
          w = px(29),
          on = stepin and P and C.sq_red,
          off = not P,
          tip = "Step input: played notes go into the selected step",
          fn = function()
            stepin = not stepin
            learn = nil
          end,
        },
        {
          id = "midiout",
          pic = "sq_midiout",
          w = px(29),
          on = sound and C.sq_green,
          tip = "Play notes while editing",
          fn = function()
            sound = keep("sound", not sound)
          end,
        },
      }
    ) + px(8)
  end
  local mono = P and P.mono
  if W >= 760 then
    x = D.group(
      x,
      y,
      h,
      {
        {
          id = "mono",
          pic = "sq_mono",
          w = px(28),
          on = mono and C.sq_blue,
          off = not P,
          tip = "Mono: one step at a time in a column",
          fn = function()
            edit("Mono mode", function(Q)
              Q.mono = not Q.mono
            end)
          end,
        },
      }
    ) + px(8)
  end
  local ew = min(px(W >= 900 and 115 or 84), (U.w - x - px(22 + 9 + (W >= 620 and 80 or 40))) // 2)
  local ex = ew < px(44) and x
    or D.group(
      x,
      y,
      h,
      {
        {
          id = "e_on",
          text = "On/Off",
          w = ew,
          on = only_on and C.sq_blue,
          fn = function()
            set_mode("on")
          end,
          tip = "Click steps on and off",
        },
        {
          id = "e_other",
          text = other == "vel" and (ew >= px(110) and "Velocity / Value" or "Velocity")
            or X.MODE[other][2],
          w = ew,
          on = not only_on and C.sq_blue,
          fn = function()
            set_mode(other)
          end,
          tip = "Edit mode of all rows",
        },
        {
          id = "e_pick",
          pic = "updown",
          w = px(22),
          press = function(mx, my)
            local m = {}
            for i = 2, #X.MODES do
              local q = X.MODES[i]
              m[#m + 1] = {
                q[1] == "vel" and "Velocity / Value" or q[2],
                function()
                  set_mode(q[1])
                end,
                on = not only_on and other == q[1],
              }
            end
            U.menu(m, mx, my)
          end,
          tip = "Edit mode",
        },
      }
    )
  -- the right side, from the right
  local rx = U.w - px(9)
  local function right(w, need, parts)
    if rx - w < ex + px(8) or W < need then
      return false
    end
    D.group(rx - w, y, h, parts)
    rx = rx - w
    return true
  end
  if
    right(
      px(52),
      960,
      {
        {
          id = "narrow",
          pic = "sq_narrow",
          w = px(24),
          on = not wide and D.LIT,
          tip = "All steps",
          fn = function()
            wide = keep("wide", false)
            page = 0
          end,
        },
        {
          id = "wide",
          pic = "sq_wide",
          w = px(28),
          on = wide and D.LIT,
          tip = "Wide steps",
          fn = function()
            wide = keep("wide", true)
            page = 0
          end,
        },
      }
    )
  then
    U.icon("sq_broad", rx - px(20), y, px(16), h, 0.8)
    rx = rx - px(28)
    local sw = px(44)
    local sx = rx - sw
    local a = U.hit("tall", sx - px(4), y, sw + px(8), h, "Height of the rows")
    if a.held then
      if fit then
        fit = keep("fit", false)
      end
      set_tall(26 + (M.x - sx) * 64 / sw)
    end
    local v = floor(((G.rh or px(tall)) / U.k - 26) * sw / 64 + 0.5)
    v = max(0, min(sw, v))
    local my = y + h // 2
    U.box(sx, my - px(1.5), sw, px(3), px(1.5), C.sq_btn2)
    U.box(sx, my - px(1.5), v, px(3), px(1.5), C.sq_blue)
    U.box(sx + v - px(5), my - px(5), px(10), px(10), px(5), { 214, 214, 214 })
    U.icon("sq_tall", sx - px(18), y, px(9), h, 0.8)
    rx = sx - px(26)
  end
  if
    right(
      px(28),
      860,
      {
        {
          id = "fit",
          pic = "sq_fit",
          w = px(28),
          on = fit and C.sq_blue,
          tip = "Fit the rows to the window",
          fn = function()
            if fit then
              set_tall((G.rh or px(41)) / U.k)
            end
            fit = keep("fit", not fit)
          end,
        },
      }
    )
  then
    rx = rx - px(8)
  end
  if
    right(
      px(28),
      0,
      {
        {
          id = "preview",
          pic = "i_speaker",
          w = px(28),
          on = preview and C.sq_blue,
          off = not P,
          tip = "Play only this pattern",
          fn = toggle_preview,
        },
      }
    )
  then
    rx = rx - px(8)
  end
  right(
    px(32),
    620,
    {
      {
        id = "live",
        pic = "sq_live",
        w = px(32),
        on = record and C.sq_red,
        off = not P,
        tip = "Live record: notes you play while the project runs go into the pattern",
        fn = function()
          record = not record and true or nil
          flush()
          if record and not playing() then
            say("Start playback and play: the notes go into the pattern.", false, 6)
          end
        end,
      },
    }
  )
end
function D.bar2()
  local y0, x0 = px(36), G.x
  U.rect(x0, y0, U.w - x0, px(36), C.sq_bar)
  U.rect(x0, y0 + px(36), U.w - x0, 1, C.sq_line)
  if not P then
    return
  end
  local V = now()
  local y, h, r_ = y0 + px(7), px(21), x0 + G.hw - px(10)
  local m = mode_now()
  G.btn = C.sq_btn
  local lamp = learn == "add" and C.sq_red or learn == "assign" and C.sq_amber
  D.group(
    x0 + px(8),
    y,
    h,
    {
      learn and {
        id = "add",
        text = "Learn",
        w = px(40),
        on = lamp,
        fn = function()
          set_learn(learn)
        end,
        tip = "Learn is on. Click to end it",
      } or {
        id = "add",
        pic = "b_plus",
        menu = "b_chev",
        w = px(38),
        press = add_menu,
        tip = "Add a row",
      },
    }
  )
  local function every(Q)
    return Q.rows
  end
  if G.hw >= px(200) then
    D.group(
      r_ - px(18),
      y,
      h,
      {
        {
          id = "p_x",
          pic = "sq_clear",
          w = px(18),
          tip = "Clear " .. X.MODE[m][2] .. " of all rows",
          fn = function()
            A.clear(m, true)
          end,
        },
      },
      C.sq_btn2
    )
    D.group(
      r_ - px(41),
      y,
      h,
      {
        {
          id = "p_dice",
          pic = "sq_dice",
          w = px(18),
          tip = "Randomize all rows. Right-click: settings",
          fn = function()
            A.dice(m, true)
          end,
          right = function(a, b)
            if m ~= "loop" then
              D.dice_popup(m, a, b, function()
                A.dice(m, true)
              end)
            end
          end,
        },
      },
      C.sq_btn2
    )
    D.nudge("p_n", r_ - px(82), y, px(36), h, m, every, X.MODE[m][2] .. " of all rows")
  end
  if G.hw >= px(280) then
    D.group(
      r_ - px(123),
      y,
      h,
      {
        {
          id = "p_l",
          pic = "sq_left",
          w = px(18),
          tip = "Rotate the pattern to the left",
          fn = function()
            A.rotate(-1, nil, true)
          end,
        },
        {
          id = "p_r",
          pic = "sq_right",
          w = px(18),
          tip = "Rotate the pattern to the right",
          fn = function()
            A.rotate(1, nil, true)
          end,
        },
      }
    )
    D.pop("p_mode", r_ - px(165), y, px(38), h, { "sq_" .. V.mode }, function(a, b)
      U.menu(
        mode_menu(V.mode, function(q)
          A.play_mode(q)
        end),
        a,
        b
      )
    end, "Playback mode: " .. E.MODE_NAME[V.mode])
    D.pop("p_rate", r_ - px(219), y, px(50), h, E.RATE_NAME[V.rate], function(a, b)
      U.menu(
        rate_menu(V.rate, function(q)
          edit("Step rate", function(Q)
            Q.rate = q
          end)
        end),
        a,
        b
      )
    end, "Step rate")
  end
  -- name of the region
  local gx, gr = x0 + G.hw + px(8), U.w - px(9)
  local sw = px(96)
  D.pop("p_len", gr - sw, y, sw, h, V.len .. (V.len == 1 and " Step" or " Steps"), function(a, b)
    U.menu(length_menu(), a, b)
  end, "Pattern length")
  gr = gr - sw - px(10)
  -- a region without a name
  local name = alive(tk, "MediaItem_Take*") and r.GetTakeName(tk) or ""
  if name == "" and alive(track, "MediaTrack*") then
    name = select(2, r.GetTrackName(track))
  end
  if name == "" then
    name = "Pattern"
  end
  local nw = min(px(170), max(px(70), U.width(name, 12) + px(20)), gr - gx)
  if nw > px(40) then
    U.box(gx, y, nw, h, px(4), C.sq_field)
    local a = U.hit("name", gx, y, nw, h, "Double-click to rename the region")
    if not U.typing("name", gx + px(8), y, nw - px(16), h, 12, C.sq_text) then
      U.text(name, gx + px(8), y, nw - px(14), h, 12, U.track_ink(G.colour))
    end
    if a.double then
      type_in("name", name, function(s)
        s = X.clean(s)
        local no = why_not()
        if no then
          say(no, true, 6)
        elseif s and s ~= name then
          U.change("Rename region", function()
            r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", s, true)
          end, 4)
        end
      end)
    end
  end
  -- pages
  if G.pages > 1 then
    local pw, gap = px(88), px(10)
    local room = gr - gx - nw - px(20)
    pw = min(pw, (room + gap) // G.pages - gap)
    local ox = gx + nw + px(10) + max(0, (room - G.pages * (pw + gap) + gap) // 2)
    if pw >= px(14) then
      for p = 0, G.pages - 1 do
        local bx = ox + p * (pw + gap)
        local a = U.hit(
          "page" .. p,
          bx,
          y,
          pw,
          h,
          "Steps " .. p * G.shown + 1 .. " to " .. min(V.len, (p + 1) * G.shown)
        )
        local on = p == page
        U.rect(bx, y, pw, h, on and { 150, 150, 150 } or C.sq_btn2)
        U.rect(bx + 1, y + 1, pw - 2, h - 2, { 0, 0, 0 }, on and 1 or 0.8)
        local n = min(#V.rows, 10)
        for k = 1, n do
          local q = V.rows[floor((k - 1) * #V.rows / n) + 1]
          local c = ink(q).on
          for i = 1, G.shown do
            local s = q.steps[p * G.shown + i]
            if s and s.on and p * G.shown + i <= V.len then
              local sx = bx + px(3) + floor((i - 1) * (pw - px(6)) / G.shown)
              U.rect(
                sx,
                y + px(2) + floor((k - 1) * (h - px(4)) / n),
                max(1, floor((pw - px(6)) / G.shown) - 1),
                max(1, floor((h - px(4)) / n) - 1),
                c,
                on and 1 or 0.55
              )
            end
          end
        end
        if a.press then
          page = p
          U.dirty = true
        end
        if a.right then
          page = p
          local a1, b1 = p * G.shown + 1, min(V.len, (p + 1) * G.shown)
          U.menu({
            {
              "Cut Page",
              function()
                clip_page = X.cut_steps(P, 1, #P.rows, a1, b1)
                edit("Cut page", function(Q)
                  X.clear_steps(Q, 1, #Q.rows, a1, b1)
                end)
              end,
            },
            {
              "Copy Page",
              function()
                clip_page = X.cut_steps(P, 1, #P.rows, a1, b1)
              end,
            },
            {
              "Paste Page",
              function()
                edit("Paste page", function(Q)
                  X.paste_steps(Q, clip_page, 1, a1)
                end)
              end,
              off = not clip_page,
            },
            {
              "Clear Page",
              function()
                edit("Clear page", function(Q)
                  X.clear_steps(Q, 1, #Q.rows, a1, b1)
                end)
              end,
            },
          })
        end
      end
    end
  end
end

-- sizes and lines
-- ---------------------------------------------------------------------------------------------------------------------------------------------------
-- a line: one row of the pattern or one of its subrows. {k = number of the row, mode, sub = number
-- of the subrow or nil}
local function lines_of(V)
  local l, m = {}, mode_now()
  for k, row in ipairs(V.rows) do
    l[#l + 1] = { k = k, mode = X.fits(row, m) and m or "on" }
    for n, q in ipairs(subs(row) or {}) do
      l[#l + 1] = { k = k, mode = q, sub = n }
    end
  end
  return l
end
D.TOOLS = { [0] = 0, 24, 47, 88 } -- their widths with the space in front, at 100 %
-- a row with its own step rate or playback mode says so beside its name, when it is too low for the fields
function D.tag_width(row)
  if G.two and G.hw >= px(300) or not row.rate and not row.mode then
    return 0
  end
  return (row.rate and U.width(E.RATE_NAME[row.rate], 10) or 0) + (row.mode and px(16) or 0) + px(6)
end
-- "Hi-H…osed": the end of a name often makes the difference
function D.squeeze(s, size, w)
  if U.width(s, size) <= w or not utf8.len(s) then
    return s
  end
  local key = size .. "/" .. w .. "/" .. s
  D.short = D.short or {}
  if D.short[key] then
    return D.short[key]
  end
  local n = utf8.len(s)
  for keep_ = n - 1, 3, -1 do
    local a = (keep_ + 1) // 2
    local t = s:sub(1, utf8.offset(s, a + 1) - 1):gsub(" +$", "")
      .. "…"
      .. s:sub(utf8.offset(s, a - keep_)):gsub("^ +", "")
    if U.width(t, size) <= w then
      D.short[key] = t
      return t
    end
  end
  return s
end
local function layout()
  local V = now()
  G.top = px(73)
  G.x = 0
  if browser then
    G.bw = min(px(216), U.w // 3)
    G.x = G.x + G.bw
  end
  if inspector then
    G.iw = min(px(252), max(px(200), (U.w - G.x) // 2))
    G.ix = G.x
    G.x = G.x + G.iw
  end
  local w = U.w - G.x
  G.hw = w >= px(880) and px(311) or w >= px(640) and px(236) or w >= px(400) and px(186) or px(128)
  G.colour = track and alive(track, "MediaTrack*") and { r.ColorFromNative(r.GetTrackColor(track)) }
    or { 150, 150, 150 }
  if G.colour[1] + G.colour[2] + G.colour[3] == 0 then
    G.colour = { 150, 150, 150 }
  end
  if not V then
    return
  end
  if state ~= "ok" then
    G.top = G.top + px(34)
  end
  -- muted, or another row is solo
  G.quiet = {}
  for i, heard in ipairs(E.audible(V)) do
    G.quiet[V.rows[i].id] = not heard
  end
  G.lines = lines_of(V)
  G.h = U.h - G.top
  local n = max(1, #G.lines)
  G.rh = fit and max(px(26), min(px(90), G.h // n)) or px(tall)
  G.two = G.rh >= px(56) and G.hw >= px(236)
  -- the buttons of a row give way to names: first down and up, then the dice, then the x
  G.tools = G.hw >= px(230) and 3 or 0
  if G.tools > 0 and not G.two then
    local need = 0
    for _, row in ipairs(V.rows) do
      need = max(need, min(px(110), U.width(X.name(V, row, note_name), 12)) + D.tag_width(row))
    end
    while G.tools > 0 and G.hw - px(10) - px(D.TOOLS[G.tools]) - px(91 + 16) < need do
      G.tools = G.tools - 1
    end
  end
  G.over = max(0, n * G.rh - G.h)
  scroll = max(0, min(G.over, scroll))
  if G.over > 0 then
    scroll = min(G.over, (scroll + G.rh // 2) // G.rh * G.rh)
  end
  -- steps: all of them, or pages
  G.four = V.rate % 3 ~= 0 and V.rate % 5 == 0 and 3 or 4 -- triplets in threes
  G.gx = G.x + G.hw + px(8)
  G.gw = U.w - G.gx - px(G.over > 0 and 14 or 8)
  local least = wide and px(52) or px(17)
  local many = wide and G.four * 4 or 64
  while many > G.four and many * least > G.gw do
    many = many > 2 * G.four * 4 and many - G.four * 4 or many - G.four
  end
  G.shown = V.len <= many and V.len or many
  G.pages = (V.len + G.shown - 1) // G.shown
  page = max(0, min(G.pages - 1, page))
  G.i0 = page * G.shown
  local groups = (G.shown - 1) // G.four
  G.gap = px(G.gw / G.shown > px(24) and 4 or 3)
  G.step = (G.gw - groups * G.gap) / G.shown
end
-- of step i
local function left_of(i)
  local n = i - G.i0 - 1
  return G.gx + floor(n * G.step + 0.5) + (n // G.four) * G.gap
end
local function width_of(a, b)
  return left_of(b)
    + floor((b - G.i0) * G.step + 0.5)
    - floor((b - G.i0 - 1) * G.step + 0.5)
    - left_of(a)
    - max(1, px(1))
end
local function step_under(x)
  local best = G.i0 + 1
  for i = G.i0 + 1, min(G.i0 + G.shown, now().len) do
    if x >= left_of(i) then
      best = i
    end
  end
  return best
end
local function line_under(y)
  return max(1, min(#G.lines, (y - G.top + scroll) // G.rh + 1))
end
local function reveal()
  if not sel or not sel.show or not G.lines then
    return
  end
  sel.show = nil
  for n, l in ipairs(G.lines) do
    if l.k == sel.r2 and not l.sub then
      local y = (n - 1) * G.rh
      if y < scroll then
        scroll = y
      elseif y + G.rh > scroll + G.h then
        scroll = min(G.over, -(-(y + G.rh - G.h) // G.rh) * G.rh)
      end
      break
    end
  end
  page = max(0, min(G.pages - 1, (sel.i2 - 1) // G.shown))
  G.i0 = page * G.shown
end

-- the grid
-- ---------------------------------------------------------------------------------------------------------------------------------------------------------------
local lamps = {} -- [row id] = {first, last} step that sounds now
local function fraction(row, mode, v)
  local a, b = X.range(row, mode)
  if a == b then
    return 0
  end
  return max(0, min(1, (v - a) / (b - a)))
end
local function numbers(row)
  return values == "all" or values == "row" and chosen[row.id]
end
-- one step, or a long one from a to b
local function draw_step(V, row, mode, a, b, x, y, w, h, c, dead)
  local s = row.steps[a]
  local on, skip = s and s.on, s and s.skip
  local R = px(w < px(24) and 2 or 3)
  local lamp = lamps[row.id]
  lamp = lamp and lamp[1] <= b and lamp[2] >= a and not dead
  U.box(x, y, w, h, R, { 0, 0, 0 }, DARK and 0.75 or 0.6)
  x, y, w, h = x + 1, y + 1, w - 2, h - 2
  if dead then
    U.box(x, y, w, h, R, on and mix(C.sq_out, c.on, 0.28) or C.sq_out)
    return
  end
  local full, half, line, number =
    on and c.on or c.off,
    on and c.half or c.off,
    on and c.line or c.off_line,
    on and WHITE or c.number
  if G.quiet[row.id] then
    full, half, line =
      mix(full, C.sq_out, 0.55), mix(half, C.sq_out, 0.55), mix(line, C.sq_out, 0.5)
  end
  if lamp then
    full, half = mix(full, WHITE, on and 0.22 or 0.05), mix(half, WHITE, on and 0.22 or 0.05)
  end
  if skip then
    full, half, line =
      mix(full, C.sq_out, 0.75), mix(half, C.sq_out, 0.75), mix(line, C.sq_out, 0.6)
  end
  if X.SWITCH[mode] or mode == "loop" then
    U.box(x, y, w, h, R, full)
    if mode == "tie" then
      for i = a, b - 1 do
        U.icon("sq_tied", left_of(i + 1) - px(6), y, px(12), h, on and 0.75 or 0.3)
      end
      if b < V.len and w >= px(14) then
        U.icon("sq_tie", x + w - px(9), y, px(7), h, on and 0.55 or 0.2)
      end
    elseif mode == "skip" and skip then
      U.icon("b_close", x, y, w, h, 0.7)
    end
  else
    local v = X.get(V, row, mode, a)
    local f = fraction(row, mode, v)
    local lw = max(1, px(2))
    if mode == "off" then
      U.box(x, y, w, h, R, full)
      local ly = y + floor((h - lw) * (1 - f) + 0.5)
      U.rect(x + 1, max(y + 1, min(y + h - lw - 1, ly)), w - 2, lw, line)
    elseif mode == "chance" then
      U.box(x, y, w, h, R, half)
      if v >= 100 then
        U.box(x, y, w, h, R, full)
      elseif v > 0 then
        local k = (v / 100) ^ 0.5
        local bw, bh = floor(w * k / 2) * 2 - w % 2, floor(h * k / 2) * 2 - h % 2
        U.rect(
          x + (w - bw) // 2,
          y + (h - bh) // 2,
          max(1, bw),
          max(1, bh),
          on and full or c.off_on
        )
      end
    else
      if mode == "rep" and v == 1 then
        f = 1
      end
      U.box(x, y, w, h, R, half)
      local t = max(lw, floor((h - 1) * f + 0.5))
      if t >= h - R then
        U.box(x, y, w, h, R, on and full or c.off_on)
      else
        U.box(x, y + h - t, w, t, R, on and full or c.off_on, 1, "bottom")
      end
      -- repetitions: stripes below the velocity
      local many = mode == "vel" and row.kind == "note" and X.get(V, row, "rep", a) or 1
      if many > 1 and w >= 3 * many and t > lw + px(2) then
        for q = 1, many - 1 do
          U.rect(
            x + floor(w * q / many),
            y + h - t + lw,
            max(1, px(1)),
            t - lw - 1,
            { 0, 0, 0 },
            0.3
          )
        end
      end
      if mode ~= "rep" then
        U.rect(x + 1, max(y + 1, y + h - t), w - 2, lw, line)
      end
      if mode == "rep" and v > 1 and w >= 2 * v then
        for q = 1, v - 1 do
          U.rect(x + floor(w * q / v), y, max(1, px(1)), h, { 0, 0, 0 }, 0.75)
        end
      elseif mode == "rep" and v == 1 and w >= px(14) then
        for q = -1, 1 do
          U.rect(
            x + w // 2 - max(1, px(1)) // 2,
            y + h // 2 + q * px(6) - px(2),
            max(1, px(1.5)),
            px(4),
            line
          )
        end
      end
    end
    if (numbers(row) or bubble and bubble.row == row.id) and w >= px(20) and h >= px(18) then
      local t = X.show(V, row, mode, a)
      local size = 10
      if U.width(t .. X.unit(mode), size) <= w - px(6) then
        t = t .. X.unit(mode)
      end
      if U.width(t, size) > w - px(4) then
        size = 8
      end
      if U.width(t, size) <= w - px(2) then
        local th = px(14)
        U.text(
          t,
          x + (size == 8 and px(2) or px(4)),
          y + (h < px(30) and (h - th) // 2 or h - th - px(1)),
          w,
          th,
          size,
          number
        )
      end
    end
  end
  if lamp then
    local f = on and c.frame or mix(C.sq_out, c.frame, 0.7)
    local t = max(1, px(2))
    U.rect(x, y, w, t, f)
    U.rect(x, y + h - t, w, t, f)
    U.rect(x, y, t, h, f)
    U.rect(x + w - t, y, t, h, f)
  end
end
local function outline(x, y, w, h, c, t)
  U.rect(x, y, w, t, c)
  U.rect(x, y + h - t, w, t, c)
  U.rect(x, y + t, t, h - 2 * t, c)
  U.rect(x + w - t, y + t, t, h - 2 * t, c)
end
function D.grid_line(V, l, y)
  local row, h = V.rows[l.k], G.rh
  local c = ink(row)
  local on = chosen[row.id]
  local x0 = G.x + G.hw
  U.rect(x0, y, U.w - x0, h, on and C.sq_grid_on or C.sq_grid)
  U.rect(x0, y, 1, h, { 0, 0, 0 }, 0.6)
  local cy, ch = y + px(h >= px(36) and 3 or 2), h - px(h >= px(36) and 7 or 4)
  local i, last = G.i0 + 1, min(G.i0 + G.shown, V.len)
  local fa, fb = E.first(row), E.last(V, row)
  while i <= last do
    local a, b = X.group(V, row, i)
    local x = left_of(max(a, G.i0 + 1))
    local w = width_of(max(a, G.i0 + 1), min(b, last))
    draw_step(V, row, l.mode, a, b, x, cy, w, ch, c, i < fa or i > fb)
    i = b + 1
  end
  U.rect(x0, y + h - 1, U.w - x0, 1, { 0, 0, 0 }, 0.35)
  if l.mode == "loop" and fb > G.i0 and fa <= last then
    local a, b = max(fa, G.i0 + 1), min(fb, last)
    local x = left_of(a)
    local t = max(1, px(2))
    local w = width_of(a, b)
    U.rect(x - t, cy - t, w + 2 * t, t, c.line)
    U.rect(x - t, cy + ch, w + 2 * t, t, c.line)
    if a == fa then
      U.rect(x - px(3), cy - t, px(3), ch + 2 * t, c.line)
    end
    if b == fb then
      U.rect(x + w, cy - t, px(3), ch + 2 * t, c.line)
    end
  end
  if sel and not l.sub then
    local r1, r2, i1, i2 = block()
    if l.k >= r1 and l.k <= r2 then
      i = max(i1, G.i0 + 1)
      while i <= min(i2, last) do
        local a, b = X.group(V, row, i)
        local s, e = max(a, G.i0 + 1), min(b, last)
        outline(left_of(s), cy, width_of(s, e), ch, { 244, 244, 244 }, max(1, px(1)))
        i = b + 1
      end
    end
  end
end
-- strokes: what the mouse does while it is down. S.move() works on work.Q, always from the pattern
-- as it was at the beginning
local function other_rows_off(Q, row, i)
  if Q.mono then
    for _, q in ipairs(Q.rows) do
      if q ~= row and q.kind == "note" then
        E.put(q, i, "on", false)
      end
    end
  end
end
local function set_all(Q, l, a, b, fn)
  for i = min(a, b), max(a, b) do
    fn(Q.rows[l.k], i)
  end
end
local function start_stroke(n, i)
  local l = G.lines[n]
  local row = P.rows[l.k]
  local first = X.group(P, row, i)
  local mode = l.mode
  U.keep = true
  if M.shift and not M.ctrl then
    if not sel then
      sel = { r1 = l.k, i1 = i }
    end
    sel.r2, sel.i2 = l.k, i
    S = { select = true }
    chosen = {}
    local a, b = block()
    for k = a, b do
      chosen[P.rows[k].id] = true
    end
    return
  end
  local many = false
  if sel then
    local a, b, c, d = block()
    many = (a ~= b or c ~= d) and l.k >= a and l.k <= b and i >= c and i <= d
  end
  if not many then
    sel = { r1 = l.k, r2 = l.k, i1 = i, i2 = i }
    choose(row)
  end
  if not ready() then
    return
  end
  -- over the steps that the mouse passes, also in other rows of the same mode
  local function paint(name, fn)
    if not begin(name) then
      return
    end
    local was = i
    fn(work.Q, l, i, i)
    S = {
      move = function(m, k)
        local q = G.lines[m]
        if q.mode ~= mode and mode ~= "loop" then
          return
        end
        if q.k ~= l.k or q.sub ~= l.sub then
          l, was = q, k
        end
        fn(work.Q, l, was, k)
        was = k
      end,
    }
  end
  -- a ramp from the first step to the one under the mouse
  if M.ctrl and M.alt and not X.SWITCH[mode] and mode ~= "loop" then
    if not begin("Ramp of " .. X.MODE[mode][2]:lower()) then
      return
    end
    local quiet = M.shift
    local low, high = X.range(row, mode)
    local function value()
      local y = G.top - scroll + (n - 1) * G.rh
      return low + (high - low) * max(0, min(1, (y + G.rh - px(4) - M.y) / max(1, G.rh - px(8))))
    end
    local from = value()
    S = {
      move = function(_, k)
        work.Q = E.copy(work.from)
        local q = work.Q.rows[l.k]
        local to = value()
        local a, b = i, k
        for s = min(a, b), max(a, b) do
          X.set(work.Q, q, mode, s, a == b and to or from + (to - from) * (s - a) / (b - a))
          if not quiet then
            E.put(q, s, "on", true)
          end
        end
        bubble = { row = row.id, n = n, i = k, text = X.show(work.Q, q, mode, k) .. X.unit(mode) }
      end,
    }
  elseif M.alt then
    paint("Delete steps", function(Q, l, a, b)
      set_all(Q, l, a, b, function(q, s)
        local x, y = X.group(work.from, work.from.rows[l.k], s)
        for k = x, y do
          q.steps[k] = nil
        end
      end)
    end)
  -- from the first step to the one under the mouse; back again makes it shorter
  elseif M.ctrl or mode == "tie" then
    if not begin("Tie steps") then
      return
    end
    local a, b = X.group(P, row, i)
    local moved = false
    S = {
      move = function(_, k)
        if k ~= i then
          moved = true
        end
        if not moved then
          return
        end
        work.Q = E.copy(work.from)
        local q = work.Q.rows[l.k]
        k = max(a, min(E.last(P, row), k))
        for s = a, max(b, k) - (max(b, k) == b and 0 or 1) do
          if s < k then
            E.put(q, s, "tie", true)
          elseif s < b or s == k then
            E.put(q, s, "tie", false)
          end
        end
        if M.ctrl or k > a then
          E.put(q, a, "on", true)
        end
      end,
      stop = function()
        if not moved then
          local q = work.Q.rows[l.k]
          if i < b then
            E.put(q, i, "tie", false)
          elseif a == b and i < P.len and mode == "tie" then
            E.put(q, i, "tie", true)
          elseif a < b then
            E.put(q, b - 1, "tie", false)
          end
        end
      end,
    }
  elseif mode == "loop" then
    if not begin("Loop of the row") then
      return
    end
    local at_end = math.abs(i - E.first(row)) >= math.abs(i - E.last(P, row))
    local touched = {}
    local function put(m, k)
      touched[G.lines[m].k] = true
      for t in pairs(touched) do
        local q = work.Q.rows[t]
        local from = work.from.rows[t]
        q.a, q.b = from.a, from.b
        if at_end then
          X.loop(work.Q, q, min(k, E.first(q)), k)
        else
          X.loop(work.Q, q, k, max(k, E.last(work.Q, q)))
        end
      end
    end
    put(n, i)
    S = { move = put }
  elseif X.SWITCH[mode] then
    local on = not E.get(row, first, mode)
    local many_ = many and mode == "on"
    if many_ then
      A.toggle_steps()
      return
    end
    paint(
      mode == "on" and (on and "Add steps" or "Remove steps") or "Skip steps",
      function(Q, l, a, b)
        set_all(Q, l, a, b, function(q, s)
          local x = X.group(work.from, work.from.rows[l.k], s)
          E.put(q, x, mode, on)
          if on and mode == "on" then
            other_rows_off(Q, q, x)
          end
        end)
      end
    )
    if on and mode == "on" then
      hear(row, first)
    end
  else -- a value: up and down, all selected steps together
    if not begin(X.title(row, mode)) then
      return
    end
    local low, high = X.range(row, mode)
    local unit = max(px(1), (high - low > 90 and px(1.4) or px(110) / (high - low)))
    local r1, r2, i1, i2 = block()
    if not many then
      i1, i2 = first, first
    end
    local last_v
    S = {
      move = function(m, k, dy)
        if not M.moved then
          return
        end
        work.Q = E.copy(work.from)
        local by = floor(-dy / unit + 0.5)
        for t = r1, r2 do
          local q = work.Q.rows[t]
          if X.fits(q, mode) then
            for s = i1, i2 do
              if s == X.group(P, P.rows[t], s) then
                X.set(work.Q, q, mode, s, X.get(work.from, work.from.rows[t], mode, s) + by)
                E.put(q, s, "on", true)
                other_rows_off(work.Q, q, s)
              end
            end
          end
        end
        last_v = X.get(work.Q, work.Q.rows[l.k], mode, first)
        bubble = {
          row = row.id,
          n = n,
          i = first,
          text = X.show(work.Q, work.Q.rows[l.k], mode, first) .. X.unit(mode),
        }
      end,
      stop = function()
        if last_v then
          S.after = function()
            hear(select(2, X.find(P, row.id)), first)
          end
        end
      end,
    }
  end
end
local function type_value(l, i) -- a double-click: the value is typed
  local row = P.rows[l.k]
  local mode = l.mode
  i = X.group(P, row, i)
  local id = row.id
  local typed = false
  type_in("cell", X.show(P, row, mode, i), function(s)
    -- the click beside it that ends a look: an empty step stays empty
    if not typed then
      return
    end
    local v
    if mode == "rate" then
      for k, t in ipairs(X.AXIS) do
        if E.RATE_NAME[t]:gsub("/", ""):lower() == s:gsub("/", ""):lower() then
          v = k
        end
      end
    elseif mode == "note" then
      local n, a, o = s:match("^%s*([A-Ga-g])([#b]?)(%-?%d+)%s*$")
      if n then
        local oct = r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("midioctoffs", 1) or 1
        v = ({ C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11 })[n:upper()]
          + (a == "#" and 1 or a == "b" and -1 or 0)
          + (tonumber(o) + 2 - oct) * 12
          - row.num
          - 12 * E.get(row, i, "oct")
      else
        v = tonumber(s)
      end
    else
      v = tonumber((s:gsub("%%", ""):gsub(",", ".")))
    end
    if v then
      edit(X.title(row, mode), function(Q)
        local _, q = X.find(Q, id)
        if q then
          X.set(Q, q, mode, i, v)
          E.put(q, i, "on", true)
        end
      end)
    end
  end, function()
    typed = true
  end)
  U.edit.row, U.edit.step, U.edit.mode = id, i, mode
end
local function step_menu(l, i)
  local row = P.rows[l.k]
  local s = false
  if sel then
    local a, b, c, d = block()
    s = l.k >= a and l.k <= b and i >= c and i <= d
  end
  if not s then
    sel = { r1 = l.k, r2 = l.k, i1 = i, i2 = i }
    choose(row)
  end
  local on, cond, cl = E.get(row, i, "on"), {}, {}
  for _, q in ipairs(E.CONDITIONS) do
    cond[#cond + 1] = {
      q[2],
      function()
        steps("Condition", function(_, w, k)
          E.put(w, k, "cond", q[1] ~= "always" and q[1] or nil)
        end)
      end,
      on = (E.get(row, i, "cond") or "always") == q[1],
    }
  end
  for _, m in ipairs(X.MODES) do
    if m[1] ~= "loop" and X.fits(row, m[1]) then
      cl[#cl + 1] = {
        "Clear " .. X.title(row, m[1]),
        function()
          steps("Clear " .. X.title(row, m[1]):lower(), function(_, w, k)
            E.put(w, k, X.field(w, m[1]), nil)
          end)
        end,
      }
    end
  end
  U.menu({
    { on and "Turn Off" or "Turn On", A.toggle_steps },
    { "-" },
    {
      "Cut",
      function()
        A.copy_steps()
        A.clear_block()
      end,
    },
    { "Copy", A.copy_steps },
    { "Paste", A.paste_steps, off = not clip_steps },
    { "Repeat", A.repeat_step },
    { "Clear Step", A.clear_block },
    { "-" },
    { "Clear Value", sub = cl },
    { "Condition", sub = cond },
    { "Randomize " .. X.MODE[l.mode][2], A.dice_steps },
    { "-" },
    {
      "Transpose +1 Semitone",
      function()
        A.transpose_steps(1)
      end,
      off = row.kind ~= "note",
    },
    {
      "Transpose -1 Semitone",
      function()
        A.transpose_steps(-1)
      end,
      off = row.kind ~= "note",
    },
    {
      "Transpose +1 Octave",
      function()
        A.transpose_steps(12)
      end,
      off = row.kind ~= "note",
    },
    {
      "Transpose -1 Octave",
      function()
        A.transpose_steps(-12)
      end,
      off = row.kind ~= "note",
    },
  })
end

-- the headers of the rows
-- -------------------------------------------------------------------------------------------------------------------------------------------------------
local function row_menu(k)
  local row = P.rows[k]
  if not chosen[row.id] then
    choose(row)
  end
  local lp, ch = {}, {}
  for i = 1, 8 do
    lp[i] = {
      D.COLOURS[i],
      function()
        each("Row colour", nil, function(_, q)
          q.color = i
        end)
      end,
      on = row.color == i,
    }
  end
  table.insert(lp, 1, {
    "By Sound",
    function()
      each("Row colour", nil, function(_, q)
        q.color = nil
      end)
    end,
    on = not row.color,
  })
  table.insert(lp, 2, { "-" })
  ch[1] = {
    "As the Pattern",
    function()
      each("MIDI channel", nil, function(_, q)
        q.ch = nil
      end)
    end,
    on = not row.ch,
  }
  for i = 1, 16 do
    ch[#ch + 1] = {
      "Channel " .. i,
      function()
        each("MIDI channel", nil, function(_, q)
          q.ch = i
        end)
      end,
      on = row.ch == i,
    }
  end
  U.menu({
    {
      "Rename",
      function()
        A.rename_row(row)
      end,
    },
    {
      "Assignment",
      sub = assign_menu(function(kind, n, mel)
        assign(row.id, kind, n, mel)
      end, row),
    },
    { "Row Color", sub = lp },
    { "-" },
    {
      "Mute",
      function()
        A.switch("mute")
      end,
      on = row.mute,
    },
    {
      "Solo",
      function()
        A.switch("solo")
      end,
      on = row.solo,
    },
    { "-" },
    { "Copy Row", A.copy_row },
    {
      "Paste Row",
      function()
        A.paste_row()
      end,
      off = not clip_row,
    },
    {
      "Paste Row Settings",
      function()
        A.paste_row(true)
      end,
      off = not clip_row,
    },
    { "Paste to New Row", A.paste_new, off = not clip_row },
    { "Duplicate Row with Next Assignment", A.duplicate },
    {
      "Move Up",
      function()
        edit("Move row", function(Q)
          X.move(Q, k, k - 1)
        end)
      end,
      off = k == 1,
    },
    {
      "Move Down",
      function()
        edit("Move row", function(Q)
          X.move(Q, k, k + 1)
        end)
      end,
      off = k == #P.rows,
    },
    {
      "Clear Row",
      function()
        A.clear()
      end,
    },
    { "Delete Row", A.delete_rows },
    { "-" },
    {
      "Step Rate",
      sub = rate_menu(row.rate, function(q)
        each("Step rate", nil, function(_, w)
          w.rate = q
        end)
      end, "As the Pattern"),
    },
    {
      "Playback Mode",
      sub = mode_menu(row.mode, function(q)
        each("Playback mode", nil, function(_, w)
          w.mode = q
        end)
      end, "As the Pattern"),
    },
    { "MIDI Channel", sub = ch },
  })
end
D.row_menu = row_menu
function D.header(V, l, y)
  local row, h, x, w = V.rows[l.k], G.rh, G.x, G.hw
  local id, on = row.id .. (l.sub and "s" .. l.sub or ""), chosen[row.id]
  local back = on and C.sq_head_on or C.sq_head
  G.btn = on and mix(C.sq_head_on, WHITE, 0.06) or C.sq_btn
  U.rect(x, y, w, h, back)
  U.rect(
    l.sub and x + px(48) or x,
    y + h - 1,
    l.sub and w - px(48) or w,
    1,
    on and mix(back, WHITE, 0.1) or C.sq_rowline
  )
  local bh = min(px(18), h - px(8))
  local two = G.two and not l.sub
  local ty, by = y, y + (h - bh) // 2
  if G.two then
    ty, by = y + (h - px(42)) // 2, y + (h - px(42)) // 2 + px(24)
  end
  local right = x + w - px(10)
  local function rows(Q)
    return rows_of(Q, row)
  end
  local m = l.mode
  local name = X.title(row, m)
  local buttons = G.tools
  local function on_rows(fn)
    local list = chosen[row.id] and chosen or { [row.id] = true }
    return function()
      local was = chosen
      chosen = list
      fn()
      if P then
        chosen = was
      end
    end
  end
  if buttons > 0 then
    D.group(
      right - px(18),
      by,
      bh,
      {
        {
          id = "x" .. id,
          pic = "sq_clear",
          w = px(18),
          off = not X.dirty(V, row, m),
          tip = "Clear " .. name:lower(),
          fn = on_rows(function()
            A.clear(m)
          end),
        },
      },
      mix(G.btn, WHITE, 0.1)
    )
  end
  if buttons > 1 then
    D.group(
      right - px(41),
      by,
      bh,
      {
        {
          id = "d" .. id,
          pic = "sq_dice",
          w = px(18),
          tip = "Randomize " .. name:lower() .. ". Right-click: settings",
          fn = on_rows(function()
            A.dice(m)
          end),
          right = function(a, b)
            if m ~= "loop" then
              D.dice_popup(
                m,
                a,
                b,
                on_rows(function()
                  A.dice(m)
                end)
              )
            end
          end,
        },
      },
      mix(G.btn, WHITE, 0.1)
    )
  end
  if buttons > 2 then
    D.nudge("n" .. id, right - px(82), by, px(36), bh, m, rows, name .. " of the row")
  end
  local edge = right - px(D.TOOLS[buttons])
  if w >= px(300) and (two or l.sub) then
    local dead = m == "tie" or m == "loop"
    D.group(
      right - px(123),
      by,
      bh,
      {
        {
          id = "l" .. id,
          pic = "sq_left",
          w = px(18),
          off = l.sub and dead,
          tip = "Rotate to the left",
          fn = on_rows(function()
            A.rotate(-1, l.sub and m)
          end),
        },
        {
          id = "r" .. id,
          pic = "sq_right",
          w = px(18),
          off = l.sub and dead,
          tip = "Rotate to the right",
          fn = on_rows(function()
            A.rotate(1, l.sub and m)
          end),
        },
      },
      G.btn
    )
    edge = right - px(129)
    if two then
      D.pop("pm" .. id, right - px(165), by, px(38), bh, { "sq_" .. E.mode(V, row) }, function(a, b)
        U.menu(
          mode_menu(row.mode, function(q)
            edit("Playback mode", function(Q)
              for _, z in ipairs(rows_of(Q, row)) do
                z.mode = q
              end
            end)
          end, "As the Pattern"),
          a,
          b
        )
      end, "Playback mode of the row", nil, mix(G.btn, WHITE, 0.1))
      edge = right - px(171)
      if row.rate then
        local rx, rw = right - px(212), px(43)
        D.pop("pr" .. id, rx, by, rw, bh, "", function(a, b)
          U.menu(
            rate_menu(row.rate, function(q)
              edit("Step rate", function(Q)
                for _, z in ipairs(rows_of(Q, row)) do
                  z.rate = q
                end
              end)
            end, "As the Pattern"),
            a,
            b
          )
        end, "Step rate of the row", nil, mix(G.btn, WHITE, 0.1))
        U.text(E.RATE_NAME[row.rate], rx + px(5), by, rw - px(15), bh, 10, C.sq_text)
      end
    end
  end
  -- a subrow: its edit mode; plus and x while the mouse is there
  if l.sub then
    local list, tw = opened[key_of(row)], U.width(name, 11)
    local lx = G.two and right - tw - px(16) or x + px(50)
    local a = U.hit(
      "sm" .. id,
      lx - px(4),
      ty,
      tw + px(22),
      G.two and px(18) or h,
      "Edit mode of this subrow"
    )
    U.text(name, lx, ty, tw + px(2), G.two and px(18) or h, 11, a.over and WHITE or C.sq_text)
    U.icon("updown", lx + tw + px(3), ty, px(11), G.two and px(18) or h, 0.7)
    if a.press then
      local mm = {}
      for i = 1, #X.MODES do
        local q = X.MODES[i]
        if X.fits(row, q[1]) then
          local used = false
          for n, z in ipairs(list) do
            if z == q[1] and n ~= l.sub then
              used = true
            end
          end
          mm[#mm + 1] = {
            X.title(row, q[1]),
            function()
              list[l.sub] = q[1]
            end,
            on = q[1] == m,
            off = used,
          }
        end
      end
      U.menu(mm, lx, ty + px(20))
    end
    if U.inside(x, y, w, h) then
      local s = px(13)
      if
        U.hit("st" .. id, x + px(4), y + px(3), s + px(4), s + px(2), "Remove this subrow").click
      then
        table.remove(list, l.sub)
        if #list == 0 then
          opened[key_of(row)] = nil
        end
        U.dirty = true
      end
      U.icon("sq_take", x + px(5), y + px(4), s, s)
      if #list < 11 and h >= px(34) then
        if
          U.hit("sa" .. id, x + px(4), y + h - s - px(5), s + px(4), s + px(2), "Add a subrow").click
        then
          for _, q in ipairs(X.MODES) do
            local used = q[1] == "on" or not X.fits(row, q[1])
            for _, z in ipairs(list) do
              used = used or z == q[1]
            end
            if not used then
              table.insert(list, l.sub + 1, q[1])
              break
            end
          end
          U.dirty = true
        end
        U.icon("sq_add", x + px(5), y + h - s - px(4), s, s)
      end
    end
    return
  end
  -- arrow, picture, M and S, name
  local a = U.hit("o" .. id, x, y, px(16), h, subs(row) and "Hide subrows" or "Show subrows")
  U.icon(subs(row) and "b_chev" or "b_more", x, y, px(16), h, a.over and 1 or 0.75)
  if a.click then
    local open = subs(row)
    opened[key_of(row)] = not open and default_subs(row) or nil
    U.dirty = true
  end
  local sym, c = symbol(row), ink(row)
  local art = (sym == "note" or sym == "auto") and "sq_" .. sym or "g_" .. sym
  local aw, ah = U.size(art)
  local ih = h >= px(30) and h or h
  local ic = px(w >= px(180) and 31 or 27)
  if ah <= h - px(2) then
    U.tinted(
      art,
      x + ic - aw // 2,
      y + (ih - ah) // 2,
      G.quiet[row.id] and mix(back, c.on, 0.45) or c.on,
      back
    )
  end
  local mx = x + px(w >= px(180) and 49 or 44)
  local my = by
  local text = X.name(V, row, note_name)
  local nx, nw
  if two then
    nx = mx
    nw = right - U.width(name, 10) - px(12) - nx - px(18)
    U.text(name, right - px(70), ty, px(70), px(18), 10, C.sq_dim, "r")
  else
    nx = w >= px(180) and mx + px(42) or mx
    nw = edge - nx - px(16)
  end
  local tag = D.tag_width(row)
  nw = nw - tag
  text = D.squeeze(text, 12, nw)
  if tag > 0 and nw > px(8) then
    local tx = nx + nw + px(16)
    local a = U.hit(
      "tg" .. id,
      tx,
      ty,
      tag,
      two and px(18) or h,
      (row.rate and "Step rate " .. E.RATE_NAME[row.rate] or "")
        .. (row.rate and row.mode and ", " or "")
        .. (row.mode and E.MODE_NAME[row.mode] or "")
        .. ". Only for this row"
    )
    local ink_ = a.over and WHITE or C.sq_dim
    if row.rate then
      U.text(E.RATE_NAME[row.rate], tx + px(2), ty, tag, two and px(18) or h, 10, ink_)
    end
    if row.mode then
      U.icon(
        "sq_" .. row.mode,
        tx + tag - px(18),
        ty,
        px(16),
        two and px(18) or h,
        a.over and 1 or 0.7
      )
    end
    if a.press then
      D.row_menu(l.k)
    end
  end
  if w >= px(180) then
    local function b(k, t, col, tip, bx, side)
      local a = U.hit(k .. id, bx, my, px(17), bh, tip)
      local v = row[k]
      if v then
        U.box(bx, my, px(17), bh, px(4), col, 1, side)
      elseif a.over then
        U.box(bx, my, px(17), bh, px(4), WHITE, 0.08, side)
      end
      U.text(t, bx, my, px(17), bh, 11, v and { 18, 18, 18 } or C.sq_text, "c")
      if a.click then
        local was = chosen
        if not chosen[row.id] then
          chosen = { [row.id] = true }
        end
        A.switch(k)
        if was[row.id] then
          chosen = was
        end
      end
    end
    U.box(mx, my, px(34), bh, px(4), G.btn)
    if not row.mute and not row.solo then
      U.rect(mx + px(17), my + px(4), 1, bh - px(8), C.sq_btn_line)
    end
    b("mute", "M", C.mute, "Mute", mx, "left")
    b("solo", "S", C.solo, "Solo", mx + px(17), "right")
  end
  local nh = two and px(18) or h
  local tw = min(U.width(text, 12), nw)
  if not U.typing("row" .. row.id, nx, ty, nw + px(10), nh, 12, C.sq_text) then
    U.text(text, nx, ty, nw, nh, 12, G.quiet[row.id] and C.sq_dim or C.sq_text)
  end
  if nw > px(20) then
    local p = U.hit(
      "as" .. id,
      nx + tw + px(1),
      ty + (nh - px(18)) // 2,
      px(15),
      px(18),
      "Assignment of the row"
    )
    U.icon("updown", nx + tw + px(3), ty, px(11), nh, p.over and 1 or 0.7)
    if p.press then
      choose(row)
      U.menu(
        assign_menu(function(kind, n, mel)
          assign(row.id, kind, n, mel)
        end, row),
        nx + tw,
        ty + nh
      )
    end
  end
  -- everything else of the header: choose, hear, move, rename
  local q = U.hit("h" .. id, x + px(16), y, w - px(16), h)
  if q.press then
    U.keep = true
    if M.ctrl then
      chosen[row.id] = not chosen[row.id] or nil
      if not next(chosen) then
        choose(row)
      end
    else
      if M.shift then
        local _, f = first_row()
        for i = min(f or l.k, l.k), max(f or l.k, l.k) do
          chosen[V.rows[i].id] = true
        end
      elseif not chosen[row.id] then
        choose(row)
      end
    end
    if sel and not chosen[P.rows[sel.r2].id] then
      sel = nil
    end
    if not M.shift and not M.ctrl then
      hear(row)
    end
    U.dirty = true
  end
  if q.double and M.x >= nx and M.x < nx + nw then
    A.rename_row(row)
  elseif q.right then
    row_menu(l.k)
  end
  if
    q.held
    and q.moved
    and math.abs(q.dy) > px(5)
    and not U.edit
    and not M.ctrl
    and not M.shift
  then
    carry = { k = l.k, to = G.lines[line_under(M.y)].k }
  end
  if q.release then
    if carry then
      local k, to = carry.k, carry.to
      carry = nil
      edit("Move row", function(Q)
        X.move(Q, k, to)
      end)
    elseif q.click and not M.ctrl and not M.shift then
      choose(row)
    end
  end
end

-- the inspector: pattern, row, step
-- --------------------------------------------------------------------------------------------------------------------------------------------
do
  local y, x, w, lw, fx, fw -- the next line; the label's width; the field
  local RH = 26
  local function label(t, off)
    U.text(t, x, y, lw, px(20), 11, off and C.sq_dim or C.sq_text, "r")
  end
  local function pop(id, t, text, open, off)
    label(t, off)
    D.pop("i_" .. id, fx, y, fw, px(20), text, open, nil, off, C.sq_side_box)
    y = y + px(RH)
  end
  local function check(id, t, on, fn, off)
    label(t, off)
    local s = px(14)
    local bx, by = fx, y + px(3)
    local a = off and {} or U.hit("i_" .. id, bx - px(2), y, fw, px(20))
    U.box(bx, by, s, s, px(3), on and C.sq_blue or C.sq_side_box)
    if on then
      U.icon("check", bx, by, s, s)
    end
    if a.over then
      U.box(bx, by, s, s, px(3), WHITE, 0.1)
    end
    if a.click then
      fn(not on)
    end
    y = y + px(RH)
  end
  -- a number: drag up or down, a double-click types it, Alt-click brings the normal value back
  local function number(id, t, v, low, high, unit, name, put, normal, off)
    label(t, off)
    local bw = min(fw, px(76))
    U.box(fx, y, bw, px(20), px(4), C.sq_side_box)
    local a = off and {}
      or U.hit("i_" .. id, fx, y, bw, px(20), "Drag up or down, double-click to type")
    if a.over then
      U.box(fx, y, bw, px(20), px(4), WHITE, 0.06)
    end
    if a.press and M.alt and normal then
      edit(name, function(Q)
        put(Q, normal)
      end)
    elseif a.press then
      D.num_from = v
    elseif a.double then
    end
    if a.held and a.moved and not M.alt then
      if not work then
        if not D.num_dead and not begin(name) then
          D.num_dead = true
        end
      end
      if work then
        work.Q = E.copy(work.from)
        put(
          work.Q,
          max(low, min(high, D.num_from + floor(-a.dy * max(1, (high - low) / 90) / px(1.5) + 0.5)))
        )
      end
    end
    if a.release then
      D.num_dead = nil
    end
    if a.double and not M.alt then
      type_in("i_" .. id, tostring(v), function(s)
        local n = tonumber((s:gsub("%%", ""):gsub(",", ".")))
        if n then
          n = max(low, min(high, floor(n + 0.5)))
          edit(name, function(Q)
            put(Q, n)
          end)
        end
      end)
    end
    if not U.typing("i_" .. id, fx + px(6), y, bw - px(12), px(20), 11, C.sq_text, "c") then
      U.text(tostring(v) .. unit, fx, y, bw, px(20), 11, off and C.sq_dim or C.sq_text, "c")
    end
    y = y + px(RH)
  end
  local function head(t)
    y = y + px(4)
    U.rect(x, y, w, 1, C.sq_side_edge, 0.5)
    y = y + px(7)
    if t then
      U.text(t, x, y, w, px(16), 11, C.sq_dim)
      y = y + px(20)
    end
  end
  local function button(id, text, fn, off)
    local bw = min(fw, px(124))
    D.group(
      fx,
      y,
      px(20),
      { { id = "i_" .. id, text = text, w = bw, fn = fn, off = off } },
      C.sq_side_box
    )
    y = y + px(RH)
  end
  local function channel_menu(now_, put, inherit)
    local m = {}
    if inherit then
      m = { {
        "As the Pattern",
        function()
          put(nil)
        end,
        on = not now_,
      }, {
        "-",
      } }
    end
    for i = 1, 16 do
      m[#m + 1] = {
        "Channel " .. i,
        function()
          put(i)
        end,
        on = now_ == i,
      }
    end
    return m
  end
  local pos = {} -- how far each page is scrolled
  function D.inspector()
    local ox, top = G.ix, px(36)
    w = G.iw
    local h = U.h - top
    U.rect(ox, top, w, h, C.sq_side)
    U.rect(ox + w - 1, top, 1, h, C.sq_side_edge)
    x = ox + px(10)
    w = w - px(20)
    local V = now()
    local t3 = w // 3
    D.group(
      x,
      top + px(8),
      px(21),
      {
        {
          id = "tab1",
          text = "Pattern",
          w = t3,
          on = tab == "Pattern" and C.sq_blue,
          fn = function()
            tab = "Pattern"
            setting("tab", tab)
          end,
        },
        {
          id = "tab2",
          text = "Row",
          w = t3,
          on = tab == "Row" and C.sq_blue,
          fn = function()
            tab = "Row"
            setting("tab", tab)
          end,
        },
        {
          id = "tab3",
          text = "Step",
          w = w - 2 * t3,
          on = tab == "Step" and C.sq_blue,
          fn = function()
            tab = "Step"
            setting("tab", tab)
          end,
        },
      },
      C.sq_side_box
    )
    local y0 = top + px(38)
    lw = px(92)
    fx = x + lw + px(8)
    fw = ox + G.iw - px(10) - fx
    local clip = { ox, y0, G.iw, U.h - y0 }
    U.clip(table.unpack(clip))
    local off = pos[tab] or 0
    y = y0 - off
    if U.inside(table.unpack(clip)) and M.wheel ~= 0 then
      pos[tab] = off - (M.wheel > 0 and 1 or -1) * px(26)
      M.wheel = 0
      U.dirty = true
    end
    if not V then
      U.text(
        (what == "plain" or what == "newer") and "No pattern" or "No region",
        x,
        y0,
        w,
        px(24),
        11,
        C.sq_dim,
        "c"
      )
    elseif tab == "Pattern" then
      pop("len", "Length:", V.len .. (V.len == 1 and " Step" or " Steps"), function(a, b)
        U.menu(length_menu(), a, b)
      end)
      pop("rate", "Step Rate:", E.RATE_NAME[V.rate], function(a, b)
        U.menu(
          rate_menu(V.rate, function(q)
            edit("Step rate", function(Q)
              Q.rate = q
            end)
          end),
          a,
          b
        )
      end)
      pop("mode", "Playback Mode:", E.MODE_NAME[V.mode], function(a, b)
        U.menu(
          mode_menu(V.mode, function(q)
            A.play_mode(q)
          end),
          a,
          b
        )
      end)
      check("legato", "Legato:", V.legato, function(v)
        edit("Legato", function(Q)
          Q.legato = v
        end)
      end)
      number("swing", "Swing:", V.swing, 50, 75, "%", "Swing", function(Q, v)
        Q.swing = v
      end, 50)
      D.group(
        fx,
        y,
        px(20),
        {
          {
            id = "i_8",
            text = "8th",
            w = px(38),
            on = V.div == 480 and C.sq_blue,
            fn = function()
              edit("Swing", function(Q)
                Q.div = 480
              end)
            end,
          },
          {
            id = "i_16",
            text = "16th",
            w = px(38),
            on = V.div == 240 and C.sq_blue,
            fn = function()
              edit("Swing", function(Q)
                Q.div = 240
              end)
            end,
          },
        },
        C.sq_side_box
      )
      y = y + px(RH)
      pop("ch", "MIDI Channel:", "Channel " .. V.ch, function(a, b)
        U.menu(
          channel_menu(V.ch, function(c)
            edit("MIDI channel", function(Q)
              Q.ch = c
            end)
          end),
          a,
          b
        )
      end)
      pop("slide", "Automation:", V.slide and "Slide" or "Latch", function(a, b)
        U.menu(
          {
            {
              "Latch: the value stays",
              function()
                edit("Automation mode", function(Q)
                  Q.slide = false
                end)
              end,
              on = not V.slide,
            },
            {
              "Slide: moves to the next value",
              function()
                edit("Automation mode", function(Q)
                  Q.slide = true
                end)
              end,
              on = V.slide,
            },
          },
          a,
          b
        )
      end)
      button("roll", "Roll Again", function()
        edit("Roll again", E.roll)
      end)
    elseif tab == "Row" then
      local row, k = first_row()
      if row then
        row = V.rows[k]
      end
      if row then
        pop(
          "as",
          "Assignment:",
          X.name(V, { kind = row.kind, num = row.num, ch = row.ch }, note_name),
          function(a, b)
            U.menu(
              assign_menu(function(kind, n, mel)
                assign(row.id, kind, n, mel)
              end, row),
              a,
              b
            )
          end
        )
        if row.kind == "note" then
          label("Pitch:")
          U.text(
            E.pitch_name(row.num) .. "  (" .. row.num .. ")",
            fx + px(8),
            y,
            fw,
            px(20),
            11,
            C.sq_text
          )
          y = y + px(RH)
        end
        number("a", "Loop Start:", E.first(row), 1, V.len, "", "Loop of the row", function(Q, v)
          for _, q in ipairs(rows_of(Q, row)) do
            X.loop(Q, q, min(v, E.last(Q, q)))
          end
        end, 1)
        number("b", "Loop End:", E.last(V, row), 1, V.len, "", "Loop of the row", function(Q, v)
          for _, q in ipairs(rows_of(Q, row)) do
            X.loop(Q, q, nil, max(v, E.first(q)))
          end
        end, V.len)
        pop(
          "rrate",
          "Step Rate:",
          row.rate and E.RATE_NAME[row.rate] or "Pattern (" .. E.RATE_NAME[V.rate] .. ")",
          function(a, b)
            U.menu(
              rate_menu(row.rate, function(q)
                each("Step rate", nil, function(_, z)
                  z.rate = q
                end)
              end, "As the Pattern"),
              a,
              b
            )
          end
        )
        pop(
          "rmode",
          "Playback Mode:",
          row.mode and E.MODE_NAME[row.mode] or "Pattern",
          function(a, b)
            U.menu(
              mode_menu(row.mode, function(q)
                A.play_mode(q, true)
              end, "As the Pattern"),
              a,
              b
            )
          end
        )
        pop("rch", "MIDI Channel:", row.ch and "Channel " .. row.ch or "Pattern", function(a, b)
          U.menu(
            channel_menu(row.ch, function(c)
              each("MIDI channel", nil, function(_, z)
                z.ch = c
              end)
            end, true),
            a,
            b
          )
        end)
        if row.kind ~= "note" then
          local s = row.slide
          pop(
            "rs",
            "Automation:",
            s == nil and "Pattern" or s and "Slide" or "Latch",
            function(a, b)
              local function set(v)
                return function()
                  each("Automation mode", nil, function(_, z)
                    z.slide = v
                  end)
                end
              end
              U.menu(
                {
                  { "As the Pattern", set(nil), on = s == nil },
                  { "-" },
                  { "Latch", set(false), on = s == false },
                  { "Slide", set(true), on = s == true },
                },
                a,
                b
              )
            end
          )
        end
        check("mel", "Melodic:", row.melodic and true or false, function()
          assign(row.id, "note", row.num, not row.melodic)
        end, row.kind ~= "note")
      else
        U.text("Select a row", x, y, w, px(24), 11, C.sq_dim, "c")
      end
    else
      if sel and V.rows[sel.r2] then
        local row = V.rows[sel.r2]
        local i = X.group(V, row, sel.i2)
        local note = row.kind == "note"
        local function val(k)
          return E.get(row, i, k)
        end
        local function each_step(Q, fn)
          local a, b, c, d = block()
          for k = a, b do
            for n = c, d do
              fn(Q.rows[k], n)
            end
          end
        end
        local function put(k)
          return function(Q, v)
            each_step(Q, function(q, n)
              if X.fits(q, X.MODE[k] and k or "vel") then
                E.put(q, X.group(P, P.rows[select(1, X.find(Q, q.id))], n), k, v)
              end
            end)
          end
        end
        check("on", "On:", val("on"), function()
          A.toggle_steps()
        end)
        local f = function(k, t, unit)
          local z = E.F[k]
          number(k, t, val(k), z.low, z.high, unit or "", (t:gsub(":", "")), put(k), z.normal)
        end
        if note then
          f("vel", "Velocity:")
          f("gate", "Gate:", "%")
          number("note", "Note:", val("note"), -24, 24, "", "Note", function(Q, v)
            each_step(Q, function(q, n)
              if q.kind == "note" then
                X.set(Q, q, "note", n, v)
              end
            end)
          end, 0)
          number("oct", "Octave:", val("oct"), -4, 4, "", "Octave", function(Q, v)
            each_step(Q, function(q, n)
              if q.kind == "note" then
                X.set(Q, q, "oct", n, v)
              end
            end)
          end, 0)
        else
          f("val", "Value:")
        end
        f("chance", "Chance:", "%")
        f("off", "Offset:", "%")
        pop(
          "cond",
          "Condition:",
          (function()
            for _, q in ipairs(E.CONDITIONS) do
              if q[1] == (val("cond") or "always") then
                return q[2]
              end
            end
          end)(),
          function(a, b)
            local m = {}
            for _, q in ipairs(E.CONDITIONS) do
              m[#m + 1] = {
                q[2],
                function()
                  steps("Condition", function(_, z, n)
                    E.put(z, n, "cond", q[1] ~= "always" and q[1] or nil)
                  end)
                end,
                on = (val("cond") or "always") == q[1],
              }
            end
            U.menu(m, a, b)
          end
        )
        if val("cond") == "cycle" then
          f("it", "Play Loop:")
          f("cyc", "Of Every:")
        end
        pop(
          "srate",
          "Step Rate:",
          val("rate") and E.RATE_NAME[val("rate")] or "Row (" .. E.RATE_NAME[E.rate(V, row)] .. ")",
          function(a, b)
            U.menu(
              rate_menu(val("rate"), function(q)
                steps("Step rate", function(_, z, n)
                  E.put(z, n, "rate", q)
                end)
              end, "As the Row"),
              a,
              b
            )
          end
        )
        check("tie", "Tie:", val("tie"), function(v)
          steps("Tie steps", function(Q, z, n)
            if n < Q.len then
              E.put(z, n, "tie", v)
            end
          end)
        end)
        check("skip", "Skip:", val("skip"), function(v)
          steps("Skip steps", function(_, z, n)
            E.put(z, n, "skip", v)
          end)
        end)
        if note then
          f("rep", "Repeat:")
          local one = val("rep") < 2
          if not one then
            f("ramp", "Velocity Ramp:", "%")
            f("curve", "Curve:", "%")
            f("dist", "Distribution:", "%")
          end
        end
      else
        U.text("Select a step", x, y, w, px(24), 11, C.sq_dim, "c")
      end
    end
    local all_, see = y + off - y0 + px(8), U.h - y0
    pos[tab] = max(0, min(pos[tab] or 0, all_ - see))
    U.clip()
    if all_ > see then
      local bh = max(px(20), see * see // all_)
      U.box(
        ox + G.iw - px(7),
        y0 + floor((see - bh) * pos[tab] / (all_ - see)),
        px(4),
        bh,
        px(2),
        C.b_thumb
      )
    end
    U.rect(ox, top, G.iw - 1, px(8), C.sq_side)
    if off > 0 then
      U.rect(ox, top + px(8), G.iw - 1, px(30), C.sq_side)
      D.group(
        x,
        top + px(8),
        px(21),
        {
          { id = "tab1", text = "Pattern", w = t3, on = tab == "Pattern" and C.sq_blue },
          { id = "tab2", text = "Row", w = t3, on = tab == "Row" and C.sq_blue },
          { id = "tab3", text = "Step", w = w - 2 * t3, on = tab == "Step" and C.sq_blue },
        },
        C.sq_side_box
      )
    end
  end
end

-- the pattern browser: the user's patterns, those that come with this program, templates
-- -----------------------------------------------------------------------------------------------
do
  local query, pos, here_, closed = "", 0, nil, {}
  local function list()
    saved = saved or X.load_all()
    local o = {}
    local q = query:lower()
    local function add(title, l)
      local found = {}
      for _, e in ipairs(l) do
        if q == "" or e.name:lower():find(q, 1, true) then
          found[#found + 1] = e
        end
      end
      if #found > 0 then
        o[#o + 1] = { title = title, n = #found }
        if not closed[title] or q ~= "" then
          for _, e in ipairs(found) do
            o[#o + 1] = e
          end
        end
      end
    end
    local mine, own = {}, {}
    for _, e in ipairs(saved) do
      local z = { name = e.name, kind = e.kind, text = e.text, id = e.kind .. "|" .. e.name }
      if e.kind == "pattern" then
        mine[#mine + 1] = z
      else
        own[#own + 1] = z
      end
    end
    add("My Patterns", mine)
    for _, g in ipairs(F.list) do
      local l = {}
      for _, d in ipairs(g[2]) do
        l[#l + 1] = { name = d[1], d = d, id = "f|" .. d[1] }
      end
      if g[1] == "Templates" then
        for _, e in ipairs(own) do
          table.insert(l, e)
        end
      end
      add(g[1], l)
    end
    return o
  end
  local function pattern(e)
    if e.d then
      return F.build(E, e.d)
    end
    return E.decode(e.text)
  end
  function D.browser()
    local top, w, h = px(36), G.bw, U.h - px(36)
    U.rect(0, top, w, h, C.sq_side)
    U.rect(w - 1, top, 1, h, C.sq_side_edge)
    local y = top + px(8)
    U.box(px(9), y, w - px(18), px(21), px(5), C.sq_field)
    U.icon("b_lens", px(14), y, px(12), px(21), 0.6)
    local a = U.hit("find", px(9), y, w - px(18), px(21))
    if a.press and not (U.edit and U.edit.id == "find") then
      U.type("find", query, function(s)
        query = s
      end, function(s)
        query = s
        pos = 0
      end)
      U.edit.stop = function()
        query = ""
      end
    end
    if not U.typing("find", px(30), y, w - px(48), px(21), 11, C.sq_text) then
      U.text(
        query ~= "" and query or "Search patterns",
        px(30),
        y,
        w - px(48),
        px(21),
        11,
        query ~= "" and C.sq_text or C.sq_dim
      )
    end
    if query ~= "" and U.hit("nofind", w - px(27), y, px(17), px(21), "Clear").click then
      query = ""
    end
    if query ~= "" then
      U.icon("b_close", w - px(27), y, px(17), px(21), 0.7)
    end
    y = y + px(29)
    local rh = px(20)
    local foot = px(29)
    local l = list()
    local n = max(1, (U.h - foot - y) // rh)
    if U.inside(0, y, w, U.h - foot - y) and M.wheel ~= 0 then
      pos = pos - 3 * (M.wheel > 0 and 1 or -1)
      M.wheel = 0
      U.dirty = true
    end
    pos = max(0, min(#l - n, pos))
    for i = 1, min(n, #l - pos) do
      local e = l[pos + i]
      local ry = y + (i - 1) * rh
      local q = U.hit("b" .. (e.id or e.title), 0, ry, w - px(9), rh)
      if e.title then
        U.icon(closed[e.title] and "b_more" or "b_chev", px(7), ry, px(12), rh, 0.7)
        U.text(e.title, px(24), ry, w - px(40), rh, 11, C.sq_dim)
        if q.click then
          closed[e.title] = not closed[e.title] or nil
        end
      else
        if here_ == e.id then
          U.box(px(6), ry, w - px(17), rh, px(4), C.sq_blue)
        elseif q.over then
          U.box(px(6), ry, w - px(17), rh, px(4), WHITE, 0.06)
        end
        U.text(e.name, px(24), ry, w - px(40), rh, 11, C.sq_text)
        if q.click then
          here_ = e.id
          load_pattern(pattern(e), e.name)
        end
        if q.right then
          here_ = e.id
          local m = {
            {
              "Use This Pattern",
              function()
                load_pattern(pattern(e), e.name)
              end,
            },
            {
              "New Region with This Pattern",
              function()
                local no = nil
                create(pattern(e), e.name)
              end,
            },
          }
          if e.kind then
            m[#m + 1] = { "-" }
            m[#m + 1] = {
              "Delete…",
              function()
                if r.MB('Delete "' .. e.name .. '"?', "Step Sequencer", 4) == 6 then
                  local ok, why = X.delete(e.kind, e.name)
                  if not ok then
                    say("It cannot be deleted: " .. tostring(why), true)
                  end
                  saved = nil
                end
              end,
            }
          end
          U.menu(m)
        end
      end
    end
    if #l == 0 then
      U.text("Nothing found", 0, y + px(8), w, rh, 11, C.sq_dim, "c")
    end
    if #l > n then
      local th = U.h - foot - y - px(4)
      local bh = max(px(20), th * n // #l)
      U.box(w - px(8), y + floor((th - bh) * pos / (#l - n)), px(5), bh, px(2.5), C.b_thumb)
    end
    U.rect(0, U.h - foot, w - 1, foot, C.sq_side)
    U.rect(0, U.h - foot, w - 1, 1, C.sq_side_edge)
    D.group(
      px(9),
      U.h - foot + px(5),
      px(20),
      {
        {
          id = "b_save",
          text = "Save Pattern…",
          w = w - px(18),
          off = not P,
          fn = function()
            save("pattern")
          end,
        },
      },
      C.sq_side_box
    )
  end
end

-- the whole panel
-- ------------------------------------------------------------------------------------------------------------------------------------------------------------------------
-- no pattern here: say why, and offer the way to one
function D.empty()
  local x, w = G.x, U.w - G.x
  local top = px(73)
  U.rect(x, top, w, U.h - top, C.sq_grid)
  local mid = top + (U.h - top) // 2
  local text, button, fn = "Select a pattern region, or an instrument track.", nil, nil
  if what == "plain" then
    text = "This is a normal MIDI region."
    button = "Convert to Pattern…"
    fn = function()
      local no = why_not()
      if no then
        say(no, true, 6)
      else
        convert(tk)
      end
    end
  elseif what == "newer" then
    text =
      "A newer version of this program made this pattern. Its notes play as they are, but it cannot be changed here."
  elseif what == "audio" then
    text = "This is an audio region. Select a pattern region, or a place without a region."
  elseif track then
    text = "No region at the playhead on " .. track_name(track) .. "."
    button = "Create Pattern"
    fn = function()
      create()
    end
  end
  U.text(text, x + px(12), mid - px(button and 28 or 10), w - px(24), px(20), 12, C.sq_dim, "c")
  if button then
    local bw = px(150)
    D.group(
      x + (w - bw) // 2,
      mid + px(2),
      px(24),
      { { id = "make", text = button, w = bw, on = C.sq_blue, fn = fn } }
    )
  end
end
local BANNER = {
  changed = {
    "The notes were changed outside of the Step Sequencer.",
    "Take Over the Changes",
    "Use the Pattern Again",
  },
  stretch = {
    "The region was stretched, its notes are off the grid.",
    nil,
    "Write the Pattern Again",
  },
  short = { "The region is longer than its notes.", nil, "Fill the Region" },
  new = { "This pattern has no notes in the region yet.", nil, "Write the Pattern" },
}
function D.banner()
  local b = BANNER[state]
  if not b then
    return
  end
  local y, h, x, w = px(73), px(34), G.x, U.w - G.x
  U.rect(x, y, w, h, mix(C.sq_amber, { 0, 0, 0 }, 0.55))
  U.rect(x, y + h - 1, w, 1, { 0, 0, 0 }, 0.5)
  local rx = x + w - px(9)
  local function button(id, t, fn)
    local bw = U.width(t, 11) + px(20)
    if rx - bw < x + px(60) then
      return
    end
    rx = rx - bw
    D.group(
      rx,
      y + px(6),
      px(21),
      { { id = id, text = t, w = bw, fn = fn } },
      mix(C.sq_amber, { 0, 0, 0 }, 0.2)
    )
    rx = rx - px(8)
  end
  button("again", b[3], use_again)
  if b[2] then
    button("over", b[2], function()
      local no = why_not()
      if no then
        say(no, true, 6)
      else
        convert(tk, P)
      end
    end)
  end
  U.icon("i_info", x + px(8), y, px(16), h, 0.9)
  U.text(b[1], x + px(30), y, rx - x - px(38), h, 11, C.sq_text)
end
local function draw()
  layout()
  local full = U.h
  local bottom = U.note_hit(U.h)
  local V = now()
  if V then
    reveal()
    G.btn = C.sq_btn
    U.rect(G.x, G.top, U.w - G.x, G.h, C.sq_grid)
    U.clip(G.x, G.top, U.w - G.x, bottom - G.top)
    -- wheel: rows, with Shift the pages, with Ctrl the height of the rows
    if (M.wheel ~= 0 or M.hwheel ~= 0) and U.inside(G.x, G.top, U.w - G.x, G.h) then
      local d = M.wheel ~= 0 and M.wheel or M.hwheel
      if M.ctrl then
        if fit then
          set_tall(G.rh / U.k)
          fit = keep("fit", false)
        end
        set_tall(tall + (d > 0 and 4 or -4))
      elseif M.shift or M.hwheel ~= 0 then
        page = page + (d > 0 and -1 or 1)
      else
        scroll = scroll - (d > 0 and 1 or -1) * G.rh
      end
      M.wheel, M.hwheel, U.dirty = 0, 0, true
      layout()
    end
    bubble = work and bubble or nil
    -- the mouse on the grid
    if #V.rows > 0 then
      local gx = G.x + G.hw + 1
      local gh = min(G.h, #G.lines * G.rh - scroll)
      local a = U.hit("grid", gx, G.top, G.gx + G.gw - gx, gh)
      if a.press or a.right or a.held or a.double then
        local n, i = line_under(M.y), step_under(M.x)
        if
          a.double
          and not X.SWITCH[G.lines[n].mode]
          and G.lines[n].mode ~= "loop"
          and not M.shift
          and not M.alt
          and not M.ctrl
        then
          type_value(G.lines[n], i)
          S = nil
        elseif a.press then
          S = nil
          start_stroke(n, i)
        elseif a.right then
          step_menu(G.lines[n], i)
        end
        if a.held and S then
          if S.select then
            if P.rows[G.lines[n].k] then
              sel.r2, sel.i2 = G.lines[n].k, i
              chosen = {}
              local r1, r2 = block()
              for k = r1, r2 do
                chosen[P.rows[k].id] = true
              end
            end
          elseif S.move and work then
            S.move(n, i, a.dy)
          end
        end
        if a.release then
          if S and S.stop and work then
            S.stop()
          end
        end
      end
    end
    V = now()
    for n, l in ipairs(G.lines) do
      local y = G.top - scroll + (n - 1) * G.rh
      if y + G.rh > G.top and y < U.h and V.rows[l.k] then
        D.grid_line(V, l, y)
        D.header(V, l, y)
      end
      if now() ~= V then
        V = now()
        if not V then
          break
        end
      end
    end
    if not V then
      U.clip()
      return
    end
    local e = U.edit
    if e and e.id == "cell" then
      local k, row = X.find(V, e.row)
      for n, l in ipairs(G.lines) do
        if l.k == k and l.mode == e.mode and e.step > G.i0 and e.step <= G.i0 + G.shown then
          local x, y = left_of(e.step), G.top - scroll + (n - 1) * G.rh
          local w = max(px(40), width_of(e.step, e.step))
          x = min(x, U.w - w - px(8))
          U.box(x, y + (G.rh - px(20)) // 2, w, px(20), px(4), C.sq_field)
          outline(x, y + (G.rh - px(20)) // 2, w, px(20), C.sq_blue, 1)
          U.typing(
            "cell",
            x + px(4),
            y + (G.rh - px(20)) // 2,
            w - px(8),
            px(20),
            11,
            C.sq_text,
            "c"
          )
          break
        end
      end
    end
    if carry then
      local n = 0
      for m, l in ipairs(G.lines) do
        if l.k == carry.to and not l.sub then
          n = m
        end
      end
      local y = G.top - scroll + (n - 1) * G.rh
      if carry.to > carry.k then
        local m = n
        while G.lines[m + 1] and G.lines[m + 1].k == carry.to do
          m = m + 1
        end
        y = y + (m - n + 1) * G.rh
      end
      if carry.to ~= carry.k then
        U.rect(G.x, y - px(1), U.w - G.x, max(2, px(2)), C.accent)
      end
    end
    if G.over > 0 then
      local th = G.h - px(6)
      local bh = max(px(24), th * G.h // (G.h + G.over))
      local by = G.top + px(3) + floor((th - bh) * scroll / G.over)
      local bx = U.w - px(9)
      local a = U.hit("bar", bx, G.top, px(9), G.h)
      if a.press then
        D.bar_from = scroll
      end
      if a.held and D.bar_from then
        scroll = floor(max(0, min(G.over, D.bar_from + a.dy * G.over / max(1, th - bh))) + 0.5)
      end
      U.box(bx + px(1), by, px(6), bh, px(3), a.over and C.b_mark or C.b_thumb)
    end
    if #V.rows == 0 then
      U.text(
        "No rows. Add one with the + button.",
        G.x,
        G.top + G.h // 2 - px(10),
        U.w - G.x,
        px(20),
        12,
        C.sq_dim,
        "c"
      )
    end
    if bubble then
      local l = left_of(bubble.i)
      local y = G.top - scroll + (bubble.n - 1) * G.rh
      local bw = max(px(40), U.width(bubble.text, 13) + px(16))
      local bx =
        max(G.x + px(2), min(U.w - bw - px(2), l + width_of(bubble.i, bubble.i) // 2 - bw // 2))
      local by = y - px(28)
      if by < px(38) then
        by = y + G.rh + px(4)
      end
      U.box(bx - 1, by - 1, bw + 2, px(26) + 2, px(6), { 120, 120, 120 })
      U.box(bx, by, bw, px(26), px(5), { 24, 24, 26 })
      U.text(bubble.text, bx, by, bw, px(26), 13, WHITE, "c")
    end
    U.clip()
    local keep_ = bubble and bubble.n == 1 -- its bubble lies over the bar
    D.bar1()
    D.bar2()
    if state ~= "ok" then
      D.banner()
    end
  else
    D.empty()
    D.bar1()
    D.bar2()
  end
  -- just switched on by a button of this pass: the next one has its place
  if inspector and G.iw then
    D.inspector()
  end
  if browser and G.bw then
    D.browser()
  end
  -- the end of every drag, wherever the mouse is
  if work and (M.released or not M.held and not M.down) then
    done()
    bubble = nil
    local f = S and S.after
    S = nil
    if f then
      f()
    end
  end
  if M.released then
    S, carry = nil, nil
  end
  -- the keyboard stays where the last click was: Delete must not reach a region while the hand is
  -- on the pattern
  U.keep = P and (U.keep or M.pressed or M.right) or nil
  U.note_draw()
end

-- keys: those of Logic's step sequencer, everything else goes to REAPER
-- --------------------------------------------------------------------------------------------------------------------
local KEYS = {
  up = function()
    select_step(-1, 0)
  end,
  down = function()
    select_step(1, 0)
  end,
  left = function()
    select_step(0, -1)
  end,
  right = function()
    select_step(0, 1)
  end,
  quote = A.toggle_steps,
  ["shift+up"] = function()
    select_step(-1, 0, true)
  end,
  ["shift+down"] = function()
    select_step(1, 0, true)
  end,
  ["shift+left"] = function()
    select_step(0, -1, true)
  end,
  ["shift+right"] = function()
    select_step(0, 1, true)
  end,
  ["cmd+x"] = function()
    A.copy_steps()
    A.clear_block()
  end,
  ["cmd+c"] = A.copy_steps,
  ["cmd+v"] = A.paste_steps,
  ["alt+shift+v"] = A.paste_steps,
  ["cmd+r"] = A.repeat_step,
  ["delete"] = A.clear_block,
  ["backspace"] = A.clear_block,
  ["ctrl+c"] = A.copy_row,
  ["ctrl+v"] = function()
    A.paste_row()
  end,
  ["ctrl+alt+shift+v"] = function()
    A.paste_row(true)
  end,
  ["ctrl+shift+v"] = A.paste_new,
  ["cmd+d"] = A.duplicate,
  ["cmd+backspace"] = A.delete_rows,
  ["shift+cmd+backspace"] = A.delete_unused,
  ["ctrl+cmd+backspace"] = function()
    A.clear()
  end,
  ["ctrl+shift+cmd+backspace"] = function()
    A.clear(nil, true)
  end,
  ["alt+cmd+backspace"] = function()
    A.clear(mode_now())
  end,
  ["alt+shift+cmd+backspace"] = function()
    A.clear(mode_now(), true)
  end,
  ["alt+cmd+l"] = function()
    set_learn("add")
  end,
  ["ctrl+alt+cmd+d"] = A.store_default,
  ["ctrl+alt+shift+d"] = A.revert_default,
  ["alt+up"] = function()
    A.transpose_steps(1)
  end,
  ["alt+down"] = function()
    A.transpose_steps(-1)
  end,
  ["alt+shift+up"] = function()
    A.transpose_steps(12)
  end,
  ["alt+shift+down"] = function()
    A.transpose_steps(-12)
  end,
  ["shift+cmd+r"] = function()
    A.dice(mode_now())
  end,
  ["alt+cmd+r"] = function()
    A.dice(mode_now(), true)
  end,
  ["alt+shift+cmd+r"] = A.dice_steps,
  ["shift+r"] = function()
    record = not record and true or nil
    flush()
  end,
  ["ctrl+shift+cmd+m"] = function()
    edit("Mono mode", function(Q)
      Q.mono = not Q.mono
    end)
  end,
  ["shift+enter"] = function()
    A.rename_row((first_row()))
  end,
  ["alt+backquote"] = function()
    if G.pages and G.pages > 1 then
      page = (page + 1) % G.pages
    end
  end,
  ["shift+cmd+p"] = function()
    save("pattern")
  end,
  ["shift+cmd+t"] = function()
    save("template")
  end,
  ["alt+shift+b"] = function()
    browser = keep("browser", not browser)
  end,
  ["ctrl+alt+cmd+right"] = function()
    A.rotate(1, nil, true)
  end,
  ["ctrl+alt+cmd+left"] = function()
    A.rotate(-1, nil, true)
  end,
  ["alt+cmd+right"] = function()
    A.rotate(1)
  end,
  ["alt+cmd+left"] = function()
    A.rotate(-1)
  end,
  ["alt+shift+right"] = function()
    A.rotate(1, mode_now())
  end,
  ["alt+shift+left"] = function()
    A.rotate(-1, mode_now())
  end,
  ["ctrl+shift+s"] = function()
    A.switch("solo")
  end,
  ["ctrl+shift+m"] = function()
    A.switch("mute")
  end,
  ["ctrl+alt+equal"] = function()
    A.loop_step(1)
  end,
  ["ctrl+alt+minus"] = function()
    A.loop_step(-1)
  end,
  ["alt+cmd+equal"] = function()
    A.loop_step(nil, 1)
  end,
  ["alt+cmd+minus"] = function()
    A.loop_step(nil, -1)
  end,
  ["ctrl+cmd+right"] = function()
    A.unfold(true)
  end,
  ["ctrl+cmd+left"] = function()
    A.unfold(false)
  end,
  ["ctrl+shift+cmd+right"] = function()
    A.unfold(true, true)
  end,
  ["ctrl+shift+cmd+left"] = function()
    A.unfold(false, true)
  end,
  ["ctrl+shift+equal"] = function()
    A.rate_step(1)
  end,
  ["ctrl+shift+minus"] = function()
    A.rate_step(-1)
  end,
  ["ctrl+equal"] = function()
    A.rate_step(1, true)
  end,
  ["ctrl+minus"] = function()
    A.rate_step(-1, true)
  end,
}
for k, m in pairs({
  bracketright = "fwd",
  bracketleft = "rev",
  p = "ping",
  backslash = "shuffle",
  y = "pend",
  u = "wander",
  j = "random",
}) do
  KEYS["ctrl+alt+" .. k] = function()
    A.play_mode(m)
  end
  KEYS["ctrl+" .. k] = function()
    A.play_mode(m, true)
  end
end
for k, m in pairs({
  s = "on",
  v = "vel",
  g = "gate",
  t = "tie",
  n = "note",
  o = "oct",
  l = "loop",
  r = "rep",
  c = "chance",
  f = "off",
  a = "rate",
  k = "skip",
}) do
  KEYS["ctrl+alt+" .. k] = function()
    set_mode(m)
  end
end
local SPECIAL = {
  [U.KEY.left] = "left",
  [U.KEY.right] = "right",
  [U.KEY.up] = "up",
  [U.KEY.down] = "down",
  [U.KEY.delete] = "delete",
  [8] = "backspace",
  [13] = "enter",
  [39] = "quote",
  [34] = "quote",
  [96] = "backquote",
  [126] = "backquote",
  [61] = "equal",
  [43] = "equal",
  [45] = "minus",
  [95] = "minus",
  [91] = "bracketleft",
  [123] = "bracketleft",
  [93] = "bracketright",
  [125] = "bracketright",
  [92] = "backslash",
  [124] = "backslash",
}
local function key(c)
  if c == 27 then
    if work then
      work, S, M.held = nil, nil, nil
      U.dirty = true
      return true
    end
    if learn or stepin or sel then
      learn, stepin, sel = nil, nil, nil
      U.dirty = true
      return true
    end
    return false
  end
  -- the notes played before this key
  if not P then
    return false
  end
  flush()
  local cap = floor(gfx.mouse_cap)
  local cmd, shift, alt, super = cap & 4 ~= 0, cap & 8 ~= 0, cap & 16 ~= 0, cap & 32 ~= 0
  local name = SPECIAL[c]
  if c == 13 and (cmd or super) then
    name = "m"
  end
  -- also Super+H, which hides tracks: it must never clear a step
  if c == 8 and super and not cmd and not alt then
    return false
  end
  if not name then
    -- Ctrl or Super with a letter
    if c >= 1 and c <= 26 then
      name = string.char(c + 96)
      cmd = cmd or not super
    elseif c >= 257 and c <= 282 then
      name = string.char(c - 160)
      cmd, alt = true, true
    elseif c >= 256 + 32 and c < 256 + 127 then
      name = SPECIAL[c - 256] or string.char(c - 256):lower()
      alt = true
    elseif c > 32 and c < 127 then
      name = string.char(c):lower()
    end
  end
  if not name then
    return false
  end
  -- in the middle of a stroke
  if work then
    return name == "delete" or name == "backspace" or name == "x" and cmd
  end
  local function find(...)
    for _, p in ipairs({ ... }) do
      if KEYS[p .. name] then
        return KEYS[p .. name]
      end
    end
  end
  -- the names of the keys in the order of keymap/logic-keys.tsv: ctrl (Super here), alt, shift, cmd
  -- (Ctrl here); some have shift or alt in front of cmd
  local fn = find(
    (super and "ctrl+" or "")
      .. (alt and "alt+" or "")
      .. (shift and "shift+" or "")
      .. (cmd and "cmd+" or "")
  )
  if not fn then
    return false
  end
  -- no step selected here: REAPER's own command. Not those that delete: they would take the region
  -- or the track
  if
    (name == "c" or name == "v" or name == "r")
    and not super
    and not alt
    and not sel
    and not shift
  then
    return false
  end
  fn()
  U.dirty = true
  return true
end

-- in the background: the light, previews that are over, notes from the keyboard
-- -------------------------------------------------------------------------------------------------------------
local function step()
  local time = r.time_precise()
  -- the New Tracks window made a pattern track. Not `track`: that is the one of a region selected
  -- before
  if r.GetExtState("ReaPertinoLive", "StepsNew") == "1" then
    r.DeleteExtState("ReaPertinoLive", "StepsNew", false)
    local t = find_track()
    if t then
      U.front()
      names = {}
      create(nil, nil, t)
      U.dirty = true
    end
  end
  for i = #voices, 1, -1 do
    if time > voices[i][2] then
      r.CF_Preview_Stop(voices[i][1])
      table.remove(voices, i)
    end
  end
  if preview and (preview.tk ~= tk or not P or playing() or not alive(track, "MediaTrack*")) then
    stop_preview()
  end
  -- another project is in front: signature() finishes here first
  if proj ~= r.EnumProjects(-1, "") then
    return
  end
  D.record_step(time)
  listen()
  local t = P and (preview or playing()) and position() or nil
  local s = ""
  if t then
    if P ~= D.lit_for then
      D.lit_for = P
      memo = {}
    end
    for _, row in ipairs(P.rows) do
      local a, b = E.now(P, row, t, memo)
      lamps[row.id] = a and { a, b } or nil
      s = s .. (a or 0) .. ","
    end
    if follow and P.rows[1] and G.pages and G.pages > 1 and not busy() then
      local row = first_row() or P.rows[1]
      local q = lamps[row.id]
      if q then
        page = (q[1] - 1) // G.shown
      end
    end
  elseif next(lamps) then
    lamps = {}
  end
  if s ~= lit then
    lit = s
    U.dirty = true
  end
end
U.run({
  name = "steps",
  title = "Step Sequencer",
  command = "STEPS",
  w = 900,
  h = 300,
  dock = 0,
  draw = draw,
  signature = signature,
  key = key,
  super = true,
  step = step,
})
