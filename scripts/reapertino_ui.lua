-- Toolkit of the panels (inspector, library): a window in a docker, drawn with REAPER's own gfx
-- functions, so nothing has to be installed.
--
-- How it works: a panel gives one function that draws everything and answers the mouse in the same
-- pass. Widgets have an id (any string). That pass runs when
-- the mouse or keyboard did something or when the panel's "signature" (a text with all values it
-- shows) changed, never just because time went by. It draws into a
-- picture; level meters are the only thing that is drawn on top of it at every step. So a panel at
-- rest costs next to nothing.
--
-- All sizes are pixels at 100%, U.px() turns them into real ones. Pictures and colours come from
-- the folder "panels" (panels/build.py), one set per look.
-- Every change of the project is one undo step with a name. The keyboard belongs to REAPER: after a
-- click the focus goes back to where it was, except while
-- a text is typed.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local U = { look = dofile(HERE .. "panels/look.lua"), k = 1, w = 0, h = 0 }
U.c = U.look.colour
local C = U.c
local floor, max, min = math.floor, math.max, math.min
-- gfx pictures: the sheet with all pictures, the page we draw on
local SHEET, PAGE = 1, 2

function U.px(v)
  return floor(v * U.k + 0.5)
end
local px = U.px

-- drawing
-- ---------------------------------------------------------------------------------------------------------------
function U.set(c, a)
  gfx.set(c[1] / 255, c[2] / 255, c[3] / 255, a or 1)
end
local set = U.set
function U.rect(x, y, w, h, c, a)
  if w > 0 and h > 0 then
    set(c, a)
    gfx.rect(x, y, w, h, 1)
  end
end
-- how much of each pixel in a round corner is covered, counted once per radius
local corners = {}
local function corner(R)
  local m = corners[R]
  if m then
    return m
  end
  m = {}
  for y = 0, R - 1 do
    for x = 0, R - 1 do
      local n = 0
      for a = 0, 7 do
        for b = 0, 7 do
          local dx, dy = R - (x + (a + 0.5) / 8), R - (y + (b + 0.5) / 8)
          if dx * dx + dy * dy <= R * R then
            n = n + 1
          end
        end
      end
      if n > 0 then
        m[#m + 1] = { x, y, n / 64 }
      end
    end
  end
  corners[R] = m
  return m
end
-- a filled box with round corners; which: nil all, "top", "bottom", "left", "right"
function U.box(x, y, w, h, R, c, a, which)
  R = min(R, w // 2, h // 2)
  a = a or 1
  if R < 1 then
    return U.rect(x, y, w, h, c, a)
  end
  local tl, tr, bl, br =
    which ~= "bottom" and which ~= "right",
    which ~= "bottom" and which ~= "left",
    which ~= "top" and which ~= "right",
    which ~= "top" and which ~= "left"
  set(c, a)
  gfx.rect(x + R, y, w - 2 * R, h, 1)
  gfx.rect(x, y + R, R, h - 2 * R, 1)
  gfx.rect(x + w - R, y + R, R, h - 2 * R, 1)
  if not tl then
    gfx.rect(x, y, R, R, 1)
  end
  if not tr then
    gfx.rect(x + w - R, y, R, R, 1)
  end
  if not bl then
    gfx.rect(x, y + h - R, R, R, 1)
  end
  if not br then
    gfx.rect(x + w - R, y + h - R, R, R, 1)
  end
  for _, p in ipairs(corner(R)) do
    gfx.a = a * p[3]
    if tl then
      gfx.rect(x + p[1], y + p[2], 1, 1, 1)
    end
    if tr then
      gfx.rect(x + w - 1 - p[1], y + p[2], 1, 1, 1)
    end
    if bl then
      gfx.rect(x + p[1], y + h - 1 - p[2], 1, 1, 1)
    end
    if br then
      gfx.rect(x + w - 1 - p[1], y + h - 1 - p[2], 1, 1, 1)
    end
  end
end
-- a picture of the sheet. n: frame of a knob, from 0. alpha: how strong. The pictures are white, or
-- have their own colours
function U.art(name)
  return U.look.art[U.sheet][name]
end
function U.size(name)
  local a = U.art(name)
  return a[3], a[4]
end
function U.image(name, x, y, alpha, n)
  local a = U.art(name)
  if not a then
    return
  end
  n = max(0, min(a[5] - 1, n or 0))
  gfx.a, gfx.mode = alpha or 1, 0
  gfx.blit(
    SHEET,
    1,
    0,
    a[1] + n % a[6] * a[3],
    a[2] + n // a[6] * a[4],
    a[3],
    a[4],
    floor(x),
    floor(y),
    a[3],
    a[4]
  )
end
function U.icon(name, x, y, w, h, alpha) -- in the middle of a box
  local a = U.art(name)
  if a then
    U.image(name, x + (w - a[3]) // 2, y + (h - a[4]) // 2, alpha)
  end
end

-- a white picture in a colour, on a background of one flat colour
function U.tinted(name, x, y, c, back)
  local a = U.art(name)
  if not a then
    return
  end
  U.image(name, x, y)
  local m, d = {}, {}
  for i = 1, 3 do
    m[i] = (c[i] - back[i]) / (255 - back[i])
    d[i] = (back[i] + 0.5) / 255 * (1 - m[i])
  end
  gfx.a = 1
  gfx.muladdrect(floor(x), floor(y), a[3], a[4], m[1], m[2], m[3], 1, d[1], d[2], d[3], 0)
end

-- the colour of a track icon, the same rule as in the track list (tile_color in
-- theme/parts/symbols.py): a dark track colour is made stronger, only then white is mixed in
function U.track_ink(c)
  local lum = 0.299 * c[1] + 0.587 * c[2] + 0.114 * c[3] + 0.01
  local gain = math.max(1, math.min(148 / lum, 255 / (math.max(c[1], c[2], c[3]) + 0.01), 4))
  lum = lum * gain
  local mix, o = lum < 148 and (148 - lum) / (255 - lum) or 0, {}
  for i = 1, 3 do
    o[i] = math.min(255, c[i] * gain * (1 - mix) + 255 * mix)
  end
  return o
end

-- text
-- ------------------------------------------------------------------------------------------------------------------
-- U.em = true: sizes as in the theme and in Logic, letters of 11 pixels are as large as in the
-- mixer. Without it a size is the height of the whole line, about a fifth smaller
local FONT = { [7] = 8, [8] = 7, [9] = 1, [10] = 2, [11] = 3, [12] = 4, [13] = 5, [14] = 6 }
local widths, shorts, entries = {}, {}, 0
local function font(size)
  gfx.setfont(FONT[size])
end
local function forget()
  widths, shorts, entries = {}, {}, 0
end
function U.width(s, size)
  local key = size .. s
  local w = widths[key]
  if not w then
    if entries > 4000 then
      forget()
    end
    font(size)
    w = gfx.measurestr(s)
    widths[key] = w
    entries = entries + 1
  end
  return w
end
function U.shorten(s, size, w) -- "Plucked Nylon G…"
  if U.width(s, size) <= w then
    return s
  end
  -- a name out of an old MIDI file, utf8.codes stops at it
  if not utf8.len(s) then
    s = s:gsub("[\x80-\xFF]", "?")
  end
  local key = size .. "/" .. w .. "/" .. s
  if shorts[key] then
    return shorts[key]
  end
  local cut = {}
  for p in utf8.codes(s, true) do
    cut[#cut + 1] = p
  end
  local a, b = 0, #cut - 1
  while a < b do
    local m = (a + b + 1) // 2
    if U.width(s:sub(1, cut[m + 1] - 1):gsub("%s+$", "") .. "…", size) <= w then
      a = m
    else
      b = m - 1
    end
  end
  local o = a > 0 and s:sub(1, cut[a + 1] - 1):gsub("%s+$", "") .. "…" or ""
  if entries > 4000 then
    forget()
  end
  shorts[key] = o
  entries = entries + 1
  return o
end
-- one line in the middle of a box's height. how: nil left, "c" centred, "r" right
function U.text(s, x, y, w, h, size, c, how, alpha)
  s = tostring(s):gsub("[\r\n]", " ")
  s = U.shorten(s, size, w)
  if s == "" then
    return 0
  end
  local tw = U.width(s, size)
  font(size)
  set(c, alpha)
  local th = gfx.texth
  gfx.x = how == "c" and x + (w - tw) // 2 or how == "r" and x + w - tw or x
  gfx.y = y + (h - th) // 2
  gfx.drawstr(s)
  return tw
end

-- there is no bold font: the letters get half a pixel more
function U.bold(s, x, y, w, h, size, c, how)
  U.text(s, x, y, w, h, size, c, how)
  return U.text(s, x + 1, y, w, h, size, c, how, 0.5)
end

-- mouse
-- -----------------------------------------------------------------------------------------------------------------
-- M.over: the box under the mouse; M.held: the id that was pressed and is not released yet
local M = { x = -1, y = -1, wheel = 0, hwheel = 0 }
local note -- the message that is shown now
U.mouse = M
local clip -- the part of the window that answers, {x, y, w, h}
function U.clip(x, y, w, h)
  clip = x and { x, y, w, h } or nil
end
local function inside(x, y, w, h)
  if M.y >= y and M.y < y + h and M.x >= x and M.x < x + w then
    if
      U.pop
      and not U.pop.drawing
      and U.pop.x
      and M.x >= U.pop.x
      and M.x < U.pop.x + U.pop.w
      and M.y >= U.pop.y
      and M.y < U.pop.y + U.pop.h
    then
      return false
    end
    return not clip
      or M.x >= clip[1] and M.x < clip[1] + clip[3] and M.y >= clip[2] and M.y < clip[2] + clip[4]
  end
  return false
end
U.inside = inside
-- answers for one box: over; press (the moment it goes down); held; click (released on it without a
-- drag); double; right; dx, dy since the press; tip = help text
local NONE = {}
function U.hit(id, x, y, w, h, tip)
  local over = inside(x, y, w, h) and (not M.held or M.held == id)
  if not over and M.held ~= id then
    return NONE
  end
  local a = { over = over }
  if over then
    M.over = id
    if tip then
      U.tip(id, tip)
    end
  end
  if over and M.pressed and not M.taken then
    M.held, M.taken, M.sx, M.sy, M.moved = id, true, M.x, M.y, false
    a.press = true
    a.double = M.last_id == id
      and M.now - (M.last_time or 0) - min(0.4, M.gap) < 0.4
      and math.abs(M.x - M.last_x) + math.abs(M.y - M.last_y) < px(6)
    -- an Alt-click is complete in itself
    M.last_id, M.last_time, M.last_x, M.last_y = (a.double or M.alt) and "" or id, M.now, M.x, M.y
  end
  if over and M.right and not M.taken then
    a.right, M.taken = true, true
  end
  if M.held == id then
    a.held, a.dx, a.dy = true, M.x - M.sx, M.y - M.sy
    -- two short drags are no double-click
    if math.abs(a.dx) + math.abs(a.dy) >= px(4) then
      M.moved, M.last_id = true, ""
    end
    a.moved = M.moved
    if M.released then
      a.release = true
      a.click = over and not M.moved
      M.done = true
    end
  end
  if over and M.wheel ~= 0 then
    a.wheel = M.wheel
  end
  return a
end
function U.take_wheel()
  local w = M.wheel
  M.wheel = 0
  return w
end

-- help text after a moment of rest, as REAPER shows it
local tip = {}
-- REAPER needs up to half a second to take a text away, and as long as it lies there it catches
-- every click. One that gets another text first is out of the way at once
local function hide_tip()
  local x, y = r.GetMousePosition()
  r.TrackCtl_SetToolTip(" ", x + 14, y + 18, true)
  r.TrackCtl_SetToolTip("", x + 14, y + 18, true)
  tip.shown = nil
end
function U.tip(id, text)
  if tip.id ~= id then
    if tip.shown then
      hide_tip()
    end
    tip = { id = id, text = text, since = M.now }
  else
    tip.text = text
  end
  tip.seen = true
end
-- drawn: the page was painted in this round. Only then it is known whether the mouse still is where
-- the text belongs
local function show_tip(drawn)
  if drawn then
    if not tip.seen then
      if tip.shown then
        hide_tip()
      end
      tip = {}
    end
    tip.seen = nil
  end
  if not tip.id then
    return
  end
  if M.held or U.edit or U.pop then
    if tip.shown then
      hide_tip()
    end
    tip.since = M.now
    return
  end
  -- it may lie over what the mouse is going to
  local x, y = r.GetMousePosition()
  if tip.shown and math.abs(x - tip.x) + math.abs(y - tip.y) > 3 then
    hide_tip()
    tip.since = M.now
  end
  if not tip.shown and M.now - tip.since > 0.7 then
    tip.x, tip.y, tip.shown = x, y, true
    -- at the lower edge of the screen REAPER would push it up, onto the mouse: there it stands above
    local _, lines = tip.text:gsub("\n", "")
    local tall, _, top, _, low =
      px(20 * (lines + 1) + 8), r.my_getViewport(0, 0, 0, 0, x, y, x + 1, y + 1, false)
    r.TrackCtl_SetToolTip(
      tip.text,
      x + 14,
      top < low and y + 18 + tall > low and y - tall or y + 18,
      true
    )
  end
end

-- keyboard: the line that is typed in
-- ------------------------------------------------------------------------------------
-- U.edit = {id, text, at (cursor, in bytes), all (everything marked), live (called at every
-- change), done (called with the text), stop}
-- a text that is not UTF-8 (a lyric or a name out of an old MIDI file) as such: its odd bytes are read as Latin-1
function U.utf8(s)
  if utf8.len(s) then
    return s
  end
  local o, i = {}, 1
  while i <= #s do
    local ok, bad = utf8.len(s, i)
    if ok then
      o[#o + 1] = s:sub(i)
      break
    end
    o[#o + 1] = s:sub(i, bad - 1) .. utf8.char(s:byte(bad))
    i = bad + 1
  end
  return table.concat(o)
end
-- the line went away while somebody typed: what still comes, up to a pause, a click, Enter or
-- Escape, is no command for REAPER
local hush
function U.type(id, text, done, live)
  text = U.utf8(text)
  hush = nil
  U.edit =
    { id = id, text = text, at = #text, all = #text > 0, done = done, live = live, fresh = true }
  U.dirty = true
  gfx.setcursor(0)
end
local function finish(ok)
  local e = U.edit
  if not e then
    return
  end
  U.edit = nil
  U.dirty = true
  if ok and e.done then
    e.done(e.text)
  elseif not ok and e.stop then
    e.stop()
  end
end
U.finish = finish -- ends the typing: true = the text counts
local LEFT, RIGHT, UP, DOWN, HOME, END, DEL =
  1818584692, 1919379572, 30064, 1685026670, 1752132965, 6647396, 6579564
U.KEY = {
  left = LEFT,
  right = RIGHT,
  up = UP,
  down = DOWN,
  enter = 13,
  escape = 27,
  pageup = 1885828464,
  pagedown = 1885824110,
  delete = DEL,
}
local function key(c)
  local e = U.edit
  if not e then
    return false
  end
  U.dirty = true
  -- the owner wants this one, for example the arrows of a list
  if e.keys and e.keys(c) then
    return true
  end
  local before, after = e.text:sub(1, e.at), e.text:sub(e.at + 1)
  local function put(a, b)
    e.text, e.at, e.all = a .. b, #a, false
    if e.live then
      e.live(e.text)
    end
  end
  if c == 13 then
    finish(true)
  elseif c == 27 then
    finish(false)
  elseif c == 8 then
    if e.all then
      put("", "")
    elseif e.at > 0 then
      put(before:sub(1, (utf8.offset(before, -1) or 1) - 1), after)
    end
  elseif c == DEL then
    if e.all then
      put("", "")
    elseif after ~= "" then
      put(before, after:sub(utf8.offset(after, 2) or #after + 1))
    end
  elseif c == LEFT then
    e.at = e.all and 0 or e.at > 0 and utf8.offset(before, -1) - 1 or 0
    e.all = false
  elseif c == RIGHT then
    e.at = e.all and #e.text
      or after ~= "" and e.at + (utf8.offset(after, 2) or #after + 1) - 1
      or e.at
    e.all = false
  elseif c == HOME then
    e.at, e.all = 0, false
  elseif c == END then
    e.at, e.all = #e.text, false
  elseif c == 1 then
    e.all = #e.text > 0 -- Ctrl+A
  else
    -- characters above 255 come as "u" and the number
    local u = c >> 24 == 117 and c & 0xFFFFFF or c
    if u >= 32 and u ~= 127 and u < 0x110000 and (c < 256 or c >> 24 == 117) then
      if e.all then
        put(utf8.char(u), "")
      else
        put(before .. utf8.char(u), after)
      end
    end
  end
  return true
end
-- the line itself: draws the text that is typed, with cursor. true when this id is being typed in
function U.typing(id, x, y, w, h, size, c, how)
  local e = U.edit
  if not e or e.id ~= id then
    return false
  end
  e.seen = true
  e.x, e.y, e.w, e.h = x, y, w, h
  local tw = U.width(e.text, size)
  local at = U.width(e.text:sub(1, e.at), size)
  local ox = how == "c" and max(0, (w - tw) // 2) or how == "r" and max(0, w - tw - px(1)) or 0
  if tw > w then
    ox = -max(0, min(tw - w + px(2), at - w // 2))
  end
  font(size)
  local th = gfx.texth
  local ty = y + (h - th) // 2
  if e.all then
    local a, b = max(x, x + ox), min(x + w, x + ox + tw)
    U.rect(a, ty, b - a, th, C.accent, 0.75)
  end
  set(c)
  gfx.x, gfx.y = x + ox, ty
  if tw > w then -- too long: only whole characters that fit
    local a, b = 1, #e.text
    for p, _ in utf8.codes(e.text, true) do
      local q = U.width(e.text:sub(1, p - 1), size) + ox
      if q < 0 then
        a = nil
      elseif not a then
        a = p
        gfx.x = x + q
      end
      if q > w - px(8) then
        b = p - 1
        break
      end
    end
    gfx.drawstr(e.text:sub(a or 1, b))
  else
    gfx.drawstr(e.text)
  end
  if not e.all then
    U.rect(x + ox + at, ty, max(1, px(1)), th, C.text)
  end
  return true
end

-- menus
-- -----------------------------------------------------------------------------------------------------------------
-- list: {"-"} or {text, function, on = tick, off = grey, sub = list}. Opens at x, y of the window, or at the mouse
-- an entry without text would count as a line and shift the numbers of all that follow
local function plain(s)
  s = tostring(s):gsub("[|\r\n]", " "):gsub("&", "&&")
  if s:match("^%s*[#!<>]") or not s:find("%S") then
    s = "\u{200B}" .. s
  end
  return s
end
function U.menu(list, x, y)
  local fns = {}
  local function text(l)
    local o, gap = {}, false
    for _, e in ipairs(l) do
      if e[1] == "-" then
        gap = #o > 0
      elseif not e.sub or #e.sub > 0 then
        local t = (e.on and "!" or "") .. (e.off and "#" or "")
        if gap then
          o[#o] = o[#o] .. "|"
          gap = false
        end
        if e.sub then
          local inner = text(e.sub)
          o[#o + 1] = ">" .. t .. plain(e[1])
          for _, q in ipairs(inner) do
            o[#o + 1] = q
          end
          -- "<" in front of the last entry closes the menu; when that is itself the end of a menu
          -- inside, a "<" of its own does, which shows nothing and has no number
          if inner[#inner]:sub(1, 1) == "<" then
            o[#o + 1] = "<"
          else
            o[#o] = "<" .. o[#o]
          end
        else
          fns[#fns + 1] = e[2] or false
          o[#o + 1] = t .. plain(e[1])
        end
      end
    end
    return o
  end
  local s = table.concat(text(list), "|")
  gfx.x, gfx.y = x or gfx.mouse_x, y or gfx.mouse_y
  local n = floor(gfx.showmenu(s))
  M.held, M.down, U.dirty = nil, false, true -- the button went up inside the menu
  if n > 0 and fns[n] then
    fns[n]()
  end
  return n > 0
end

-- a small window inside the panel, over everything else: U.pop = {w, h, draw}. A click beside it closes it
function U.popup(x, y, w, h, draw)
  U.pop = {
    x = max(px(4), min(x, U.w - w - px(4))),
    y = max(px(4), min(y, U.h - h - px(4))),
    w = w,
    h = h,
    draw = draw,
    fresh = true,
  }
  U.dirty = true
end
local function draw_pop()
  local p = U.pop
  if not p then
    return
  end
  if
    M.pressed
    and not p.fresh
    and not (M.x >= p.x and M.x < p.x + p.w and M.y >= p.y and M.y < p.y + p.h)
  then
    U.pop = nil
    U.dirty = true
    return
  end
  p.fresh, p.drawing = false, true
  clip = nil
  U.box(p.x - 1, p.y - 1, p.w + 2, p.h + 2, px(8), { 0, 0, 0 }, 0.6)
  U.box(p.x, p.y, p.w, p.h, px(7), C.card)
  p.draw(p.x, p.y, p.w, p.h)
  p.drawing = false
end

-- a message at the lower edge of the panel
-- ----------------------------------------------------------------------------------
-- U.say(text, bad, seconds) shows it for a while, U.say() takes it away. A panel calls
-- U.note_hit(bottom) before everything that the message may cover and
-- U.note_draw() after it
function U.say(text, bad, seconds)
  note = text and { text = text, bad = bad, till = r.time_precise() + (seconds or 12) } or nil
  U.dirty = true
end
function U.said()
  return note ~= nil
end
function U.wrap(text, size, w, most) -- into lines
  local o, l = {}, ""
  for word in text:gmatch("%S+") do
    local q = l == "" and word or l .. " " .. word
    if l ~= "" and U.width(q, size) > w then
      o[#o + 1] = l
      l = word
    else
      l = q
    end
  end
  o[#o + 1] = l
  if #o > most then
    o[most] = o[most] .. " …"
    for i = #o, most + 1, -1 do
      o[i] = nil
    end
  end
  return o
end
function U.note_hit(bottom) -- returns its upper edge
  if not note then
    return bottom
  end
  local x, w = px(8), U.w - px(16)
  local l = U.wrap(note.text, 11, w - px(36), 6)
  local h = #l * px(15) + px(10)
  local y = bottom - h - px(6)
  note.x, note.y, note.w, note.h, note.lines = x, y, w, h, l
  if U.hit("note", x, y, w, h, "Click to close").click then
    U.say()
  end
  return y - px(2)
end
function U.note_draw()
  local n = note
  if not n or not n.lines then
    return
  end
  U.box(n.x - 1, n.y - 1, n.w + 2, n.h + 2, px(7), { 0, 0, 0 }, 0.5)
  U.box(n.x, n.y, n.w, n.h, px(6), C.card)
  U.rect(n.x, n.y + px(6), px(2), n.h - px(12), n.bad and C.latch or C.accent)
  U.icon("i_info", n.x + px(5), n.y, px(18), n.h, 0.8)
  for i, t in ipairs(n.lines) do
    U.text(t, n.x + px(28), n.y + px(5) + (i - 1) * px(15), n.w - px(36), px(15), 11, C.text)
  end
end

-- undo
-- ------------------------------------------------------------------------------------------------------------------
-- one undo step, also when fn fails; fn returns false when nothing changed
function U.change(name, fn, flags)
  r.Undo_BeginBlock2(0)
  r.PreventUIRefresh(1)
  local ok, res = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  if ok and res == false then
    r.Undo_EndBlock2(0, "", 0)
  else
    r.Undo_EndBlock2(0, "ReaPertino: " .. name, flags or -1)
  end
  r.UpdateArrange()
  U.dirty = true
  if not ok then
    error(res, 0)
  end
end

-- meters
-- ----------------------------------------------------------------------------------------------------------------
-- dB -> place from the bottom (0..1), divided like Logic's scale: wide steps down to -24, then narrower
local SCALE = { { 0, 1 }, { -24, 0.467 }, { -50, 0.084 }, { -60, 0 } }
function U.level(db)
  if db >= 0 then
    return 1
  elseif db <= -60 then
    return 0
  end
  for i = 2, #SCALE do
    local a, b = SCALE[i - 1], SCALE[i]
    if db >= b[1] then
      return b[2] + (a[2] - b[2]) * (db - b[1]) / (a[1] - b[1])
    end
  end
  return 0
end
-- the colours of the bars, as in the mixer: orange at 0 dB, then yellow, green from -14 dB. {from,
-- to (rows from the bottom), colour}, rows of one colour together
local ramps = {}
local function ramp(h)
  local o = ramps[h]
  if o then
    return o
  end
  o = {}
  ramps[h] = o
  local function mix(a, b, t)
    return { a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t, a[3] + (b[3] - a[3]) * t }
  end
  local full, warm, sun, d =
    floor(U.level(-13.6) * h), floor(U.level(-4.3) * h), floor(U.level(-1.9) * h), nil
  o[1] = { 0, full, C.green }
  for q = full, h - 1 do
    d = q < warm and mix(C.green, C.yellow, (q - full) / max(1, warm - full))
      or q < sun and C.yellow
      or mix(C.yellow, C.top, (q - sun) / max(1, h - 1 - sun))
    if d == o[#o][3] then
      o[#o][2] = q + 1
    else
      o[#o + 1] = { q, q + 1, d }
    end
  end
  return o
end
local meters = {}
-- registers a level meter: two bars of a width, a gap between them; read() returns left, right in
-- dB. top: rows above it are covered by something else
function U.meter(id, x, y, bar, gap, h, read, top)
  meters[#meters + 1] =
    { id = id, x = x, y = y, bar = bar, gap = gap, h = h, read = read, top = top or y }
end
-- a gain reduction meter: a bar that grows from the right; read() returns the reduction in dB (0 to 24)
function U.reduction(id, x, y, w, h, read, top)
  meters[#meters + 1] =
    { id = id, x = x, y = y, w = w, h = h, read = read, top = top or y, gr = true }
end
-- what each meter shows now: levels fall slowly, the peak line stays a moment
local fall = {}
local function step_meters() -- true when something moved
  local moved, now = false, M.now
  for _, m in ipairs(meters) do
    local s = fall[m.id]
    if not s then
      s = { -150, -150, -150, -150, 0, 0 }
      fall[m.id] = s
    end
    if m.gr then
      local v = max(m.read(), (s.v or 0) - 24 * (now - (s.t or now)))
      if v < 0.1 then
        v = 0
      end
      local n = floor(min(1, v / 24) * m.w + 0.5)
      s.v = v
      if n ~= s.n then
        s.n, moved = n, true
      end
      goto next
    end
    for i, v in ipairs({ m.read() }) do
      local was = s[i]
      local new = max(v, was - 60 * (now - (s.t or now)))
      if new < -60 then
        new = -150
      end
      if v >= s[i + 2] then
        s[i + 2], s[i + 4] = v, now
      elseif now - s[i + 4] > 1.2 then
        s[i + 2] = -150
      end
      s[i] = new
      local n1, n2 = floor(U.level(new) * m.h + 0.5), floor(U.level(s[i + 2]) * m.h + 0.5)
      if n1 ~= s["n" .. i] or n2 ~= s["p" .. i] then
        s["n" .. i], s["p" .. i], moved = n1, n2, true
      end
    end
    ::next::
    s.t = now
    m.s = s
  end
  return moved
end
local function draw_meters()
  if U.pop then
    return
  end
  local low = note and note.y or U.h -- a message lies over them
  for _, m in ipairs(meters) do
    local s = m.s
    local function piece(x, y1, y2, w, c)
      y1, y2 = max(m.top, y1), min(low, y2)
      if y2 > y1 then
        U.rect(x, y1, w, y2 - y1, c)
      end
    end
    if s and m.gr then
      piece(m.x + m.w - (s.n or 0), m.y, m.y + m.h, s.n or 0, C.gain)
    elseif s then
      for i = 1, 2 do
        local x, n, p = m.x + (i - 1) * (m.bar + m.gap), s["n" .. i] or 0, s["p" .. i] or 0
        for _, q in ipairs(ramp(m.h)) do
          if n > q[1] then
            piece(x, m.y + m.h - min(n, q[2]), m.y + m.h - q[1], m.bar, q[3])
          end
          if p > q[1] and p <= q[2] then
            piece(x, m.y + m.h - p, m.y + m.h - p + max(1, px(1)), m.bar, q[3])
          end
        end
      end
    end
  end
end

-- the window
-- --------------------------------------------------------------------------------------------------------------
-- P: {name (for the settings), title, command ("INSPECTOR"), w, h, dock (docker number), draw,
-- signature, key (keys while nothing is typed), step (called each time
-- round, for work in the background)}. While U.keep is set the panel keeps the keyboard after a
-- click, for a list with arrow keys; what P.key does not want still goes
-- to REAPER. super = true: also Super with a letter.
-- dialog = true: a window like New Tracks. It has the size P.size() -> w, h, stands in the middle
-- of the main window, is never opened by itself, has the whole keyboard
-- (P.key gets everything, nothing goes to REAPER) and ends with U.close().
-- A second start of the same command closes the panel. REAPER ends the old copy itself and then
-- starts the new one, which sees that and leaves.
-- a key of gfx.getchar as REAPER's shortcut knows it: virtual key, modifiers. false when REAPER has
-- nothing on it, or without SWS
local VK = {
  [LEFT] = 37,
  [UP] = 38,
  [RIGHT] = 39,
  [DOWN] = 40,
  [HOME] = 36,
  [END] = 35,
  [DEL] = 46,
  [1885828464] = 33,
  [1885824110] = 34,
  [6909555] = 45,
}
-- signs have no virtual key here: the number of "." is that of Delete, "-" is Insert, "'" an arrow.
-- So: which action has this sign as its shortcut?
-- the shortcut of an action as (number like gfx.mouse_cap, key). The modifiers have other names on macOS and Windows
local MODS = {
  Ctrl = 4,
  Cmd = 4,
  Command = 4,
  ["⌘"] = 4,
  Shift = 8,
  ["⇧"] = 8,
  Alt = 16,
  Opt = 16,
  Option = 16,
  ["⌥"] = 16,
  Logo = 32,
  Win = 32,
  Super = 32,
  Control = 32,
  ["⌃"] = 32,
}
function U.shortcut(d)
  local m = 0
  while true do
    local w, rest = d:match("^([^+]+)%+(.+)$")
    if not w then
      return m, d
    end
    m = m | (MODS[w] or 64)
    d = rest
  end
end
-- on Windows "#" is called Shift+3 there, as on an American keyboard
local BELOW = {}
if r.GetOS():find("^Win") then
  local a, b = '!@#$%^&*()_+{}|:"<>?~', "1234567890-=[]\\;',./`"
  for i = 1, #a do
    BELOW[a:sub(i, i)] = b:sub(i, i)
  end
end
local function sign(c, cap)
  local s, star = string.char(c), nil
  local i, want, low = 0, cap & 52, BELOW[string.char(c)]
  while true do
    local id = r.kbd_enumerateActions(0, i)
    if not id or id == 0 then
      break
    end
    i = i + 1
    for n = 0, r.CountActionShortcuts(0, id) - 1 do
      local _, d = r.GetActionShortcutDesc(0, id, n)
      local z = d:sub(-1)
      if z == s or z == low then
        local m, k = U.shortcut(d)
        if k == s and m == want or low and k == low and m == want | 8 then
          r.Main_OnCommand(id, 0)
          return true
        end
      end
      if s == "*" and want == 0 and cap & 8 == 0 and d == "NumPad *" then
        star = id
      end
    end
  end
  if star then
    r.Main_OnCommand(star, 0)
  end
  return star ~= nil
end
-- Super with a letter? These commands (hide, arm, mute tracks) belong to REAPER. A panel gets them
-- only with super = true: Super+H looks like Backspace to it, Super+X like Ctrl+X
local function super(c)
  local cap = floor(gfx.mouse_cap)
  if cap & 36 == 0 and c ~= 8 and c ~= 9 and c ~= 13 then
    cap = M.cap or 0
  end
  return c >= 1 and c <= 26 and cap & 36 == 32
end
function U.to_reaper(c)
  if not r.CF_SendActionShortcut then
    return false
  end
  local cap = floor(gfx.mouse_cap)
  local k = VK[c]
  -- only Ctrl or Super with a letter gives these. A busy machine reads the key when they are up
  -- again: then what was down a moment ago counts, else Ctrl
  if c <= 26 and c ~= 8 and c ~= 9 and c ~= 13 and cap & 36 == 0 then
    local was = (M.cap or 0) & 36
    cap = cap | (was ~= 0 and was or 4) | (M.shift and 8 or 0)
  end
  if c > 32 and c < 127 and not string.char(c):match("%w") then
    return sign(c, cap)
  end
  -- Alt with a letter
  if c >= 321 and c <= 346 then
    k = c - 256
  end
  -- F1 to F12
  if not k and c >= 26161 and c <= 26169 then
    k = c - 26161 + 112
  elseif not k and c >= 6697264 and c <= 6697266 then
    k = c - 6697264 + 121
  end
  -- Ctrl+Backspace deletes tracks, and Super+H hides them: both arrive as 8. With I and M only the
  -- letters have a command, not Tab and Enter
  if c == 8 and cap & 36 ~= 32 then
    k = 8
  end
  -- Alt, Super or Ctrl with a letter, letters
  if not k then
    k = c > 256 and c <= 282 and c - 192
      or c <= 26 and cap & 36 ~= 0 and c + 64
      or c >= 97 and c <= 122 and c - 32
      or c
  end
  return k < 256 and r.CF_SendActionShortcut(r.GetMainHwnd(), 0, k, cap & 60)
end
-- is c the shortcut of this command? For a dialog, whose own key closes it. Only shortcuts with
-- Ctrl or Alt and a letter
function U.own_key(c, command)
  local cap, id = floor(gfx.mouse_cap), r.NamedCommandLookup("_RSREAPERTINO_" .. command)
  if id == 0 or c < 1 or c > 346 then
    return false
  end
  local k = c > 256 and c <= 282 and c - 192
    or c > 320 and c - 256
    or c <= 26 and c + 64
    or c >= 97 and c <= 122 and c - 32
    or c
  if k < 65 or k > 90 or cap & 20 == 0 then
    return false
  end
  for n = 0, r.CountActionShortcuts(0, id) - 1 do
    local _, d = r.GetActionShortcutDesc(0, id, n)
    local m, key = U.shortcut(d)
    if key == string.char(k) and m == cap & 60 then
      return true
    end
  end
  return false
end
-- where a window of this size stands in the middle of REAPER's main window, inside the screen.
-- Without SWS: in the middle of the screen with the mouse
function U.middle(w, h)
  local ok, a, b, c, d
  if r.BR_Win32_GetWindowRect then
    ok, a, b, c, d = r.BR_Win32_GetWindowRect(r.GetMainHwnd())
  end
  if not ok then
    local x, y = r.GetMousePosition()
    a, b, c, d = r.my_getViewport(0, 0, 0, 0, x, y, x + 1, y + 1, true)
  end
  if b > d then
    b, d = d, b
  end
  local x, y = (a + c - w) // 2, (b + d - h) // 2
  local l, t, right, low = r.my_getViewport(
    0,
    0,
    0,
    0,
    (a + c) // 2,
    (b + d) // 2,
    (a + c) // 2 + 1,
    (b + d) // 2 + 1,
    true
  )
  if t > low then
    t, low = low, t
  end
  return floor(max(l, min(x, right - w))), floor(max(t, min(y, low - h)))
end
function U.close()
  U.ending = true
end
function U.run(P)
  local EXT = "ReaPertino"
  r.set_action_options(3)
  local mark = "panel_" .. P.name .. "_end"
  local ended = tonumber(r.GetExtState("ReaPertinoLive", mark))
  r.DeleteExtState("ReaPertinoLive", mark, false)
  local id = r.NamedCommandLookup("_RSREAPERTINO_" .. P.command)
  local function lamp(v)
    if id ~= 0 then
      r.SetToggleCommandState(0, id, v)
      r.RefreshToolbar2(0, id)
    end
  end
  -- its own key was pressed inside the panel: REAPER starts the new copy while the old one still
  -- runs, so there is no "ended" yet.
  -- The old copy takes the mark back when the key was for something else, so a slow machine may take its time here
  local inside = "panel_" .. P.name .. "_key"
  local sent = tonumber(r.GetExtState("ReaPertinoLive", inside))
  r.DeleteExtState("ReaPertinoLive", inside, false)
  if sent and r.time_precise() - sent < 10 then
    r.SetExtState("ReaPertinoLive", inside, "closed", false)
    ended = r.time_precise()
  end
  -- the old copy ended right before this one started: the key closes the panel. Not the time of
  -- now: a slow machine needs more than a second to load the files
  if ended and (reapertino_started or r.time_precise()) - ended < 1 then
    if not P.dialog then
      r.SetExtState(EXT, "panel_" .. P.name, "0", true)
    end
    lamp(0)
    return
  end
  if not P.dialog then
    r.SetExtState(EXT, "panel_" .. P.name, "1", true)
  end
  lamp(1)
  local dock, w, h, x, y = r.GetExtState(EXT, "place_" .. P.name)
    :match("^(%-?%d+) (%d+) (%d+) (%-?%d+) (%-?%d+)$")
  if dock then
    dock, w, h, x, y = tonumber(dock), tonumber(w), tonumber(h), tonumber(x), tonumber(y)
  end
  local before = P.dialog and r.BR_Win32_GetFocus and r.BR_Win32_GetFocus() or nil
  if P.dialog then
    dock, w, h = 0, P.size()
    x, y = U.middle(w, h)
    U.keep = true
  end
  gfx.ext_retina = 1
  -- float: a window of its own at first
  gfx.init(
    P.title,
    w and w > 80 and w or P.w,
    h and h > 80 and h or P.h,
    dock or P.float and 0 or P.dock << 8 | 1,
    x or 200,
    y or 120
  )
  local place, open, behind = nil, true, false
  local function scale() -- 100, 150 or 200%, the steps of the theme
    local k = gfx.ext_retina >= 1.74 and 2 or gfx.ext_retina >= 1.34 and 1.5 or 1
    if U.sheet and k == U.k then
      return
    end
    U.k, U.sheet = k, floor(k * 100)
    forget()
    gfx.loadimg(SHEET, HERE .. "panels/sheet-" .. U.sheet .. ".png")
    for size, n in pairs(FONT) do
      gfx.setfont(n, "Inter Medium", (U.em and -1 or 1) * floor(size * k + 0.5))
    end
  end
  local shape
  -- a dialog has a size of its own; in the middle again when the scale has changed
  local function fit()
    local a, b = P.size()
    local s = a .. " " .. b .. " " .. U.k
    if s == shape then
      return
    end
    if not shape and U.k == 1 then -- as gfx.init has made it
    elseif shape and shape:match("%S+$") == tostring(U.k) then
      gfx.init("", px(a), px(b))
    else
      gfx.init("", px(a), px(b), 0, U.middle(px(a), px(b)))
    end
    shape = s
    U.dirty = true
  end
  -- before the window is painted for the first time
  if P.dialog then
    scale()
    fit()
  end
  local give_back
  r.atexit(function()
    local closed = r.GetExtState("ReaPertinoLive", inside) == "closed"
    r.DeleteExtState("ReaPertinoLive", inside, false)
    if open and not closed and not behind then
      r.SetExtState("ReaPertinoLive", mark, tostring(r.time_precise()), false)
    end
    if place and not P.dialog then
      r.SetExtState(EXT, "place_" .. P.name, place, true)
    end
    r.TrackCtl_SetToolTip("", 0, 0, true)
    lamp(0)
    gfx.quit()
    if P.dialog then
      give_back()
    end
  end)
  -- the window that had the keyboard before the panel was clicked; the panel's own
  local focus, own = before, nil
  -- looks through all windows: asking BR_Win32_IsWindow about one that was closed crashes REAPER
  local function there(f)
    local n = 0
    local function look(h)
      while h and n < 9999 do
        n = n + 1
        if h == f then
          return true
        end
        local c = r.BR_Win32_GetWindow(h, 5)
        if c and look(c) then
          return true
        end
        h = r.BR_Win32_GetWindow(h, 2)
      end
    end
    return look(r.BR_Win32_GetWindow(r.GetMainHwnd(), 0))
  end
  -- the window f if it is there and can be seen, else the main window. Behind another tab keys
  -- would change what nobody sees
  local function open_to(f)
    local h = f and there(f) and f or nil
    local n = 0
    while h and n < 50 do
      if h == r.GetMainHwnd() then
        break
      end
      if not r.BR_Win32_IsWindowVisible(h) then
        return r.GetMainHwnd()
      end
      h = r.BR_Win32_GetParent(h)
      n = n + 1
    end
    return n > 0 and f or r.GetMainHwnd()
  end
  function give_back()
    if r.BR_Win32_SetFocus then
      r.BR_Win32_SetFocus(open_to(focus))
    else
      r.SetCursorContext(math.max(0, r.GetCursorContext2(true)), nil)
    end
  end
  local function window() -- the panel's own
    if not r.BR_Win32_SetFocus then
      return
    end
    local n, found = 0, nil
    local function look(h)
      while h and not found and n < 9999 do
        n = n + 1
        if h == own or not own and select(2, r.BR_Win32_GetWindowText(h)) == P.title then
          found = h
          return
        end
        local c = r.BR_Win32_GetWindow(h, 5)
        if c then
          look(c)
        end
        h = r.BR_Win32_GetWindow(h, 2)
      end
    end
    look(r.BR_Win32_GetWindow(r.GetMainHwnd(), 0))
    return found
  end
  -- brings the panel to the front and gives it the keyboard, for a key pressed elsewhere
  function U.focus()
    local h = window()
    if h then
      if r.DockIsChildOfDock(h) >= 0 then
        r.DockWindowActivate(h)
      else
        r.BR_Win32_SetForegroundWindow(h)
      end
      r.BR_Win32_SetFocus(h)
    end
  end
  -- to the front when another tab covers it, the keyboard stays where it is
  function U.front()
    if not behind then
      return
    end
    local h, f = window(), r.BR_Win32_GetFocus and r.BR_Win32_GetFocus()
    if h then
      r.DockWindowActivate(h)
      if f then
        r.BR_Win32_SetFocus(open_to(f))
      end
    end
  end
  -- the same, and a panel in a window of its own comes above the other windows
  function U.show()
    if gfx.dock(-1) & 1 == 1 then
      U.front()
      return
    end
    local h, f = window(), r.BR_Win32_GetFocus and r.BR_Win32_GetFocus()
    if h and h ~= f then
      r.BR_Win32_SetForegroundWindow(h)
      r.BR_Win32_SetFocus(open_to(f))
    end
  end
  -- takes the keyboard back from a window that opened by itself; a click into the main window
  -- counts
  function U.grab()
    if
      own
      and not U.focused
      and r.BR_Win32_GetForegroundWindow() ~= r.GetMainHwnd()
      and there(own)
    then
      r.BR_Win32_SetFocus(own)
    end
  end
  local signature, poll, first = nil, 0, true
  U.dirty = true
  local function pass()
    gfx.dest = PAGE
    gfx.mode = 0
    meters, M.over, clip = {}, nil, nil
    if U.edit then
      U.edit.seen = nil
    end
    U.rect(0, 0, U.w, U.h, C.panel)
    P.draw(U)
    draw_pop()
    -- its line is gone
    if U.edit then
      if U.edit.seen or U.edit.fresh then
        U.edit.fresh = nil
      else
        finish(false)
        hush = M.now
      end
    end
    gfx.dest = -1
    if M.done then
      M.held, M.done = nil, nil
    end
    if M.released then
      M.held = nil
    end
  end
  local function frame()
    -- since the round before: a press may be that old when a busy machine sees it, which counts for
    -- a double-click
    local was = M.now
    M.now = r.time_precise()
    M.gap = M.now - (was or M.now)
    scale()
    if P.dialog then
      fit()
    end
    local c = gfx.getchar()
    -- closed with its tab or by the window manager
    if c < 0 then
      open = false
      if not P.dialog then
        r.SetExtState(EXT, "panel_" .. P.name, "0", true)
      end
      return false
    end
    local state = gfx.getchar(65536)
    behind = state & 5 == 1 and gfx.dock(-1) & 1 == 1
    if behind and U.edit then
      finish(true)
    end
    while c > 0 do
      -- covered, but the keyboard was left here: nothing in this panel, and no key for deleting
      -- goes on
      if behind then
        if c ~= DEL and c ~= 8 then
          U.keep = nil
          give_back()
          U.to_reaper(c)
        end
      elseif hush and not U.edit and M.now - hush < 1.5 then
        hush = c ~= 13 and c ~= 27 and M.now or nil
      elseif P.dialog then
        P.key(c)
        U.dirty = true
      -- a panel with the keyboard never hands on a key for deleting: it would hit the tracks and
      -- regions
      elseif
        not key(c)
        and not (P.key and (P.super or not super(c)) and P.key(c))
        and not (U.keep and (c == DEL or c == 8 and not super(c)))
      then
        -- a key for REAPER
        if not U.keep and (focus or r.BR_Win32_SetFocus) then
          give_back()
        end
        r.SetExtState("ReaPertinoLive", inside, tostring(r.time_precise()), false)
        local known = U.to_reaper(c)
        if r.GetExtState("ReaPertinoLive", inside) ~= "closed" then
          r.DeleteExtState("ReaPertinoLive", inside, false)
        end
        if not known and U.keep then
          U.keep = nil
          give_back()
        end
      end
      c = gfx.getchar()
      if c < 0 or U.ending then
        break
      end
    end
    if U.ending then
      open = false
      return false
    end
    if U.w ~= gfx.w or U.h ~= gfx.h or first then
      U.w, U.h, first = floor(gfx.w), floor(gfx.h), false
      gfx.setimgdim(PAGE, U.w, U.h)
      U.dirty = true
    end
    if U.w < 8 or U.h < 8 then
      gfx.update()
      return true
    end
    state = gfx.getchar(65536)
    U.focused = state & 2 ~= 0
    -- another tab of the docker covers it: its key brings it to the front instead of closing it
    behind = state & 5 == 1 and gfx.dock(-1) & 1 == 1
    U.covered = behind
    if r.BR_Win32_GetFocus then
      if U.focused then
        own = r.BR_Win32_GetFocus()
      else
        focus = r.BR_Win32_GetFocus()
      end
    end
    -- mouse
    local cap, mx, my = floor(gfx.mouse_cap), floor(gfx.mouse_x), floor(gfx.mouse_y)
    local down, rdown = cap & 1 == 1, cap & 2 == 2
    M.pressed, M.released, M.right, M.taken =
      down and not M.down, M.down and not down, rdown and not M.rdown, false
    local moved = mx ~= M.x or my ~= M.y
    local touched = M.pressed or M.released or M.right or M.rdown and not rdown
    M.down, M.rdown, M.x, M.y = down, rdown, mx, my
    M.ctrl, M.shift, M.alt = cap & 4 ~= 0, cap & 8 ~= 0, cap & 16 ~= 0
    M.wheel, M.hwheel = gfx.mouse_wheel // 1, gfx.mouse_hwheel // 1
    gfx.mouse_wheel, gfx.mouse_hwheel = 0, 0
    local on = mx >= 0 and my >= 0 and mx < U.w and my < U.h
    if moved and (on or M.on or M.held) or touched or M.wheel ~= 0 or cap ~= M.cap then
      U.dirty = true
    end
    M.on, M.cap = on, cap
    -- the keyboard went to another window: what was typed counts, for the thing it was typed for
    if U.edit then
      if state & 2 ~= 0 then
        U.edit.awake = true
      elseif U.edit.awake then
        finish(true)
      end
    end
    if M.pressed then
      hush = nil
    end
    if U.edit and M.pressed then -- a click beside the line ends the typing
      local e = U.edit
      if
        not (
          e.x
          and mx >= e.x - px(4)
          and mx < e.x + e.w + px(4)
          and my >= e.y - px(2)
          and my < e.y + e.h + px(2)
        )
      then
        finish(true)
      end
    end
    if M.now >= poll then
      poll = M.now + 0.06
      local s = P.signature(U)
      if s ~= signature then
        signature = s
        U.dirty = true
      end
      local d, wx, wy, ww, wh = gfx.dock(-1, 0, 0, 0, 0)
      place = string.format("%d %d %d %d %d", d, ww, wh, wx, wy)
    end
    if note and M.now > note.till then
      U.say()
    end
    if P.step then
      P.step(U)
    end
    local redraw = false
    if U.dirty then
      U.dirty = false
      pass()
      redraw = true
    end
    if U.ending then
      open = false
      return false
    end
    if step_meters() or redraw then
      gfx.dest = -1
      gfx.a, gfx.mode = 1, 0
      gfx.blit(PAGE, 1, 0, 0, 0, U.w, U.h, 0, 0, U.w, U.h)
      draw_meters()
      -- something carried by the mouse
      if U.over then
        U.over()
      end
    end
    show_tip(redraw)
    if
      (M.released or M.rdown == false and touched)
      and not U.edit
      and not M.held
      and not U.keep
    then
      give_back()
    end
    gfx.update()
    return true
  end
  local faults = 0
  local function loop()
    local ok, res = xpcall(frame, debug.traceback)
    if ok and res == false then
      return
    end
    if ok then
      faults = 0
    else
      -- never a dead window: forget what was going on and try again; a fault that stays ends the panel with its message
      -- for the tests: nobody sees it otherwise
      r.SetExtState("ReaPertinoLive", "panel_" .. P.name .. "_fault", tostring(res), false)
      -- only in the lab
      local log = os.getenv("REAPERTINO_FAULTS")
      log = log and faults == 0 and io.open(log, "a")
      if log then
        log:write(P.name, ": ", (tostring(res):gsub("%s*\n%s*", " | ")), "\n")
        log:close()
      end
      if U.edit then
        hush = r.time_precise()
      end
      faults = faults + 1
      gfx.dest = -1
      M.held, U.pop, U.edit, U.over = nil, nil, nil, nil
      U.dirty = true
      if faults > 5 then
        error(res, 0)
      end
    end
    r.defer(loop)
  end
  loop()
end
return U
