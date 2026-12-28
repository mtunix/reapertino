-- The New Tracks window, after the one of Logic 13: kinds of tracks as large tiles, below them the
-- details, at the bottom how many. Ctrl+Alt+N opens and closes it.
-- What it does stands in reapertino_newtracks.lua. Until Create is pressed it changes nothing,
-- neither the project nor what is remembered.
--
-- Keys: Enter creates, Escape closes, the left and right arrows choose the kind, digits go to the
-- number, up and down count it, Tab and Shift+Tab walk through the
-- fields, Space presses the one with the blue ring.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local N = dofile(HERE .. "reapertino_newtracks.lua")
U.em = true
local C, M, K, px = U.c, U.mouse, U.KEY, U.px
local floor, max, min = math.floor, math.max, math.min
local DARK = U.look.variant == "dark13"
local TITLE =
  { inst = "Software Instrument", pattern = "Pattern", audio = "Audio", midi = "External MIDI" }

local o = N.read()
-- the text of the number, and whether the next digit replaces it
local number, marked = "1", true
local focus = "number"
local job -- while tracks are made
-- reapertino_sounds.lua, only when there are favorites in the library or one is chosen
local S
local function count()
  return max(1, min(N.MOST, tonumber(number) or 1))
end

-- sizes in points
-- -----------------------------------------------------------------------------------------------------------
local W, EDGE, TOP, TILE, GAP = 640, 16, 38, 104, 8
-- the line "Details", what stands below it, the last line
local HEAD, BODY, FOOT = TOP + TILE + 8, 152, 48
local WIDE = (W - 2 * EDGE - 3 * GAP) // 4
local HALF = (W - 2 * EDGE - 24) // 2
local function size()
  return W, HEAD + 26 + (o.details and BODY or 0) + FOOT
end

-- parts
-- -----------------------------------------------------------------------------------------------------------------------
-- where the window's content begins: in the middle when somebody has made the window larger
local X, Y = 0, 0
-- the fields in the order of Tab, and what Space does with each
local stops, acts = {}, {}
local function stop(id, act)
  stops[#stops + 1] = id
  acts[id] = act
end
local function x_(v)
  return X + px(v)
end
local function y_(v)
  return Y + px(v)
end
local function ring(id, x, y, w, h, R) -- the blue ring of the field with the keyboard
  if focus ~= id or job then
    return
  end
  local d = max(2, px(2))
  U.box(x - d, y - d, w + 2 * d, h + 2 * d, R + d, C.nt_ring)
end
local function lighter(c, v)
  return { min(255, c[1] + v), min(255, c[2] + v), min(255, c[3] + v) }
end
local function face(c, a, live)
  return live and a.held and a.over and lighter(c, -10) or live and a.over and lighter(c, 9) or c
end
local function button(id, text, x, y, w, h, c, ink, live, act)
  if live then
    stop(id, act)
  end
  ring(id, x, y, w, h, px(6))
  local a = live and U.hit(id, x, y, w, h) or {}
  U.box(x, y, w, h, px(6), face(c, a, live))
  U.text(text, x, y, w, h, 12, ink, "c")
  if a.click then
    act()
  end
end
local function popup(id, text, x, y, w, list, live, tip) -- a button that opens a menu
  local h, R = px(24), px(DARK and 12 or 6)
  live = live ~= false
  local function open()
    U.menu(list(), x, y + h)
  end
  if live then
    stop(id, open)
  end
  ring(id, x, y, w, h, R)
  local a = live and U.hit(id, x, y, w, h, tip) or {}
  U.box(x, y, w, h, R, live and face(C.nt_popup, a, true) or C.nt_button)
  U.text(text, x + px(12), y, w - px(40), h, 12, live and C.nt_text or C.nt_off)
  local q = U.size("updown")
  U.icon("updown", x + w - px(11) - q, y, q, h, live and 0.95 or 0.4)
  if a.press then
    M.held = nil
    open()
  end
end
local function check(id, text, x, y, key, live)
  live = live ~= false
  local b, h = px(14), px(20)
  local w = b + px(7) + U.width(text, 12)
  local by = y + (h - b) // 2
  local function flip()
    o[key] = not o[key]
    U.dirty = true
  end
  if live then
    stop(id, flip)
  end
  ring(id, x, by, b, b, px(4))
  local a = live and U.hit(id, x, y, w, h) or {}
  U.box(
    x,
    by,
    b,
    b,
    px(4),
    not live and C.nt_button or face(o[key] and C.nt_accent or C.nt_check, a, true)
  )
  if o[key] then
    U.icon("nt_tick", x, by, b, b, live and 1 or 0.35)
  end
  U.text(text, x + b + px(7), y, w, h, 12, live and C.nt_text or C.nt_off)
  if a.click then
    flip()
  end
end
local function label(text, x, y)
  U.text(text, x + px(1), y, px(HALF), px(16), 12, C.nt_text)
end

-- menus
-- ------------------------------------------------------------------------------------------------------------------------
local function pick(fn)
  return function()
    fn()
    U.dirty = true
  end
end
local function tick(list, name)
  for _, e in ipairs(list) do
    if e.sub then
      tick(e.sub, name)
    elseif e[1] == name then
      e.on = true
    end
  end
  return list
end
-- the favorites of the library, when its list is there
local function favorites()
  local l = {}
  if not S then
    return l
  end
  for id in pairs(S.favorites()) do
    local e = S.find(id)
    if e then
      l[#l + 1] = e
    end
  end
  table.sort(l, function(a, b)
    local x, y = a.name:lower(), b.name:lower()
    if x ~= y then
      return x < y
    end
    return a.id < b.id
  end)
  for i, e in ipairs(l) do
    l[i] = {
      e.name,
      pick(function()
        o.inst, o.inst_name = "sound:" .. e.id, e.name
      end),
      on = o.inst == "sound:" .. e.id,
    }
  end
  return l
end
local P
local function instruments()
  P = P or dofile(HERE .. "reapertino_plugins.lua")
  local m = {
    { "Empty Channel Strip", pick(function()
      o.inst, o.inst_name = "", ""
    end), on = o.inst
      == "" },
    { "-" },
  }
  local f = favorites()
  if #f > 0 then
    m[#m + 1] = { "Library Favorites", sub = f }
    m[#m + 1] = { "-" }
  end
  local l = P.menu(true, function(e)
    o.inst, o.inst_name = "fx:" .. e.name, e.short
    U.dirty = true
  end)
  for _, e in ipairs(o.inst:find("^fx:") and tick(l, o.inst_name) or l) do
    m[#m + 1] = e
  end
  return m
end
local function inputs()
  local m, l =
    { { "No Input", pick(function()
      o.input = -1
    end), on = o.input < 0 }, { "-" } }, N.inputs(o.stereo)
  -- the audio device is closed, or has none: the first one, as REAPER does it
  if #l == 0 then
    l = { { 0, N.channel_name("Input", 0, o.stereo) } }
  end
  for _, e in ipairs(l) do
    m[#m + 1] = { e[2], pick(function()
      o.input = e[1]
    end), on = o.input == e[1] }
  end
  return m
end
local function outputs()
  local main = N.stack() and N.output_name({ out = "main" }) or "Stereo Out"
  local m = {
    { main, pick(function()
      o.out = "main"
    end), on = o.out == "main" },
    { "No Output (sends only)", pick(function()
      o.out = "none"
    end), on = o.out == "none" },
    { "-" },
  }
  for _, stereo in ipairs({ true, false }) do
    local sub = {}
    for _, e in ipairs(N.outputs(stereo)) do
      sub[#sub + 1] = {
        e[2],
        pick(function()
          o.out, o.out_ch, o.out_stereo = "hw", e[1], stereo
        end),
        on = o.out == "hw" and o.out_ch == e[1] and o.out_stereo == stereo,
      }
    end
    if #sub > 0 then
      m[#m + 1] = { stereo and "Hardware, Stereo" or "Hardware, Mono", sub = sub }
    end
  end
  return m
end
local function destinations()
  local m = {
    { "No Destination", pick(function()
      o.dest, o.dest_name = -1, ""
    end), on = o.dest
      < 0 },
    { "-" },
  }
  local l = N.midi_outputs()
  for _, e in ipairs(l) do
    m[#m + 1] = { e[2], pick(function()
      o.dest, o.dest_name = e[1], e[2]
    end), on = o.dest
      == e[1] }
  end
  if #l == 0 then
    m[#m + 1] = { "No MIDI outputs found", off = true }
  end
  return m
end
local function midi_channels()
  local m = { { "All", pick(function()
    o.channel = 0
  end), on = o.channel == 0 } }
  for i = 1, 16 do
    m[#m + 1] = { tostring(i), pick(function()
      o.channel = i
    end), on = o.channel == i }
  end
  return m
end

-- actions
-- ------------------------------------------------------------------------------------------------------------------------
local function create()
  if job then
    return
  end
  U.say()
  local want = {}
  for k, v in pairs(o) do
    want[k] = v
  end
  -- its list is still being read
  if o.inst:find("^sound:") and N.heavy(o) then
    while S and S.version == 0 and not S.fault do
      if not S.step(0.05) then
        break
      end
    end
  end
  -- shown: something that loads is announced first
  job = N.start(want, count(), S)
  job.shown = not N.heavy(o)
  U.dirty = true
end
local function leave()
  if job then
    N.stop(job)
    U.say(job.fault, true)
    job = nil
    marked, U.dirty = true, true
  else
    U.close()
  end
end
local function choose(k)
  if not job and o.kind ~= k then
    o.kind = k
    U.say()
    U.dirty = true
  end
end
local function turn(d)
  local at
  for i, k in ipairs(N.KINDS) do
    if k == o.kind then
      at = i
    end
  end
  choose(N.KINDS[max(1, min(#N.KINDS, at + d))])
end
local function add(d)
  number, marked = tostring(max(1, min(N.MOST, count() + d))), true
  U.dirty = true
end

-- the window
-- -----------------------------------------------------------------------------------------------------------------------
local function tile(i, k)
  local x, y, w, h, R =
    x_(EDGE + (i - 1) * (WIDE + GAP)), y_(TOP), px(WIDE), px(TILE), px(DARK and 16 or 8)
  local on, a = o.kind == k, job and {} or U.hit("kind_" .. k, x, y, w, h)
  local c, e = C["nt_k_" .. k], max(1, px(1))
  if on then
    if focus == "kind" and not job then
      local d = px(2)
      U.box(x - d, y - d, w + 2 * d, h + 2 * d, R + d, C.nt_ring)
    end
    local b = px(2)
    U.box(x, y, w, h, R, lighter(c, 25))
    U.box(x + b, y + b, w - 2 * b, h - 2 * b, R - b, C.nt_tile)
  else
    U.box(x, y, w, h, R, C.nt_tile_edge)
    U.box(x + e, y + e, w - 2 * e, h - 2 * e, R - e, face(C.nt_tile, a, true))
  end
  U.image("nt_" .. k, x + (w - U.size("nt_" .. k)) // 2, y + px(14))
  U.bold(TITLE[k], x + px(6), y + px(64), w - px(12), px(26), 12, C.nt_text, "c")
  if a.press then
    choose(k)
  end
end
-- the right column: the same for all tracks with sound
local function output(x, y)
  label("Audio Output:", x, y + px(12))
  popup("out", N.output_name(o), x, y + px(32), px(HALF), outputs)
  if o.out == "hw" then
    check("out_up", "Ascending", x, y + px(64), "out_up", count() > 1)
  end
  local n, ly = N.device(), y + px(o.out == "hw" and 84 or 64)
  local text = U.shorten("Device: " .. (n or "none"), 12, px(HALF - 24))
  local w = U.width(text, 12)
  U.text(text, x + px(1), ly, w, px(20), 12, C.nt_dim)
  local ax, q = x + w + px(8), U.size("nt_go")
  local function settings()
    r.Main_OnCommand(40099, 0)
    M.held, M.down = nil, false
    U.dirty = true
  end
  stop("device", settings)
  ring("device", ax, ly + (px(20) - q) // 2, q, q, q // 2 + 1)
  if focus == "device" and not job then
    U.box(ax, ly + (px(20) - q) // 2, q, q, q // 2 + 1, C.nt_details)
  end
  local a = U.hit("device", ax - px(4), ly, q + px(8), px(20), "Open the audio device settings")
  U.icon("nt_go", ax, ly, q, px(20), a.over and 1 or 0.75)
  if a.click then
    settings()
  end
end
local function details(y)
  local a, b, n = x_(EDGE), x_(W - EDGE - HALF), count()
  if o.kind == "audio" then
    label("Audio Input:", a, y + px(12))
    local f, by, h, R = px(30), y + px(32), px(24), px(DARK and 12 or 6)
    local one = r.GetNumAudioInputs() == 1
    local function format()
      if one then
        return
      end
      o.stereo = not o.stereo
      if o.stereo and o.input > 0 then
        o.input = o.input // 2 * 2
      end
      local all = r.GetNumAudioInputs()
      if o.stereo and all > 0 and o.input + 1 >= all then
        o.input = 0
      end
      U.dirty = true
    end
    if not one then
      stop("format", format)
    end
    ring("format", a, by, f, h, R)
    local q = one and {}
      or U.hit(
        "format",
        a,
        by,
        f,
        h,
        o.stereo and "Stereo: click for mono" or "Mono: click for stereo"
      )
    U.box(a, by, f, h, R, face(C.nt_popup, q, not one))
    U.icon(o.stereo and "i_stereo" or "i_mono", a, by, f, h, one and 0.4 or 0.95)
    if q.click then
      format()
    end
    popup("input", N.input_name(o), a + f + px(6), by, px(HALF) - f - px(6), inputs)
    check("input_up", "Ascending", a, y + px(64), "input_up", o.input >= 0 and n > 1)
    -- which inputs, in words
    local w = px(28) + U.width("Ascending", 12)
    local got = N.enough(o, n)
    if o.input >= 0 and n > 1 and o.input_up then
      local s, last = o.stereo and 2 or 1, nil
      last = o.input + (max(1, got) - 1) * s
      U.text(
        got < n and ("only %d %s an input"):format(got, got == 1 and "track gets" or "tracks get")
          or "to " .. N.channel_name("Input", last, o.stereo),
        a + w,
        y + px(64),
        px(HALF) - w,
        px(20),
        12,
        got < n and C.nt_warn or C.nt_dim
      )
    end
    check("audio_library", "Open Library", a, y + px(84), "audio_library")
    check("monitor", "Input Monitoring", a, y + px(104), "monitor", o.input >= 0)
    check("arm", "Record Enable", a, y + px(124), "arm", o.input >= 0)
    output(b, y)
  elseif o.kind == "midi" then
    label("MIDI Destination:", a, y + px(12))
    popup(
      "dest",
      o.dest < 0 and "No Destination" or o.dest_name,
      a,
      y + px(32),
      px(HALF),
      destinations
    )
    label("MIDI Channel:", b, y + px(12))
    popup(
      "channel",
      o.channel == 0 and "All" or tostring(o.channel),
      b,
      y + px(32),
      px(HALF),
      midi_channels,
      o.dest >= 0
    )
    check(
      "channel_up",
      "Ascending",
      b,
      y + px(64),
      "channel_up",
      o.dest >= 0 and o.channel > 0 and n > 1
    )
  else
    label("Instrument:", a, y + px(12))
    popup(
      "inst",
      o.inst == "" and "Empty Channel Strip" or o.inst_name,
      a,
      y + px(32),
      px(HALF),
      instruments
    )
    check("library", "Open Library", a, y + px(64), "library")
    output(b, y)
  end
end
local function footer(y)
  local h, my = px(24), y + px(FOOT - 24) // 2
  local cw, right = px(80), x_(W - EDGE)
  if job then
    local text = (
      job.waiting and "Waiting for its project"
      or N.heavy(o) and "Loading " .. o.inst_name
      or "Creating tracks"
    )
      .. " ("
      .. min(job.n, job.done + 1)
      .. " of "
      .. job.n
      .. ")…"
    local w = right - 2 * cw - px(8 + 20) - x_(EDGE)
    U.text(text, x_(EDGE), my - px(3), w, px(18), 12, C.nt_text)
    U.box(x_(EDGE), my + px(18), w, px(4), px(2), C.nt_button)
    U.box(x_(EDGE), my + px(18), max(px(4), w * job.done // job.n), px(4), px(2), C.nt_accent)
  else
    local s, fw = "Number of tracks to create:", px(44)
    local lw = U.width(s, 12)
    local x = x_(268) - (lw + px(8) + fw) // 2
    U.text(s, x, my, lw, h, 12, C.nt_text)
    local fx, on = x + lw + px(8), focus == "number"
    stop("number", function() end)
    ring("number", fx, my, fw, h, px(6))
    if not on then
      U.box(fx - 1, my - 1, fw + 2, h + 2, px(6) + 1, C.nt_check)
    end
    U.box(fx, my, fw, h, px(6), C.nt_field)
    -- measured: at 100% the 1 stands left in its width
    local a, tw = U.hit("number", fx - px(2), my, fw + px(4), h), U.width(number, 12)
    local tx = fx + (fw - tw) // 2 + (number == "1" and px(1) == 1 and 1 or 0)
    if on and marked and number ~= "" then
      U.rect(tx - px(1), my + px(5), tw + px(2), h - px(10), C.nt_mark)
    end
    U.text(number, tx, my, fw, h, 12, C.nt_text)
    if on and not marked then
      U.rect(
        tx + tw + (number == "" and 0 or px(1)),
        my + px(6),
        max(1, px(1)),
        h - px(12),
        C.nt_text
      )
    end
    if a.press then
      focus, marked = "number", true
    end
    if a.wheel then
      add(U.take_wheel() > 0 and 1 or -1)
    end
  end
  button(
    "cancel",
    job and "Stop" or "Cancel",
    right - 2 * cw - px(8),
    my,
    cw,
    h,
    C.nt_button,
    C.nt_text,
    true,
    leave
  )
  button(
    "create",
    "Create",
    right - cw,
    my,
    cw,
    h,
    job and C.nt_button or C.nt_accent,
    job and C.nt_off or { 255, 255, 255 },
    not job,
    create
  )
end
local function draw()
  local w, h = size()
  X, Y = max(0, (U.w - px(w)) // 2), max(0, (U.h - px(h)) // 2)
  stops, acts = {}, {}
  U.rect(0, 0, U.w, U.h, C.nt_back)
  U.bold(
    count() > 1 and "Create New Tracks" or "Create New Track",
    X,
    Y + px(4),
    px(W),
    px(30),
    13,
    C.nt_text,
    "c"
  )
  -- a message lies over the details: it gets the mouse first
  if U.said() then
    U.note_hit(y_(h - FOOT))
  end
  stop("kind", function() end)
  for i, k in ipairs(N.KINDS) do
    tile(i, k)
  end
  local hy = y_(HEAD)
  local function flip()
    o.details = not o.details
    U.dirty = true
  end
  stop("details", flip)
  local tw = px(20) + U.width("Details", 12)
  ring("details", x_(EDGE - 2), hy + px(4), tw + px(4), px(18), px(4))
  if focus == "details" and not job then
    U.box(x_(EDGE - 2), hy + px(4), tw + px(4), px(18), px(4), C.nt_back)
  end
  local a = job and {} or U.hit("details", x_(EDGE - 2), hy, tw + px(8), px(26))
  U.icon(o.details and "down" or "right", x_(EDGE), hy, px(12), px(26), a.over and 1 or 0.8)
  U.text("Details", x_(EDGE + 20), hy, px(80), px(26), 12, C.nt_text)
  if a.click then
    flip()
  end
  if o.details then
    U.rect(0, y_(HEAD + 26), U.w, px(BODY), C.nt_details)
    -- nothing can be changed while it loads
    if job then
      U.clip(-9, -9, 1, 1)
    end
    details(y_(HEAD + 26))
    U.clip()
    if job then
      U.rect(0, y_(HEAD + 26), U.w, px(BODY), C.nt_details, 0.5)
    end
  end
  footer(y_(h - FOOT))
  U.note_draw()
  local e = max(1, px(1))
  for _, q in ipairs({ { 0, 0, U.w, e }, { 0, U.h - e, U.w, e }, { 0, 0, e, U.h }, {
    U.w - e,
    0,
    e,
    U.h,
  } }) do
    U.rect(q[1], q[2], q[3], q[4], C.nt_tile_edge)
  end
  -- the field with the ring has gone
  if not acts[focus] then
    focus = "number"
  end
end

local function key(c)
  if c == K.escape or U.own_key(c, "NEW_TRACKS") then
    if U.said() and c == K.escape then
      U.say()
    else
      leave()
    end
    return true
  end
  if job then
    return true
  end
  local cap = floor(gfx.mouse_cap)
  if c == K.enter then
    create()
  elseif c == 9 then
    local at = 1
    for i, s in ipairs(stops) do
      if s == focus then
        at = i
      end
    end
    if number == "" then
      number = "1"
    end
    focus = stops[(at - 1 + (cap & 8 ~= 0 and -1 or 1)) % #stops + 1]
    marked = true
  elseif c == K.left then
    turn(-1)
  elseif c == K.right then
    turn(1)
  elseif c >= 48 and c <= 57 and cap & 20 == 0 then
    if focus ~= "number" then
      focus, marked = "number", true
    end
    local s = marked and "" or number
    s = tostring(floor(tonumber(s .. string.char(c))))
    number, marked = s == "0" and "" or tonumber(s) > N.MOST and tostring(N.MOST) or s, false
  elseif (c == 8 or c == K.delete) and focus == "number" then
    number, marked = marked and "" or number:sub(1, -2), false
  elseif c == K.up or c == K.down then
    if focus == "number" then
      add(c == K.up and 1 or -1)
    elseif ({ inst = 1, input = 1, out = 1, dest = 1, channel = 1 })[focus] then
      acts[focus]()
    end
  elseif c == 32 and acts[focus] then
    acts[focus]()
  end
  return true
end

local function step()
  if job then
    -- the window has to be painted once before something loads
    if not job.shown then
      job.shown = true
      return
    end
    local was = job.waiting
    if N.step(job) then
      if not (was and job.waiting) then
        U.dirty = true
      end
      return
    end
    -- the next digit is a new number
    local j = job
    job = nil
    marked, U.dirty = true, true
    if j.fault then
      U.say(j.fault, true)
    else
      N.write(o)
      if not j.none then
        N.after(o)
      end
      U.close()
    end
  -- the list of the last time is enough, the search for new sounds is the library's
  elseif S and S.version == 0 then
    S.step(0.004)
  elseif S == nil then
    local f = io.open(r.GetResourcePath() .. "/Data/ReaPertino/favorites.txt")
    S = false
    if f then
      f:close()
    end
    if f or o.inst:find("^sound:") then
      S = dofile(HERE .. "reapertino_sounds.lua")
      if not next(S.favorites()) and not o.inst:find("^sound:") then
        S = false
      else
        S.scan(true)
      end
    end
  end
end
-- ended while it loads
r.atexit(function()
  if job then
    N.stop(job)
  end
end)
local function signature()
  return table.concat(
    { N.output_name(o), N.device() or "", r.GetNumAudioInputs(), r.GetNumAudioOutputs() },
    "|"
  )
end
U.run({
  name = "newtracks",
  title = "New Tracks",
  command = "NEW_TRACKS",
  dialog = true,
  size = size,
  draw = draw,
  signature = signature,
  key = key,
  step = step,
})
