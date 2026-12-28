-- The inspector: region settings, track settings, and two channel strips: the selected track, and
-- beside it where its sound goes (its stack or the stereo output,
-- or the target of the send that was clicked last). Key I shows and hides it. Drawn with reapertino_ui.lua.
--
-- It shows REAPER's own values and changes only those, so the mixer, the track list and the
-- inspector always agree. Two things are kept as a text of the project,
-- because REAPER has no place for them: the quantize setting of a region
-- (reapertino_region_quantize.lua) and the name of a channel strip setting.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local P = dofile(HERE .. "reapertino_plugins.lua")
local Q = dofile(HERE .. "reapertino_region_quantize.lua")
local L = dofile(HERE .. "reapertino_core.lua")
local I = dofile(HERE .. "reapertino_track_icons.lua")
U.em = true
local C, M, px = U.c, U.mouse, U.px
local floor, max, min = math.floor, math.max, math.min
local EXT = "ReaPertino"
local function db(v)
  return v > 1e-8 and 20 * math.log(v, 10) or -150
end
local function gain(d)
  return d <= -150 and 0 or 10 ^ (d / 20)
end
local function num(t, k)
  return r.GetMediaTrackInfo_Value(t, k)
end
-- false, with a message, when the plug-ins of the track are frozen
local function thawed(t)
  local no = P.frozen(t)
  if no then
    U.say(no, true)
  end
  return not no
end
local function alive(t)
  return t and r.ValidatePtr(t, "MediaTrack*")
end
local function tname(t)
  if t == r.GetMasterTrack(0) then
    return "Stereo Out"
  end
  local _, n = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  return n ~= "" and n or "Track " .. floor(num(t, "IP_TRACKNUMBER"))
end
local function flag(name, new)
  if new ~= nil then
    r.SetExtState(EXT, name, new and "1" or "0", true)
  end
  return r.GetExtState(EXT, name)
end
-- and the groups, see group_open()
local open = { region = flag("inspector_region") ~= "0", track = flag("inspector_track") == "1" }
local function toggle(n)
  open[n] = not open[n]
  flag("inspector_" .. n, open[n])
  U.dirty = true
end

-- what is shown
-- ---------------------------------------------------------------------------------------------------------
-- the track of the left strip, nil: none is selected; the send whose target stands at the right
local track, right_send
local function find_track() -- nil when none is selected, as in the library
  local t = r.GetLastTouchedTrack()
  if not (alive(t) and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack2(0, 0, true)
  end
  if t ~= track then
    track, right_send = t, nil
  end
end
local function sends(t) -- {index, target, volume}
  local o, hw = {}, r.GetTrackNumSends(t, 1)
  for i = 0, r.GetTrackNumSends(t, 0) - 1 do
    local to = r.GetTrackSendInfo_Value(t, 0, i, "P_DESTTRACK")
    local _, vol = r.GetTrackSendUIVolPan(t, hw + i)
    o[#o + 1] = {
      i = i,
      ui = hw + i,
      to = to,
      vol = vol,
      mute = r.GetTrackSendInfo_Value(t, 0, i, "B_MUTE") == 1,
      mode = floor(r.GetTrackSendInfo_Value(t, 0, i, "I_SENDMODE")),
    }
  end
  return o
end
local function target(t) -- where the sound of a track goes, and its name
  local m = r.GetMasterTrack(0)
  if t == m then
    if r.GetTrackNumSends(m, 1) == 0 then
      return nil, "No Output"
    end
    local c = floor(r.GetTrackSendInfo_Value(m, 1, 0, "I_DSTCHAN"))
    local n = (c & 511) + 1
    return nil, c & 1024 ~= 0 and "Out " .. n or ("Out %d-%d"):format(n, n + 1)
  end
  if num(t, "B_MAINSEND") == 1 then
    local p = r.GetParentTrack(t)
    return p or m, p and tname(p) or "Stereo Out"
  end
  if r.GetTrackNumSends(t, 1) > 0 then
    return nil, "Hardware"
  end
  return nil, "No Output"
end
local function regions()
  local o = {}
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    o[#o + 1] = r.GetSelectedMediaItem(0, i)
  end
  return o
end

-- typing that changes something only when the text did: a click beside the line must not round a
-- value or empty the names of several regions
local function ask(id, text, done)
  U.type(id, text, function(s)
    if s ~= text then
      done(s)
    end
  end)
end
-- one undo step for a change of several tracks or regions
local function each(name, list, fn, flags)
  U.change(name, function()
    local any = false
    for _, x in ipairs(list) do
      if fn(x) ~= false then
        any = true
      end
    end
    return any
  end, flags)
end
-- a value of the panel goes to all selected tracks when the shown one is among them
local function selected_with(t)
  if t == r.GetMasterTrack(0) or not r.IsTrackSelected(t) then
    return { t }
  end
  local o = {}
  for i = 0, r.CountSelectedTracks(0) - 1 do
    o[#o + 1] = r.GetSelectedTrack(0, i)
  end
  return o
end

-- parts of the settings
-- ---------------------------------------------------------------------------------------------------
-- Logic 13: a rounded box per section with groups that open and close. Logic 11 and 12: one list
-- with stripes, the names end in the middle, and a line "More"
local DARK = U.look.variant == "dark13"
-- a line, the title of a section, a line with a picture
local ROW, HEAD, TALL = DARK and 30 or 24, DARK and 41 or 40, DARK and 33 or 34
-- from the edge of the panel to the box, from there to the words
local BOX, IN = DARK and 8 or 0, 7
local y -- where the next line goes, in pixels
-- the height of this line, whether another one follows below it, every second line of the list
local rh, lined, stripe = 0, false, false
local function chevron(is_open, right, yy, h, alpha)
  local n = is_open and "down" or "right"
  U.icon(n, right - U.size(n), yy, U.size(n), h, alpha)
end
local function heading(id, label, name, is_open, rename)
  local h, right = px(HEAD), U.w - px(17)
  U.rect(0, y, U.w, h, C.head)
  local size, x = DARK and 13 or 12, px(DARK and 13 or 36)
  local w = U.width(label, size)
  local ty = y + (DARK and px(1) or 0)
  if DARK then
    U.bold(label, x, ty, U.w - px(40), h - 1, size, C.title)
  else
    U.text(label, x, ty, U.w - px(40), h - 1, size, C.title)
  end
  local nx = x + w + px(DARK and 5 or 6)
  local room = right - px(DARK and 16 or 0) - nx
  if not U.typing("name_" .. id, nx, y + px(8), room, h - px(16), size, C.text) then
    U.text(name, nx, ty, room, h - 1, size, C.sub)
  end
  local a = U.hit("head_" .. id, 0, y, U.w, h)
  if DARK then
    chevron(is_open, right + (is_open and px(1) or 0), ty, h - 1, a.over and 0.9 or 0.66)
  else
    U.icon(is_open and "down" or "right", px(12), y, px(12), h - 1, a.over and 1 or 0.85)
  end
  if a.click then
    toggle(id)
  end
  if a.double and rename and M.x > nx - px(4) and M.x < right - px(14) then
    M.held = nil
    toggle(id)
    rename()
  end
  y = y + h
  if not DARK or not is_open then
    U.rect(0, y - 1, U.w, 1, C.seam)
  end
end
local function group_open(sec, g)
  local k = sec .. "_" .. g.id
  if open[k] == nil then
    local v = flag("inspector_" .. k)
    if v == "" then
      open[k] = g.open or false
    else
      open[k] = v == "1"
    end
  end
  return open[k]
end
-- groups: {id, name, rows = {{function, height}}, more = {the same}, open = as long as nobody has changed it}
local function section(sec, groups)
  local x, w, line = px(BOX), U.w - 2 * px(BOX), px(ROW)
  local shut = px(TALL) -- a closed group
  local function height(l)
    local h = 0
    for _, e in ipairs(l) do
      h = h + px(e[2] or ROW)
    end
    return h
  end
  local function rows(l, more)
    for i, e in ipairs(l) do
      rh, lined = px(e[2] or ROW), more or i < #l
      if not DARK then
        U.rect(0, y, U.w, rh, stripe and C.stripe or C.box)
        stripe = not stripe
      end
      e[1]()
      if DARK and lined then
        U.rect(x + px(IN), y + rh - 1, w - 2 * px(IN), 1, C.rowline)
      end
      y = y + rh
    end
  end
  local function title(id, name, is_open, h, indent, drop) -- of a group, or "More"
    local a = U.hit("group_" .. sec .. "_" .. id, x, y, w, h)
    if DARK then
      local ty = y + px(drop or 0)
      U.text(name, x + px(IN + indent), ty, w - px(40), h - 1, 11, a.over and C.text or C.value)
      chevron(is_open, x + w - px(is_open and 8 or 7), ty, h - 1, a.over and 0.9 or 0.62)
    else
      U.rect(0, y, U.w, h, stripe and C.stripe or C.box)
      stripe = not stripe
      U.icon(is_open and "down" or "right", px(9), y, px(12), h, a.over and 1 or 0.7)
      U.text(name, px(27), y, w - px(40), h, 11, a.over and C.text or C.title)
    end
    if a.click then
      toggle(sec .. "_" .. id)
    end
    y = y + h
  end
  local function has_more(g)
    return g.more and #g.more > 0
  end
  if DARK then
    local all = 0
    for _, g in ipairs(groups) do
      local o = group_open(sec, g)
      all = all + (o and line + height(g.rows) or shut)
      if o and has_more(g) then
        all = all + line + (group_open(sec, { id = g.id .. "_more" }) and height(g.more) or 0)
      end
    end
    U.box(x, y, w, all, px(8), C.box)
    for i, g in ipairs(groups) do
      if i > 1 then
        U.rect(x, y - 1, w, 1, C.group)
      end
      local o = group_open(sec, g)
      title(g.id, g.name, o, o and line or shut, 0, i == 1 and o and 2 or 0)
      if o then
        U.rect(x + px(IN), y - 1, w - 2 * px(IN), 1, C.rowline)
        rows(g.rows, has_more(g))
        if has_more(g) then
          local m = group_open(sec, { id = g.id .. "_more" })
          title(g.id .. "_more", "More", m, line, 11)
          if m then
            U.rect(x + px(IN), y - 1, w - 2 * px(IN), 1, C.rowline)
            rows(g.more)
          end
        end
      end
    end
    y = y + px(12)
  else
    stripe = false
    for _, g in ipairs(groups) do
      if not g.hidden then
        rows(g.rows)
      end
    end
    local more = {}
    for _, g in ipairs(groups) do
      if g.hidden then
        for _, e in ipairs(g.rows) do
          more[#more + 1] = e
        end
      end
      for _, e in ipairs(g.more or {}) do
        more[#more + 1] = e
      end
    end
    if #more > 0 then
      local o = group_open(sec, { id = "more" })
      title("more", "More", o, line, 0)
      if o then
        rows(more)
      end
    end
  end
end
local function words(text) -- one line in the box
  if DARK then
    U.box(px(BOX), y, U.w - 2 * px(BOX), px(TALL), px(8), C.box)
    U.text(text, px(BOX + IN), y, U.w - 2 * px(BOX + IN), px(TALL), 11, C.value)
    y = y + px(TALL + 12)
  else
    U.rect(0, y, U.w, px(ROW), C.box)
    U.text(text, 0, y, U.w, px(ROW), 11, C.sub, "c")
    y = y + px(ROW)
  end
end
local FIELD = 64 -- width of a number field, less in a narrow panel
local function row(label, faint) -- left and right edge of the value
  if DARK then
    local x = px(BOX + IN)
    local w =
      U.text(label, x, y, U.w - 2 * x - px(FIELD + 8), rh - 1, 11, faint and C.faint or C.text)
    return U.w - x - px(FIELD), U.w - x, x + w
  end
  local mid = floor(U.w * 0.545)
  U.text(label .. ":", px(8), y, mid - px(8), rh, 11, faint and C.faint or C.title, "r")
  return mid + px(6), U.w - px(26), mid
end
local function arrows(id, right, over)
  local w, h = U.size("updown")
  U.image("updown", right - w, y + (rh - 1 - h) // 2, over and 0.95 or 0.62)
end
local ARROWS = 10 -- their right end, from the edge of the box
local function check(id, label, on, click, tip)
  local x, right = row(label)
  local s = px(14)
  local bx, by = DARK and right - s or x, y + (rh - 1 - s) // 2
  local a = U.hit(id, px(BOX), y, U.w - 2 * px(BOX), rh, tip)
  U.box(bx, by, s, s, px(3.5), on and C.accent or C.button)
  if a.over then
    U.box(bx, by, s, s, px(3.5), C.hover, 0.10)
  end
  if on == "mixed" then
    U.rect(bx + px(3), by + s // 2 - px(1), s - px(6), px(2), C.text)
  elseif on then
    U.icon("check", bx, by, s, s)
  end
  if a.click then
    click()
  end
end
local function choice(id, label, value, click, tip, faint)
  local x, right, used = row(label, faint)
  local ax = DARK and U.w - px(BOX + ARROWS) or U.w - px(11)
  if DARK then
    right = U.w - px(BOX + 25)
    x = min(x, max(used + px(10), right - px(130)))
  else
    right = ax - px(12)
  end
  local a = U.hit(id, x - px(4), y, U.w - px(BOX) - x + px(4), rh, tip)
  U.text(
    value,
    x,
    y,
    right - x,
    rh - 1,
    11,
    faint and C.faint or a.over and C.text or C.value,
    DARK and "r" or nil
  )
  arrows(id, ax, a.over)
  if a.press then
    M.held = nil
    click(x, y + rh)
  end
end
-- a number: drag it up and down, double-click to type, Alt-click for the normal value.
-- F: {list, get, set, text, parse, step (per pixel), low, high, normal, name (for undo), unit, menu
-- (values for the arrows: {number, text})}. Several things keep
-- their distance while dragging, as in Logic
local drag
local function number(id, label, F, tip, faint)
  local x, right = row(label, faint)
  local ax = DARK and U.w - px(BOX + ARROWS) or U.w - px(11)
  if DARK and F.menu then
    x, right = x - px(18), right - px(18)
  end
  local bw, bh = right - x, px(20)
  local by = y + (rh - 1 - bh) // 2
  local v = F.get(F.list[1])
  local mixed = false
  for i = 2, min(#F.list, 500) do
    local q = F.get(F.list[i])
    if q and v and math.abs(q - v) > 1e-6 then
      mixed = true
      break
    end
  end
  -- these change when the mouse lets go
  if F.live == false and v and drag and drag.id == id and drag.changed then
    v = max(F.low, min(F.high, v + drag.last))
  end
  local a = U.hit(id, x, y, bw, rh, tip)
  if DARK then
    U.box(x, by, bw, bh, px(5), C.entry)
    if a.over or a.held then
      U.box(x, by, bw, bh, px(5), C.hover, 0.05)
    end
  end
  if
    not U.typing(
      id,
      x + px(DARK and 6 or 0),
      by,
      bw - px(DARK and 12 or 0),
      bh,
      11,
      C.text,
      DARK and "r" or nil
    )
  then
    local s, uw =
      mixed and "*" or v and F.text(v) or "", F.unit and U.width(F.unit, 11) + px(4) or 0
    if DARK then
      local edge = px(F.unit and 6 or 9)
      -- no room for both: the number counts
      if uw > 0 and U.width(s, 11) > bw - px(4) - edge - uw then
        uw = 0
      end
      if uw > 0 then
        U.text(F.unit, x, by, bw - edge, bh, 11, C.value, "r")
      end
      U.text(s, x + px(4), by, bw - px(4) - edge - uw, bh, 11, faint and C.value or C.text, "r")
    elseif s ~= "" then
      local w = U.text(s, x, y, bw, rh, 11, faint and C.faint or C.text)
      if uw > 0 then
        U.text(F.unit, x + w + px(4), y, bw - w - px(4), rh, 11, C.dim)
      end
    end
  end
  local function limit(q)
    return max(F.low, min(F.high, q))
  end
  local function put(z, old, q) -- false when it is that value already
    if not old or not r.ValidatePtr2(0, z, F.kind) then
      return false
    end
    q = limit(q)
    if math.abs(q - old) < 1e-9 then
      return false
    end
    return F.set(z, q)
  end
  local function apply(name, f)
    each(name, F.list, function(z)
      if not r.ValidatePtr2(0, z, F.kind) then
        return false
      end
      local old = F.get(z)
      return put(z, old, f(old))
    end)
  end
  if F.menu then
    local b = U.hit(id .. "_menu", right + px(1), y, U.w - px(BOX) - right - px(1), rh, tip)
    arrows(id, ax, b.over)
    if b.press then
      M.held = nil
      local m = {}
      for _, e in ipairs(F.menu) do
        m[#m + 1] = e == "-" and { "-" }
          or {
            e[2],
            function()
              apply(F.name, function()
                return e[1]
              end)
            end,
            on = not mixed and v and math.abs(v - e[1]) < 1e-6,
          }
      end
      U.menu(m, x, y + rh)
    end
  end
  if a.press and M.alt then
    M.held = nil
    apply(F.name, function()
      return F.normal
    end)
  elseif a.double then
    ask(id, v and not mixed and F.text(v):gsub("^%+", "") or "", function(s)
      local q = F.parse(s)
      if q then
        apply(F.name, function()
          return q
        end)
      end
    end)
    M.held = nil
  elseif a.press then
    drag = { id = id, from = {}, last = 0, name = F.name }
    for _, z in ipairs(F.list) do
      drag.from[z] = F.get(z)
    end
  elseif a.held and drag and drag.id == id and a.moved then
    local d = -a.dy / U.k * F.step * (M.shift and 0.1 or 1)
    if F.round then
      d = floor(d / F.round + 0.5) * F.round
    end
    if d ~= drag.last then
      drag.last = d
      drag.changed = true
      if F.live ~= false then
        r.PreventUIRefresh(1)
        for _, z in ipairs(F.list) do
          if drag.from[z] and r.ValidatePtr2(0, z, F.kind) then
            F.set(z, limit(drag.from[z] + d))
          end
        end
        r.PreventUIRefresh(-1)
        r.UpdateArrange()
      end
      U.dirty = true
    end
  end
  if a.release and drag and drag.id == id then
    local g = drag
    drag = nil
    if g.changed then
      each(F.name, F.list, function(z)
        if put(z, g.from[z], (g.from[z] or 0) + g.last) ~= false then
          return true
        end
        -- pulled back to where it was
        if F.live ~= false and g.from[z] and r.ValidatePtr2(0, z, F.kind) then
          F.set(z, g.from[z])
        end
        return false
      end)
    end
  end
end
-- the colours to choose from: 24 hues in four strengths like the colour window of Logic, in two halves
local function hue(h, s, v)
  local i = floor(h * 6)
  local f = h * 6 - i
  local p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
  local c = ({ { v, t, p }, { q, v, p }, { p, v, t }, { p, q, v }, { t, p, v }, { v, p, q } })[i % 6 + 1]
  return { floor(c[1] * 255 + 0.5), floor(c[2] * 255 + 0.5), floor(c[3] * 255 + 0.5) }
end
local PALETTE = {}
for half = 0, 1 do
  for _, sv in ipairs({ { 0.92, 0.8 }, { 0.84, 0.64 }, { 0.76, 0.49 }, { 0.68, 0.34 } }) do
    for i = 0, 11 do
      PALETTE[#PALETTE + 1] = hue(0.035 + (half * 12 + i) * 0.0363, sv[1], sv[2])
    end
  end
end
-- color: {r, g, b} or nil. pick(native colour with flag, or 0 for none)
local function swatch(id, label, color, pick)
  local x, right = row(label)
  local bw, bh = right - x, px(DARK and 20 or 16)
  local by = y + (rh - 1 - bh) // 2
  local R = px(DARK and 5 or 3)
  if not DARK then
    bw = px(56)
  end
  U.box(x, by, bw, bh, R, color or C.button)
  -- an outline
  if not color then
    U.box(x + 1, by + 1, bw - 2, bh - 2, R - 1, C.box)
    U.text("None", x, by, bw, bh, 11, C.value, "c")
  end
  local a = U.hit(id, x, y, bw, rh, "Color: click to choose")
  if a.over then
    U.box(x, by, bw, bh, R, C.hover, 0.12)
  end
  if a.click then
    local s, gap = px(15), px(2)
    local pw = 12 * s + 11 * gap + px(16)
    U.popup(
      x + bw - pw,
      by + bh + px(4),
      pw,
      8 * s + 7 * gap + px(16 + 26),
      function(ox, oy, ow, oh)
        for i, c in ipairs(PALETTE) do
          local cx, cy =
            ox + px(8) + (i - 1) % 12 * (s + gap), oy + px(8) + (i - 1) // 12 * (s + gap)
          local h = U.hit("color" .. i, cx, cy, s + gap, s + gap)
          if color and c[1] == color[1] and c[2] == color[2] and c[3] == color[3] then
            U.box(cx - px(1), cy - px(1), s + 2 * px(1), s + 2 * px(1), px(4), C.text)
          end
          U.box(cx, cy, s, s, px(3), c)
          if h.over then
            U.box(cx, cy, s, s, px(3), C.hover, 0.35)
          end
          if h.click then
            U.pop = nil
            pick(r.ColorToNative(c[1], c[2], c[3]) | 0x1000000)
          end
        end
        local by2, half = oy + oh - px(26), (ow - px(20)) // 2
        for i, t in ipairs({ "No Color", "Other…" }) do
          local cx = ox + px(8) + (i - 1) * (half + px(4))
          local h = U.hit("colorb" .. i, cx, by2, half, px(20))
          U.box(cx, by2, half, px(20), px(5), C.button)
          if h.over then
            U.box(cx, by2, half, px(20), px(5), C.hover, 0.08)
          end
          U.text(t, cx, by2, half, px(20), 11, C.button_text, "c")
          if h.click then
            U.pop = nil
            if i == 1 then
              pick(0)
            else
              local ok, c = r.GR_SelectColor(
                r.GetMainHwnd(),
                color and r.ColorToNative(color[1], color[2], color[3]) or 0
              )
              if ok ~= 0 then
                pick(c | 0x1000000)
              end
            end
          end
        end
      end
    )
  end
end
local function color_of(native)
  if native & 0x1000000 == 0 then
    return nil
  end
  local a, b, c = r.ColorFromNative(native & 0xFFFFFF)
  return { a, b, c }
end

-- a place or a length in bars, beats, sixteenths and ticks. Each of the four numbers is dragged by
-- itself, a double-click types all of them
-- quarter notes of the bar and of a beat
local function beat_at(t)
  local _, _, beats, _, den = r.TimeMap2_timeToBeats(0, t)
  return beats * 4 / den, 4 / den
end
local function first_bar()
  local v = r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("projmeasoffs", 0) or 0
  return v + 1
end
-- ticks of a bar -> beats, sixteenths, ticks, and whole bars before them
local function split(ticks, bar, beat)
  local b = floor(bar * 960 + 0.5)
  local bars = ticks // b
  ticks = ticks - bars * b
  local n = floor(beat * 960 + 0.5)
  return bars, ticks // n, ticks % n // 240, ticks % n % 240
end
local function place_parts(t)
  local beats, m = r.TimeMap2_timeToBeats(0, t)
  local bar, beat = beat_at(t)
  local a, b, c, d = split(floor(beats * beat * 960 + 0.5), bar, beat)
  return { m + a + first_bar(), b + 1, c + 1, d + 1 }, { bar, beat, 0.25, 1 / 960 }
end
local function length_parts(from, to)
  local bar, beat = beat_at(from)
  return {
    split(
      floor((r.TimeMap2_timeToQN(0, to) - r.TimeMap2_timeToQN(0, from)) * 960 + 0.5),
      bar,
      beat
    ),
  }, { bar, beat, 0.25, 1 / 960 }
end
-- P: {parts, units (in quarter notes), at (time in seconds), low (the earliest time), move
-- (function(seconds to move by)), type (function(numbers) -> new time)}
local COLS = { 30, 17, 17, 25 }
local function beats(id, label, p, tip)
  local _, right = row(label)
  local w = 0
  for _, q in ipairs(COLS) do
    w = w + px(q)
  end
  local bw, bh = w + px(8), px(20)
  local x, by = DARK and right - bw or min(floor(U.w * 0.545), right - bw), y + (rh - 1 - bh) // 2
  local d = drag and drag.id == id and drag.steps or 0
  local parts, units = p.parts, p.units
  local function moved(n, u)
    return max(p.low, r.TimeMap2_QNToTime(0, r.TimeMap2_timeToQN(0, p.at) + n * u))
  end
  if d ~= 0 then
    parts = p.show(moved(d, units[drag.part]))
  end
  if DARK then
    U.box(x, by, bw, bh, px(5), C.entry)
  end
  local all = U.hit(id, x, y, bw, rh, tip)
  if U.typing(id, x + px(6), by, bw - px(12), bh, 11, C.text, "r") then
    return
  end
  local cx = x + px(2)
  for i, q in ipairs(COLS) do
    if
      (all.over and not drag and M.x >= cx and M.x < cx + px(q))
      or drag and drag.id == id and drag.part == i
    then
      U.box(cx + px(1), by + px(2), px(q) - px(1), bh - px(4), px(3), C.hover, 0.10)
    end
    U.text(p.mixed and "*" or parts[i], cx, by, px(q) - px(3), bh, 11, C.text, "r")
    if all.press and not all.double and M.x >= cx and M.x < cx + px(q) then
      drag = { id = id, part = i, steps = 0, name = p.name }
    end
    cx = cx + px(q)
  end
  if all.double then
    drag, M.held = nil, nil
    ask(id, table.concat(p.parts, " "), function(s)
      local n = {}
      for v in s:gmatch("%d+") do
        n[#n + 1] = tonumber(v)
      end
      if #n > 0 then
        p.move(max(p.low, p.type(n)) - p.at)
      end
    end)
  elseif all.held and all.moved and drag and drag.id == id then
    local n = floor(-all.dy / U.k * (drag.part == 4 and (M.shift and 0.25 or 1) or 0.15) + 0.5)
    if n ~= drag.steps then
      drag.steps = n
      U.dirty = true
    end
  end
  if all.release and drag and drag.id == id then
    local g = drag
    drag = nil
    if g.steps ~= 0 then
      p.move(moved(g.steps, units[g.part]) - p.at)
    end
  end
end

-- region settings
-- ---------------------------------------------------------------------------------------------------------
local function take(it)
  return r.GetActiveTake(it)
end
local function midi(it)
  local t = take(it)
  return t and r.TakeIsMIDI(t)
end
local function ival(k)
  return function(it)
    return r.GetMediaItemInfo_Value(it, k)
  end
end
local function tval(k)
  return function(it)
    local t = take(it)
    return t and r.GetMediaItemTakeInfo_Value(t, k)
  end
end
local function plain(f)
  return function(v)
    v = string.format(f, v)
    if tonumber(v) == 0 then
      v = v:gsub("^-", "")
    end
    return v
  end
end
local function signed(v)
  v = floor(v + (v < 0 and -0.5 or 0.5) + (v < 0 and 1 - 1e-9 or 0))
  return v > 0 and "+" .. v or tostring(v)
end
local function amount(s)
  s = s:gsub(",", "."):match("[+-]?%d*%.?%d+")
  return s and tonumber(s)
end
local function semis(it)
  local v = tval("D_PITCH")(it)
  return v and floor(v + 0.5)
end
local function region_name(it)
  local t = take(it)
  if t then
    local n = r.GetTakeName(t)
    return n ~= "" and n or "Region"
  end
  return "Empty Region"
end
local function rename_regions(list)
  ask("name_region", #list == 1 and region_name(list[1]) or "", function(s)
    each("Name regions", list, function(it)
      local t = r.ValidatePtr2(0, it, "MediaItem*") and take(it)
      if not t then
        return false
      end
      r.GetSetMediaItemTakeInfo_String(t, "P_NAME", s, true)
    end)
  end)
end
local function item_color(it)
  local t = take(it)
  local c = t and floor(r.GetMediaItemTakeInfo_Value(t, "I_CUSTOMCOLOR")) or 0
  if c & 0x1000000 == 0 then
    c = floor(r.GetMediaItemInfo_Value(it, "I_CUSTOMCOLOR"))
  end
  -- REAPER draws it in the colour of its track then, or in the grey of the theme
  if c & 0x1000000 == 0 then
    c = floor(num(r.GetMediaItem_Track(it), "I_CUSTOMCOLOR"))
  end
  return color_of(c)
end
-- the common value of all, or "mixed" (of the first 500, to stay fast)
local function same(list, f)
  local v = f(list[1])
  for i = 2, min(#list, 500) do
    if f(list[i]) ~= v then
      return "mixed"
    end
  end
  return v
end
-- and the length of one pass when REAPER repeats the region without our command, or somebody has
-- pulled its end since then
local function looped(it)
  local _, s = r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", false)
  if s ~= "" then
    local long = tonumber(s:match("^%S+ %S+ (%S+)"))
    if long and math.abs(long - ival("D_LENGTH")(it)) < 1e-3 then
      return true
    end
  end
  local t = take(it)
  local src = t and r.GetMediaItemTake_Source(t)
  if not src or ival("B_LOOPSRC")(it) ~= 1 then
    return false
  end
  local l, beats = r.GetMediaSourceLength(src)
  if beats then
    l = r.TimeMap2_QNToTime(0, r.TimeMap2_timeToQN(0, ival("D_POSITION")(it)) + l)
      - ival("D_POSITION")(it)
  end
  if l < 1e-3 then
    return false
  end
  -- a region that begins in the middle of a pass (split, or its left edge moved): when less than
  -- half of that pass is left, the next one counts to it
  local rate, long, left =
    r.GetMediaItemTakeInfo_Value(t, "D_PLAYRATE"),
    ival("D_LENGTH")(it),
    l - r.GetMediaItemTakeInfo_Value(t, "D_STARTOFFS") % l
  if left < l / 2 then
    left = left + l
  end
  local one = left / rate
  if long <= one + 1e-3 then
    return false
  end
  local old = tonumber(s:match("^%S+"))
  return true, old and old < long - 1e-3 and old or one
end
local function region_groups(list, kind) -- kind: midi, audio, empty or mixed
  local F = function(t)
    t.list, t.kind = list, "MediaItem*"
    return t
  end
  local rows, n = {}, #list
  rows.color = {
    function()
      swatch("region_color", "Color", item_color(list[1]), function(c)
        each("Region color", list, function(it)
          local t = take(it)
          if t then
            r.SetMediaItemTakeInfo_Value(t, "I_CUSTOMCOLOR", 0)
          end
          r.SetMediaItemInfo_Value(it, "I_CUSTOMCOLOR", c)
        end)
      end)
    end,
    TALL,
  }
  rows.mute = {
    function()
      local muted = same(list, function(it)
        return ival("B_MUTE")(it) == 1
      end)
      check("region_mute", "Mute", muted, function()
        local v = muted == true and 0 or 1
        each("Mute regions on/off", list, function(it)
          r.SetMediaItemInfo_Value(it, "B_MUTE", v)
        end)
      end, "Mute the region")
    end,
  }
  rows.loop = {
    function()
      local loop = same(list, looped)
      check("region_loop", "Loop", loop, function()
        local own = {}
        if loop == true then
          for _, it in ipairs(list) do
            local _, one = looped(it)
            if one then
              own[it] = one
            end
          end
        end
        if not next(own) then
          L.toggle_loop()
          U.dirty = true
          return
        end
        each("Loop regions on/off", list, function(it)
          if not own[it] or ival("C_LOCK")(it) ~= 0 then
            return false
          end
          r.SetMediaItemInfo_Value(it, "D_LENGTH", own[it])
          r.GetSetMediaItemInfo_String(it, "P_EXT:reapertino_loop", "", true)
          dofile(HERE .. "reapertino_loop_notes.lua").restore(it)
        end)
      end, "Repeat the region up to the next one")
    end,
  }
  -- place and length. REAPER's own nudge moves them, so automation goes along as with the mouse
  local function nudge(name, what)
    return function(dt)
      if math.abs(dt) < 1e-7 then
        return
      end
      if same(list, function(it)
        return ival("C_LOCK")(it) & 1 == 1
      end) == true then
        U.say("This region is locked. Take the tick from Lock Time Position first.", true)
        return
      end
      U.change(name, function()
        r.ApplyNudge(0, 0, what, 1, math.abs(dt), dt < 0, 0)
      end)
    end
  end
  local function quarters(q, u)
    local s = 0
    for i, v in ipairs(q) do
      s = s + v * u[i]
    end
    return s
  end
  rows.position = {
    function()
      local it = list[1]
      local at = ival("D_POSITION")(it)
      local parts, units = place_parts(at)
      local first = at
      for i = 2, min(n, 500) do
        first = min(first, ival("D_POSITION")(list[i]))
      end
      beats(
        "region_position",
        "Position",
        {
          name = "Move regions",
          parts = parts,
          units = units,
          at = at,
          low = at - first,
          mixed = n > 1 and same(list, ival("D_POSITION")) == "mixed",
          show = function(t)
            return (place_parts(t))
          end,
          move = nudge("Move regions", 0),
          type = function(q)
            local bar = (q[1] or 1) - first_bar()
            local start = r.TimeMap2_beatsToTime(0, 0, max(0, bar))
            local _, beat = beat_at(start)
            return r.TimeMap2_QNToTime(
              0,
              r.TimeMap2_timeToQN(0, start)
                + max(0, (q[2] or 1) - 1) * beat
                + max(0, (q[3] or 1) - 1) * 0.25
                + max(0, (q[4] or 1) - 1) / 960
            )
          end,
        },
        "Bar, beat, sixteenth and tick where the region begins.\nDrag one of the numbers, or double-click to type"
      )
    end,
  }
  rows.length = {
    function()
      local it = list[1]
      local at, long = ival("D_POSITION")(it), ival("D_LENGTH")(it)
      local parts, units = length_parts(at, at + long)
      beats("region_length", "Length", {
        name = "Region length",
        parts = parts,
        units = units,
        at = at + long,
        low = r.TimeMap2_QNToTime(0, r.TimeMap2_timeToQN(0, at) + 1 / 16),
        mixed = n > 1 and same(list, function(x)
          return floor(ival("D_LENGTH")(x) * 1e5 + 0.5)
        end) == "mixed",
        show = function(t)
          return (length_parts(at, t))
        end,
        move = nudge("Region length", 3),
        type = function(q)
          return r.TimeMap2_QNToTime(0, r.TimeMap2_timeToQN(0, at) + quarters(q, units))
        end,
      }, "Bars, beats, sixteenths and ticks.\nDrag one of the numbers, or double-click to type")
    end,
  }
  rows.lock = {
    function()
      local on = same(list, function(it)
        return floor(ival("C_LOCK")(it)) & 1 == 1
      end)
      check("region_lock", "Lock Time Position", on, function()
        local v = on == true and 0 or 1
        each("Lock regions on/off", list, function(it)
          r.SetMediaItemInfo_Value(it, "C_LOCK", floor(ival("C_LOCK")(it)) & ~1 | v)
        end)
      end, "The region stays where it is")
    end,
  }
  local details = { rows.mute, rows.loop, rows.position, rows.length, rows.lock }
  if kind == "empty" then
    return {
      { id = "general", name = "General", rows = { rows.color }, open = true },
      {
        id = "details",
        name = "Details",
        rows = { rows.mute, rows.position, rows.length, rows.lock },
      },
    }
  end
  rows.transpose = {
    function()
      number(
        "region_transpose",
        "Transpose",
        F({
          name = "Transpose regions",
          get = semis,
          text = signed,
          parse = amount,
          step = 0.15,
          round = 1,
          low = -96,
          high = 96,
          normal = 0,
          unit = "st",
          menu = {
            { 36, "+36" },
            { 24, "+24" },
            { 12, "+12" },
            "-",
            { 0, "0" },
            "-",
            { -12, "-12" },
            { -24, "-24" },
            { -36, "-36" },
          },
          set = function(it, v)
            local t = take(it)
            if not t then
              return false
            end
            local old = r.GetMediaItemTakeInfo_Value(t, "D_PITCH")
            r.SetMediaItemTakeInfo_Value(t, "D_PITCH", floor(v + 0.5) + old - floor(old + 0.5))
          end,
        }),
        "Semitones, the arrows go by octaves. The notes or the recording themselves stay as they are"
      )
    end,
  }
  if kind == "midi" then
    -- a setting that the region remembers, see reapertino_region_quantize.lua
    local function kept(id, label, key, name, f, tip, faint)
      return {
        function()
          f.name, f.live = name, false
          f.get = function(it)
            return Q.get(take(it))[key]
          end
          f.set = function(it, v)
            return Q.set(take(it), { [key] = floor(v + 0.5) })
          end
          f.parse, f.normal, f.round, f.text =
            f.parse or amount, Q.NORMAL[key], 1, f.text or plain("%.0f")
          number(id, label, F(f), tip, faint and faint())
        end,
      }
    end
    local function percents(l)
      local o = {}
      for i, v in ipairs(l) do
        o[i] = { v, v == 0 and "Fixed" or v .. " %" }
      end
      return o
    end
    local ticks = {}
    for _, d in ipairs({ 480, 240, 120, 60, 30 }) do
      ticks[#ticks + 1] = { d, ("+%d  (1/%d Note)"):format(d, 3840 // d) }
    end
    ticks[#ticks + 1] = "-"
    ticks[#ticks + 1] = { 0, "0" }
    ticks[#ticks + 1] = "-"
    for _, d in ipairs({ 30, 60, 120, 240, 480 }) do
      ticks[#ticks + 1] = { -d, ("-%d  (1/%d Note)"):format(d, 3840 // d) }
    end
    local q, one
    local function off()
      q = Q.get(take(list[1]))
      one = same(list, function(it)
        return Q.get(take(it)).grid
      end) ~= "mixed"
      return one and q.grid == 0
    end
    rows.quantize = {
      function()
        off()
        choice("region_quantize", "Quantize", one and Q.name(q.grid) or "*", function(x, yy)
          local m = {}
          for i, g in ipairs(Q.GRIDS) do
            if i == 2 or i == 9 then
              m[#m + 1] = { "-" }
            end
            m[#m + 1] = {
              g[1],
              function()
                each("Quantize regions", list, function(it)
                  return Q.set(take(it), { grid = g[2] }, true)
                end)
              end,
              on = one and math.abs(q.grid - g[2]) < 1e-6,
            }
          end
          U.menu(m, x, yy)
        end, "Moves the notes to the grid. The original timing is kept: Off brings it back")
      end,
    }
    rows.swing = kept(
      "region_swing",
      "Q-Swing",
      "swing",
      "Quantize swing",
      { step = 0.25, low = 50, high = 75, unit = "%" },
      "Moves every second step later: 50 is even, 66 a triplet feel",
      off
    )
    rows.strength = kept(
      "region_strength",
      "Q-Strength",
      "strength",
      "Quantize strength",
      { step = 0.5, low = 0, high = 100, unit = "%" },
      "How far the notes move to the grid",
      off
    )
    rows.range = kept(
      "region_range",
      "Q-Range",
      "range",
      "Quantize range",
      { step = 0.5, low = -480, high = 480, unit = "tk", text = signed },
      "Above 0: notes as near to the grid as this keep their place.\nBelow 0: only these move. 960 ticks are a quarter note",
      off
    )
    rows.velocity = kept(
      "region_velocity",
      "Velocity Offset",
      "velocity",
      "Velocity offset",
      { step = 0.5, low = -126, high = 126, text = signed },
      "Louder or softer, for all notes. What was played is kept: 0 brings it back"
    )
    rows.delay = kept(
      "region_delay",
      "Delay",
      "delay",
      "Region delay",
      { step = 1, low = -960, high = 960, unit = "tk", text = signed, menu = ticks },
      "Plays the notes later or earlier. 960 ticks are a quarter note"
    )
    rows.dynamics = kept(
      "region_dynamics",
      "Dynamics",
      "dynamics",
      "Region dynamics",
      {
        step = 1,
        low = 0,
        high = 400,
        unit = "%",
        menu = percents({ 0, 25, 50, 75, 100, 125, 150, 200, 400 }),
        text = plain("%.0f"),
      },
      "Difference between loud and soft notes. Above 100 it grows, below it gets less,\n0 gives all notes the velocity 64. What was played is kept: 100 brings it back"
    )
    rows.gate = kept(
      "region_gate",
      "Gate Time",
      "gate",
      "Region gate time",
      { step = 1, low = 1, high = 400, unit = "%", menu = percents({ 25, 50, 75, 100, 150, 200, 400 }) },
      "Length of the notes. What was played is kept: 100 brings it back"
    )
    rows.scale = {
      function()
        number(
          "region_scale",
          "Velocity Scale",
          F({
            name = "Region velocity",
            get = function(it)
              return tval("D_VOL")(it) * 100
            end,
            set = function(it, v)
              r.SetMediaItemTakeInfo_Value(take(it), "D_VOL", v / 100)
            end,
            text = plain("%.0f"),
            parse = amount,
            step = 0.5,
            round = 1,
            low = 1,
            high = 400,
            normal = 100,
            unit = "%",
          }),
          "REAPER's own volume of a MIDI region: multiplies the velocities while it plays"
        )
      end,
    }
    if not DARK then
      return {
        {
          id = "main",
          rows = { rows.mute, rows.loop, rows.quantize, rows.swing, rows.transpose, rows.velocity },
          more = {
            rows.dynamics,
            rows.gate,
            rows.delay,
            rows.strength,
            rows.range,
            rows.scale,
            rows.color,
            rows.position,
            rows.length,
            rows.lock,
          },
        },
      }
    end
    return {
      {
        id = "general",
        name = "General",
        rows = { rows.color, rows.velocity, rows.delay, rows.transpose },
        more = { rows.dynamics, rows.gate, rows.scale },
        open = true,
      },
      {
        id = "quantize",
        name = "Quantize",
        rows = { rows.quantize, rows.swing, rows.strength, rows.range },
      },
      { id = "details", name = "Details", rows = details },
    }
  elseif kind == "audio" then
    rows.gain = {
      function()
        number(
          "region_gain",
          "Gain",
          F({
            name = "Region gain",
            get = function(it)
              return db(math.abs(tval("D_VOL")(it)))
            end,
            text = function(v)
              return v <= -149 and "-inf" or plain("%+.1f")(v):gsub("^%+0%.0$", "0.0")
            end,
            parse = amount,
            step = 0.1,
            round = 0.1,
            low = -60,
            high = 30,
            normal = 0,
            unit = "dB",
            set = function(it, v)
              local t = take(it)
              if not t then
                return false
              end
              local old = r.GetMediaItemTakeInfo_Value(t, "D_VOL")
              r.SetMediaItemTakeInfo_Value(t, "D_VOL", old < 0 and -gain(v) or gain(v))
            end,
          }),
          "Volume of the region"
        )
      end,
    }
    local cents = {}
    for v = 50, -50, -10 do
      cents[#cents + 1] = { v, v > 0 and "+" .. v or tostring(v) }
    end
    rows.fine = {
      function()
        number(
          "region_fine",
          "Fine Tune",
          F({
            name = "Fine tune regions",
            get = function(it)
              local v = tval("D_PITCH")(it)
              return v and (v - floor(v + 0.5)) * 100
            end,
            text = signed,
            parse = amount,
            step = 0.5,
            round = 1,
            low = -50,
            high = 50,
            normal = 0,
            unit = "ct",
            menu = cents,
            set = function(it, v)
              local t = take(it)
              if not t then
                return false
              end
              r.SetMediaItemTakeInfo_Value(t, "D_PITCH", semis(it) + min(49.9, max(-49.9, v)) / 100)
            end,
          }),
          "Hundredths of a semitone"
        )
      end,
    }
    rows.reverse = {
      function()
        local back = same(list, function(it)
          local s = r.GetMediaItemTake_Source(take(it))
          local _, _, _, rev = r.PCM_Source_GetSectionInfo(s)
          return rev == true
        end)
        check("region_reverse", "Reverse", back, function()
          U.change("Reverse regions", function()
            r.Main_OnCommand(41051, 0)
          end)
        end, "Play the region backwards")
      end,
    }
    local fades = {}
    for _, e in ipairs({
      { "region_fadein", "Fade In", "D_FADEINLEN", "D_FADEINDIR" },
      { "region_fadeout", "Fade Out", "D_FADEOUTLEN", "D_FADEOUTDIR" },
    }) do
      fades[#fades + 1] = {
        function()
          number(
            e[1],
            e[2],
            F({
              name = e[2],
              get = function(it)
                return ival(e[3])(it) * 1000
              end,
              set = function(it, v)
                r.SetMediaItemInfo_Value(it, e[3], min(v / 1000, ival("D_LENGTH")(it)))
                r.SetMediaItemInfo_Value(it, e[3] .. "_AUTO", -1)
              end,
              text = plain("%.0f"),
              parse = amount,
              step = 4,
              round = 1,
              low = 0,
              high = 600000,
              normal = 0,
              unit = "ms",
            }),
            "Length of the fade"
          )
        end,
      }
      fades[#fades + 1] = {
        function()
          local none = same(list, function(it)
            return ival(e[3])(it) == 0
          end) == true
          -- REAPER 7.86 makes no undo step of a new curve by itself
          number(
            e[1] .. "_curve",
            "Curve",
            F({
              name = e[2] .. " curve",
              get = function(it)
                return ival(e[4])(it) * 100
              end,
              set = function(it, v)
                r.SetMediaItemInfo_Value(it, e[4], v / 100)
                r.MarkTrackItemsDirty(r.GetMediaItem_Track(it), it)
              end,
              text = signed,
              parse = amount,
              step = 0.7,
              round = 1,
              low = -99,
              high = 99,
              normal = 0,
            }),
            "How the fade bends: 0 is even",
            none
          )
        end,
      }
    end
    if not DARK then
      return {
        {
          id = "main",
          rows = { rows.mute, rows.loop, rows.transpose, rows.fine, rows.gain },
          more = {
            fades[1],
            fades[2],
            fades[3],
            fades[4],
            rows.reverse,
            rows.color,
            rows.position,
            rows.length,
            rows.lock,
          },
        },
      }
    end
    return {
      {
        id = "general",
        name = "General",
        rows = { rows.color, rows.gain, rows.transpose, rows.fine, rows.reverse },
        open = true,
      },
      { id = "fades", name = "Fades", rows = fades },
      { id = "details", name = "Details", rows = details },
    }
  end
  return {
    { id = "general", name = "General", rows = { rows.color, rows.transpose }, open = true },
    { id = "details", name = "Details", rows = details },
  }
end
local function region_section(list)
  local kind
  for _, it in ipairs(list) do
    local k = not take(it) and "empty" or midi(it) and "midi" or "audio"
    if kind and kind ~= k then
      kind = "mixed"
      break
    end
    kind = k
  end
  heading(
    "region",
    "Region:",
    #list == 0 and "None selected" or #list == 1 and region_name(list[1]) or #list .. " selected",
    open.region,
    #list > 0 and function()
      rename_regions(list)
    end
  )
  if not open.region then
    return
  end
  if #list == 0 then
    words("Select a region to see its settings")
  else
    section("region", region_groups(list, kind))
  end
  U.rect(0, y - 1, U.w, 1, C.seam)
end

-- track settings
-- ------------------------------------------------------------------------------------------------------------
-- device (63 = all, 62 = virtual keyboard), channel (0 = all)
local function midi_input(v)
  if v & 4096 == 0 then
    return nil
  end
  return v >> 5 & 63, v & 31
end
local function input_name(t)
  local v = floor(num(t, "I_RECINPUT"))
  if v < 0 then
    return "No Input", false
  end
  local dev, ch = midi_input(v)
  if dev then
    if dev == 63 then
      return "All MIDI", true
    elseif dev == 62 then
      return "Keyboard", true
    end
    local ok, n = r.GetMIDIInputName(dev, "")
    return ok and n ~= "" and n or "MIDI " .. dev + 1, true
  end
  local n = v & 511
  if v & 2048 ~= 0 then
    return "Input " .. n + 1 .. " …", false
  end
  return v & 1024 ~= 0 and ("In %d-%d"):format(n + 1, n + 2) or "Input " .. n + 1, false
end
local function input_menu(t, x, yy)
  local v = floor(num(t, "I_RECINPUT"))
  local list = selected_with(t)
  local function set(new)
    return function()
      each("Track input", list, function(q)
        r.SetMediaTrackInfo_Value(q, "I_RECINPUT", new)
      end)
    end
  end
  local mono, stereo, dev = {}, {}, {}
  for i = 0, min(r.GetNumAudioInputs(), 64) - 1 do
    local n = r.GetInputChannelName(i) or ""
    n = n ~= "" and ("Input %d: %s"):format(i + 1, n) or "Input " .. i + 1
    mono[#mono + 1] = { n, set(i), on = v == i }
    if i + 1 < r.GetNumAudioInputs() then
      stereo[#stereo + 1] =
        { ("Input %d-%d"):format(i + 1, i + 2), set(1024 | i), on = v == 1024 | i }
    end
  end
  local now, ch = midi_input(max(v, 0))
  ch = ch or 0
  local function m(d)
    return 4096 | d << 5 | ch
  end
  dev[1] = { "All MIDI Inputs", set(m(63)), on = v >= 0 and now == 63 }
  dev[2] = { "Computer Keyboard", set(m(62)), on = v >= 0 and now == 62 }
  for i = 0, r.GetNumMIDIInputs() - 1 do
    local ok, n = r.GetMIDIInputName(i, "")
    if ok then
      dev[#dev + 1] = { n, set(m(i)), on = v >= 0 and now == i }
    end
  end
  if #mono == 0 then
    mono[1] = { "No audio inputs", off = true }
  end
  U.menu(
    {
      { "No Input", set(-1), on = v < 0 },
      { "-" },
      { "Mono", sub = mono },
      { "Stereo", sub = stereo },
      { "MIDI", sub = dev },
    },
    x,
    yy
  )
end
local function choose_color(t, c)
  each("Track color", selected_with(t), function(q)
    r.SetMediaTrackInfo_Value(q, "I_CUSTOMCOLOR", c)
  end)
end
local function rate() -- samples per second
  if r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) == 1 then
    return r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false)
  end
  local ok, s = r.GetAudioDeviceInfo("SRATE", "")
  return ok and tonumber(s) or 44100
end
local MONITOR = { [0] = "Off", "On", "Auto" }
local function rename_track(t, id)
  ask(id, select(2, r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)), function(s)
    if alive(t) then
      U.change("Rename track", function()
        r.GetSetMediaTrackInfo_String(t, "P_NAME", s, true)
      end)
    end
  end)
end
local function symbol(t)
  local k = I.hand(t)
  if k == "" then
    k = I.on() and I.by_name(t) or nil
  end
  return k and k ~= "none" and k or "wave"
end
-- the track icon as the track list shows it: lines in the track colour, only the sound wave stands
-- on a tile
local function drawing(t, k, right, over)
  local c = U.track_ink(color_of(floor(num(t, "I_CUSTOMCOLOR"))) or { 128, 134, 140 })
  if over then
    c = { c[1] + (255 - c[1]) * 0.3, c[2] + (255 - c[2]) * 0.3, c[3] + (255 - c[3]) * 0.3 }
  end
  local w, h = U.size(k == "wave" and "s_wave" or "g_" .. k)
  local yy = y + (rh - 1 - h) // 2
  if k == "wave" then
    U.box(right - w, yy, w, h, px(4), color_of(floor(num(t, "I_CUSTOMCOLOR"))) or c)
    U.image("s_wave", right - w, yy)
  else
    U.tinted("g_" .. k, right - w + px(2), yy, c, C.back)
  end
end
local function track_section(t)
  if not t then -- the same words as in the library
    heading("track", "Track:", "No Track Selected", open.track)
    if open.track then
      words("Select a track to see its settings")
    end
    return
  end
  local master = t == r.GetMasterTrack(0)
  heading("track", "Track:", tname(t), open.track, not master and function()
    rename_track(t, "name_track")
  end)
  if not open.track then
    return
  end
  local v = floor(num(t, "I_RECINPUT"))
  local _, is_midi = input_name(t)
  local rows = {}
  rows.color = {
    function()
      swatch("track_color", "Color", color_of(floor(num(t, "I_CUSTOMCOLOR"))), function(c)
        choose_color(t, c)
      end)
    end,
    TALL,
  }
  if master then
    section("track", { { id = "general", name = "General", rows = { rows.color }, open = true } })
    return
  end
  rows.icon = {
    function()
      local k, x, right = symbol(t), row("Icon")
      C.back = DARK and C.box or stripe and C.box or C.stripe
      local w = U.size("s_" .. k)
      if not DARK then
        right = x + w
      end
      local a = U.hit("track_icon", right - w - px(4), y, w + px(8), rh, "Choose another icon")
      drawing(t, k, right, a.over)
      if a.press then
        M.held = nil
        if not r.IsTrackSelected(t) then
          r.SetOnlyTrackSelected(t)
        end
        L.icons("choose")
        U.dirty = true
      end
    end,
    TALL,
  }
  rows.input = {
    function()
      local n = input_name(t)
      if is_midi then
        n = n:gsub("^All MIDI$", "All")
      end
      choice("track_input", is_midi and "MIDI Input" or "Input", n, function(ax, ay)
        input_menu(t, ax, ay)
      end, "What this track records")
    end,
  }
  rows.channel = {
    function()
      local _, ch = midi_input(v)
      choice("track_channel", "MIDI In Channel", ch == 0 and "All" or tostring(ch), function(ax, ay)
        local m = {}
        for i = 0, 16 do
          m[#m + 1] = {
            i == 0 and "All" or tostring(i),
            function()
              each("MIDI input channel", selected_with(t), function(q)
                local o = floor(num(q, "I_RECINPUT"))
                if o < 0 or o & 4096 == 0 then
                  return false
                end
                r.SetMediaTrackInfo_Value(q, "I_RECINPUT", o & ~31 | i)
              end)
            end,
            on = ch == i,
          }
        end
        U.menu(m, ax, ay)
      end)
    end,
  }
  rows.monitor = {
    function()
      local mon = floor(num(t, "I_RECMON"))
      choice("track_monitor", "Input Monitoring", MONITOR[mon] or "On", function(ax, ay)
        local m = {}
        for i, n in pairs({ [0] = "Off", "On", "Auto (not while playing)" }) do
          m[i + 1] = {
            n,
            function()
              each("Input monitoring", selected_with(t), function(q)
                r.SetMediaTrackInfo_Value(q, "I_RECMON", i)
              end)
            end,
            on = mon == i,
          }
        end
        U.menu(m, ax, ay)
      end, "Hear the input")
    end,
  }
  rows.delay = {
    function()
      number("track_delay", "Delay", {
        list = selected_with(t),
        kind = "MediaTrack*",
        name = "Track delay",
        unit = "ms",
        text = plain("%.1f"),
        parse = amount,
        step = 0.5,
        round = 0.1,
        low = -500,
        high = 500,
        normal = 0,
        -- 2: it is kept in samples
        get = function(q)
          local f = floor(num(q, "I_PLAY_OFFSET_FLAG"))
          if f & 1 ~= 0 then
            return 0
          end
          return num(q, "D_PLAY_OFFSET") * 1000 / (f & 2 ~= 0 and rate() or 1)
        end,
        set = function(q, s)
          r.SetMediaTrackInfo_Value(q, "I_PLAY_OFFSET_FLAG", s == 0 and 1 or 0)
          r.SetMediaTrackInfo_Value(q, "D_PLAY_OFFSET", s / 1000)
        end,
      }, "Plays the whole track later or earlier")
    end,
  }
  local main = DARK and { rows.color, rows.icon, rows.input } or { rows.icon, rows.input }
  if is_midi then
    main[#main + 1] = rows.channel
  end
  main[#main + 1] = rows.delay
  section(
    "track",
    {
      { id = "general", name = "General", rows = main, open = true },
      {
        id = "extra",
        name = "More",
        rows = DARK and { rows.monitor } or { rows.monitor, rows.color },
        hidden = true,
      },
    }
  )
end

-- channel strips
-- --------------------------------------------------------------------------------------------------------------
local SLOT, GAP, PITCH = 20, 1, 21 -- a row of a strip, the space to the next plug-in
local function fx_change(name, fn)
  U.change(name, fn)
end
local function float(t, i)
  if r.TrackFX_GetFloatingWindow(t, i) then
    r.TrackFX_Show(t, i, 2)
  else
    r.TrackFX_Show(t, i, 3)
  end
end
local function add_plugin(t, at, instrument, replace, midi_fx)
  return function(e)
    if not thawed(t) then
      return
    end
    fx_change((replace and "Change plug-in to " or "Insert ") .. e.short, function()
      local n = r.TrackFX_AddByName(t, e.name, false, -1)
      if n < 0 then
        return false
      end
      if at and at < n then
        r.TrackFX_CopyToTrack(t, n, t, at, true)
        n = at
      end
      if replace then
        r.TrackFX_Delete(t, n + 1)
      end
      r.TrackFX_Show(t, n, 3)
    end)
  end
end
local function presets_menu(t, i)
  local now, n = r.TrackFX_GetPresetIndex(t, i)
  local o = {}
  local _, name = r.TrackFX_GetPreset(t, i, "")
  if n == 0 then
    return { { "No presets", off = true } }
  end
  o[1] = {
    "Next",
    function()
      fx_change("Next preset", function()
        r.TrackFX_NavigatePresets(t, i, 1)
      end)
    end,
  }
  o[2] = {
    "Previous",
    function()
      fx_change("Previous preset", function()
        r.TrackFX_NavigatePresets(t, i, -1)
      end)
    end,
  }
  return o, name
end
local function slot_menu(t, i, instrument)
  local on, off = r.TrackFX_GetEnabled(t, i), r.TrackFX_GetOffline(t, i)
  local pre, name = presets_menu(t, i)
  local m = {
    {
      "No Plug-in",
      function()
        if not thawed(t) then
          return
        end
        fx_change("Remove plug-in", function()
          r.TrackFX_Delete(t, i)
        end)
      end,
    },
    { "-" },
    { "Change To", sub = P.menu(instrument, add_plugin(t, i, instrument, true)) },
    { "-" },
    {
      "Bypass",
      function()
        fx_change("Bypass plug-in on/off", function()
          r.TrackFX_SetEnabled(t, i, not on)
        end)
      end,
      on = not on,
    },
    {
      "Offline",
      function()
        fx_change("Plug-in offline on/off", function()
          r.TrackFX_SetOffline(t, i, not off)
        end)
      end,
      on = off,
    },
    { "-" },
    { "Preset" .. (name and name ~= "" and ": " .. name or ""), sub = pre },
    {
      "Rename…",
      function()
        local _, old = r.TrackFX_GetNamedConfigParm(t, i, "renamed_name")
        if not old or old == "" then
          old = P.slot_name(t, i)
        end
        local ok, new =
          r.GetUserInputs("Rename Plug-in", 1, "Name:,extrawidth=120,separator=\n", old)
        if ok then
          fx_change("Rename plug-in", function()
            r.TrackFX_SetNamedConfigParm(t, i, "renamed_name", new)
          end)
        end
      end,
    },
    {
      "Show in FX Window",
      function()
        r.TrackFX_Show(t, i, 1)
      end,
    },
  }
  U.menu(m)
end
-- one plug-in slot. In front of the name appears the power button, behind it the arrows for the
-- menu, as in Logic when the mouse is on it
local carry -- a plug-in or send on its way: {t, i, name}
local targets -- slots of this pass, where it can be dropped
local function plugin(id, t, i, x, yy, w, color)
  local h = px(SLOT)
  local on = r.TrackFX_GetEnabled(t, i) and not r.TrackFX_GetOffline(t, i)
  local a = U.hit(id, x, yy, w, h)
  local c = on and color or C.button
  U.box(x, yy, w, h, px(5), c)
  if a.over then
    U.box(x, yy, w, h, px(5), C.hover, 0.10)
  end
  local name = P.slot_name(t, i)
  local zone = px(16)
  if a.over and not carry then
    U.tip(
      id,
      name
        .. (on and "" or r.TrackFX_GetOffline(t, i) and " (offline)" or " (bypassed)")
        .. "\nClick: open. Left button: bypass. Arrows: menu. Drag: move, with Alt: copy"
    )
    U.icon("power", x, yy, zone, h, M.x < x + zone and 1 or 0.6)
    U.icon("updown", x + w - zone, yy, zone, h, M.x >= x + w - zone and 1 or 0.6)
    U.text(name, x + zone, yy, w - 2 * zone, h, 11, C.button_text, "c")
  else
    U.text(name, x + 1, yy, w - 2, h, 11, on and C.button_text or C.dim, "c")
  end
  targets[#targets + 1] = { t = t, i = i, x = x, y = yy, w = w, h = h }
  local function bypass()
    fx_change("Bypass plug-in on/off", function()
      r.TrackFX_SetEnabled(t, i, not r.TrackFX_GetEnabled(t, i))
    end)
  end
  if a.held and a.moved and not carry then
    carry = { t = t, i = i, name = name, w = w, color = c }
  end
  if a.right or a.click and M.sx >= x + w - zone then
    M.held = nil
    slot_menu(t, i, r.TrackFX_GetInstrument(t) == i)
  elseif a.click and (M.sx < x + zone or M.alt) then
    bypass()
  elseif a.click then
    float(t, i)
  end
end
-- a free slot. more: how much higher it answers than it looks. bare: it stands on a dark ground
local function empty(id, x, yy, w, height, text, click, tip, more, bare)
  local h = px(height)
  local a = U.hit(id, x, yy, w, h + px(more or 0), tip)
  local R = min(px(5), h // 2)
  if not bare then
    U.box(x, yy, w, h, R, C.empty)
  end
  if a.over then
    U.box(x, yy, w, h, R, C.hover, 0.07)
  end
  if text then
    U.text(text, x + px(3), yy, w - px(6), h, 11, a.over and C.dim or C.empty_text, "c")
  elseif a.over then
    U.icon("i_plus", x, yy, w, h, 0.7)
  end
  if a.press then
    M.held = nil
    click(x, yy + h)
  end
end
-- which: "left" or "right" half of a pair
local function button(id, x, yy, w, h, text, color, ink, tip, size, which)
  local a = U.hit(id, x, yy, w, h, tip)
  U.box(x, yy, w, h, px(5), color or C.button, 1, which)
  if a.over then
    U.box(x, yy, w, h, px(5), C.hover, a.held and 0.16 or 0.08, which)
  end
  local m = w < px(24) and 1 or px(2);
  (size == 12 and U.bold or U.text)(
    text,
    x + m,
    yy,
    w - 2 * m,
    h,
    size or 11,
    ink or C.button_text,
    "c"
  )
  return a
end

-- response of REAPER's own equalizer, for the small picture. Formulas: Audio EQ Cookbook by R. Bristow-Johnson
local curves = {}
local function response(t, i, n) -- gain in dB at n places from 20 Hz to 20 kHz
  local key, count = {}, r.TrackFX_GetNumParams(t, i)
  for p = 0, count - 1 do
    key[p + 1] = string.format("%.4f", (r.TrackFX_GetParam(t, i, p)))
  end
  local bands = (count - 4) // 3
  for b = 0, bands - 1 do
    local _, ty = r.TrackFX_GetNamedConfigParm(t, i, "BANDTYPE" .. b)
    local _, e = r.TrackFX_GetNamedConfigParm(t, i, "BANDENABLED" .. b)
    key[#key + 1] = ty .. "/" .. e
  end
  key = n .. ":" .. table.concat(key, " ")
  local guid = r.TrackFX_GetFXGUID(t, i)
  local old = curves[guid]
  if old and old.key == key then
    return old
  end
  local o, set = { key = key }, {}
  local function value(p)
    local _, s = r.TrackFX_GetFormattedParamValue(t, i, p, "")
    return tonumber((s:gsub(",", "."):match("-?[%d.]+"))) or s:match("inf") and -150 or 0
  end
  for b = 0, bands - 1 do
    local _, ty = r.TrackFX_GetNamedConfigParm(t, i, "BANDTYPE" .. b)
    local _, e = r.TrackFX_GetNamedConfigParm(t, i, "BANDENABLED" .. b)
    if e ~= "0" then
      set[#set + 1] =
        { tonumber(ty) or 8, value(b * 3), value(b * 3 + 1), max(0.01, value(b * 3 + 2)) }
    end
  end
  local all = value(bands * 3)
  local SR = 96000
  for k = 1, n do
    local w = 2 * math.pi * 20 * 1000 ^ ((k - 1) / (n - 1)) / SR
    local sum = all
    for _, b in ipairs(set) do
      local ty, w0 = b[1], 2 * math.pi * min(b[2], SR * 0.49) / SR
      local A, cs, sn = 10 ^ (b[3] / 40), math.cos(w0), math.sin(w0)
      local al = sn
        * (math.exp(math.log(2) / 2 * b[4] * w0 / sn) - math.exp(-math.log(2) / 2 * b[4] * w0 / sn))
        / 2
      local b0, b1, b2, a0, a1, a2
      if ty == 0 or ty == 1 then -- shelves
        local s, q = ty == 0 and 1 or -1, 2 * math.sqrt(A) * al
        b0, b1, b2 =
          A * ((A + 1) - s * (A - 1) * cs + q),
          s * 2 * A * ((A - 1) - s * (A + 1) * cs),
          A * ((A + 1) - s * (A - 1) * cs - q)
        a0, a1, a2 =
          (A + 1) + s * (A - 1) * cs + q,
          s * -2 * ((A - 1) + s * (A + 1) * cs),
          (A + 1) + s * (A - 1) * cs - q
      elseif ty == 3 then
        b0, b1, b2, a0, a1, a2 = (1 - cs) / 2, 1 - cs, (1 - cs) / 2, 1 + al, -2 * cs, 1 - al
      elseif ty == 4 then
        b0, b1, b2, a0, a1, a2 = (1 + cs) / 2, -(1 + cs), (1 + cs) / 2, 1 + al, -2 * cs, 1 - al
      elseif ty == 6 then
        b0, b1, b2, a0, a1, a2 = 1, -2 * cs, 1, 1 + al, -2 * cs, 1 - al
      elseif ty == 7 then
        local g = 10 ^ (b[3] / 20)
        b0, b1, b2, a0, a1, a2 = al * g, 0, -al * g, 1 + al, -2 * cs, 1 - al
      elseif ty ~= 5 and ty ~= 10 then
        b0, b1, b2, a0, a1, a2 = 1 + al * A, -2 * cs, 1 - al * A, 1 + al / A, -2 * cs, 1 - al / A
      end
      if b0 then
        local c1, c2 = math.cos(w), math.cos(2 * w)
        local up = b0 * b0 + b1 * b1 + b2 * b2 + 2 * (b0 * b1 + b1 * b2) * c1 + 2 * b0 * b2 * c2
        local dn = a0 * a0 + a1 * a1 + a2 * a2 + 2 * (a0 * a1 + a1 * a2) * c1 + 2 * a0 * a2 * c2
        sum = sum + 10 * math.log(max(up, 1e-12) / max(dn, 1e-12), 10)
      end
    end
    o[k] = sum
  end
  curves[guid] = o
  return o
end
local function find_eq(t)
  for i = 0, r.TrackFX_GetCount(t) - 1 do
    local _, s = r.TrackFX_GetNamedConfigParm(t, i, "fx_ident")
    if s and s:lower():find("reaeq", 1, true) then
      return i
    end
  end
end
local function eq_box(id, t, x, yy, w, h)
  local a = U.hit(id, x, yy, w, h, "Equalizer: click to open, on an empty box to insert ReaEQ")
  local i = find_eq(t)
  U.box(x, yy, w, h, px(5), i and C.number_field or C.empty)
  if a.over then
    U.box(x, yy, w, h, px(5), C.hover, 0.06)
  end
  if not i then
    U.text("EQ", x, yy, w, h, 11, a.over and C.dim or C.empty_text, "c")
    if a.click and thawed(t) then
      fx_change("Insert EQ", function()
        local n = r.TrackFX_AddByName(t, "ReaEQ (Cockos)", false, -1)
        if n < 0 then
          return false
        end
        local at = r.TrackFX_GetInstrument(t) + 1
        if at < n then
          r.TrackFX_CopyToTrack(t, n, t, at, true)
          n = at
        end
        r.TrackFX_Show(t, n, 3)
      end)
    end
    return
  end
  local n = max(8, (w - px(6)))
  local e = response(t, i, n)
  local mid = yy + h / 2
  local on = r.TrackFX_GetEnabled(t, i) and not r.TrackFX_GetOffline(t, i)
  U.rect(x + px(3), floor(mid), n, max(1, px(1)), C.axis)
  local function at(k)
    return max(
      yy + px(2),
      min(yy + h - px(3), mid + 0.5 - e[max(1, min(n, k))] / 18 * (h / 2 - px(3)))
    )
  end
  local ink, thick = on and C.curve or C.dim, 0.75 * U.k -- half as thick as the line
  for k = 1, n do
    local q = at(k)
    local x1 = x + px(3) + k - 1
    U.rect(x1, floor(min(q, mid)), 1, floor(math.abs(q - mid)), ink, 0.22)
    local y1, y2 = (at(k - 1) + q) / 2, (q + at(k + 1)) / 2
    y1, y2 = min(y1, y2, q) - thick, max(y1, y2, q) + thick
    for yk = floor(y1), math.ceil(y2) - 1 do
      U.rect(x1, yk, 1, 1, ink, min(1, yk + 1 - y1, y2 - yk))
    end
  end
  if a.click then
    float(t, i)
  end
  if a.right then
    slot_menu(t, i, false)
  end
end

local AUTO = {
  [0] = { "Trim" },
  { "Read", "read" },
  { "Touch", "touch" },
  { "Write", "write" },
  { "Latch", "latch" },
  { "Preview", "preview" },
}
local function auto_button(id, t, x, yy, w)
  local m = floor(num(t, "I_AUTOMODE"))
  local e = AUTO[m] or AUTO[0]
  local fill = (m > 1) and C[e[2]] or nil
  local a = button(
    id,
    x,
    yy,
    w,
    px(SLOT),
    e[1],
    fill,
    m == 1 and C.read or C.button_text,
    "Automation mode"
  )
  if a.press then
    M.held = nil
    local o = {}
    for _, i in ipairs({ 0, 1, 2, 4, 5, 3 }) do
      o[#o + 1] = {
        ({
          [0] = "Trim (off, moves the whole curve)",
          "Read",
          "Touch",
          "Write",
          "Latch",
          "Latch Preview",
        })[i],
        function()
          each("Automation mode " .. AUTO[i][1], selected_with(t), function(q)
            r.SetTrackAutomationMode(q, i)
          end)
        end,
        on = m == i,
      }
    end
    U.menu(o, x, yy + px(SLOT))
  end
end
local function setting_menu(t, x, yy)
  local function sub(l)
    local o = {}
    for _, e in ipairs(l) do
      o[#o + 1] = e.sub and { e.name, sub = sub(e.sub) }
        or {
          e.name,
          function()
            if not thawed(t) then
              return
            end
            local ok
            fx_change("Channel strip setting " .. e.name, function()
              ok = P.load(t, e.file)
              return ok
            end)
            if not ok then
              r.MB("REAPER cannot read this setting:\n" .. e.file, "Channel Strip Setting", 0)
            end
          end,
        }
    end
    return o
  end
  local list, n = sub(P.settings()), r.TrackFX_GetCount(t)
  if #list == 0 then
    list = { { "No settings saved yet", off = true } }
  end
  list[#list + 1] = { "-" }
  list[#list + 1] = {
    "Save Channel Strip Setting as…",
    function()
      local _, old = r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_setting", "", false)
      while true do
        local ok, name = r.GetUserInputs(
          "Save Channel Strip Setting",
          1,
          "Name:,extrawidth=160,separator=\n",
          old ~= "" and old or tname(t)
        )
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
            r.MB(why or "", "Save Channel Strip Setting", 0)
          end
          r.Undo_OnStateChangeEx2(0, "ReaPertino: Save channel strip setting", 1, -1)
          return
        end
        old = file
      end
    end,
    off = n == 0,
  }
  list[#list + 1] = {
    "Reset Channel Strip",
    function()
      if not thawed(t) then
        return
      end
      fx_change("Reset channel strip", function()
        for i = n - 1, 0, -1 do
          r.TrackFX_Delete(t, i)
        end
        if t ~= r.GetMasterTrack(0) then
          for i = r.GetTrackNumSends(t, 0) - 1, 0, -1 do
            r.RemoveTrackSend(t, 0, i)
          end
        end
        r.SetMediaTrackInfo_Value(t, "D_VOL", 1)
        r.SetMediaTrackInfo_Value(t, "D_PAN", 0)
        r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_setting", "", true)
      end)
    end,
  }
  U.menu(list, x, yy)
end
-- buses: tracks that receive from others stand first
local function is_below(t, p)
  while t do
    if t == p then
      return true
    end
    t = r.GetParentTrack(t)
  end
  return false
end
local function bus_menu(t, pick)
  local bus, rest = {}, {}
  for i = 0, r.CountTracks(0) - 1 do
    local q = r.GetTrack(0, i)
    if q ~= t and not is_below(t, q) then
      table.insert(r.GetTrackNumSends(q, -1) > 0 and bus or rest, {
        ("%d  %s"):format(i + 1, tname(q)),
        function()
          pick(q)
        end,
      })
    end
  end
  local o = {}
  for _, e in ipairs(bus) do
    o[#o + 1] = e
  end
  if #bus > 0 then
    o[#o + 1] = { "-" }
  end
  local many = {}
  for a = 1, #rest, 30 do
    local s = { table.unpack(rest, a, min(a + 29, #rest)) }
    many[#many + 1] =
      { ("Tracks %s to %s"):format(s[1][1]:match("^%d+"), s[#s][1]:match("^%d+")), sub = s }
  end
  if #many == 1 then
    many[1][1] = "Tracks"
  end
  for _, e in ipairs(many) do
    o[#o + 1] = e
  end
  o[#o + 1] = { "-" }
  o[#o + 1] = {
    "New Bus",
    function()
      pick(nil)
    end,
  }
  return o
end
local function add_send(t)
  return function(q)
    U.change("New send", function()
      if not q then
        local n = r.CountTracks(0)
        r.InsertTrackAtIndex(n, true)
        q = r.GetTrack(0, n)
        local used, k = {}, 1
        for i = 0, n - 1 do
          used[tname(r.GetTrack(0, i)):lower()] = true
        end
        while used["bus " .. k] do
          k = k + 1
        end
        r.GetSetMediaTrackInfo_String(q, "P_NAME", "Bus " .. k, true)
      end
      for _, z in ipairs(selected_with(t)) do
        if z ~= q then
          r.CreateTrackSend(z, q)
        end
      end
    end)
  end
end
local function send_slot(id, t, s, x, yy, w)
  local h, kw = px(SLOT), U.size("sendknob")
  local bw = w - kw - px(2)
  local a = U.hit(
    id,
    x,
    yy,
    bw,
    h,
    "Send to " .. tname(s.to) .. "\nClick: show this bus at the right. Right-click: menu"
  )
  local c = s.mute and C.button or C.fx
  U.box(x, yy, bw, h, px(5), c)
  if a.over then
    U.box(x, yy, bw, h, px(5), C.hover, 0.1)
  end
  if right_send == s.to then
    U.rect(x + bw - px(3), yy + px(5), max(1, px(1.5)), h - px(10), C.button_text)
  end
  U.text(tname(s.to), x + px(3), yy, bw - px(6), h, 11, s.mute and C.dim or C.button_text, "c")
  if a.click then
    right_send = right_send ~= s.to and s.to or nil
    U.dirty = true
  end
  if a.right then
    local list = bus_menu(t, add_send(t))
    local function set(name, k, v)
      return function()
        U.change(name, function()
          r.SetTrackSendInfo_Value(t, 0, s.i, k, v)
        end)
      end
    end
    U.menu({
      {
        "No Send",
        function()
          U.change("Remove send", function()
            r.RemoveTrackSend(t, 0, s.i)
          end)
        end,
      },
      { "-" },
      { "Mute", set("Mute send on/off", "B_MUTE", s.mute and 0 or 1), on = s.mute },
      { "-" },
      { "Post Pan", set("Send mode", "I_SENDMODE", 0), on = s.mode == 0 },
      { "Pre Fader", set("Send mode", "I_SENDMODE", 3), on = s.mode == 3 },
      { "Pre Plug-ins", set("Send mode", "I_SENDMODE", 1), on = s.mode == 1 },
      { "-" },
      { "New Send", sub = list },
      {
        "Go to " .. tname(s.to),
        function()
          U.change("Select track", function()
            r.SetOnlyTrackSelected(s.to)
            r.SetMixerScroll(s.to)
          end)
        end,
      },
    })
  end
  -- its knob: the fader law of REAPER, half way up is about -16 dB
  local ky = yy + (h - kw) // 2
  local b = U.hit(
    id .. "_level",
    x + w - kw,
    yy,
    kw,
    h,
    "Send level: " .. r.mkvolstr("", s.vol) .. "\nDrag, double-click to type, Alt-click for 0 dB"
  )
  local v = r.DB2SLIDER(db(s.vol)) / 1000
  U.image("sendknob", x + w - kw, ky, s.mute and 0.5 or 1, floor(v * 60 + 0.5))
  -- how: 0 while dragging, 1 the end of it (REAPER ignores the value then), -1 at once
  local function level(n, how)
    r.SetTrackSendUIVol(t, s.ui, n, how)
  end
  if b.press and M.alt or b.double and M.alt then
    level(1, -1)
    M.held = nil
  elseif b.double then
    M.held = nil
    local old = string.format("%.1f", db(s.vol))
    local ok, q = r.GetUserInputs("Send Level", 1, "dB:,separator=\n", old)
    q = ok and q ~= old and amount(q)
    if q then
      level(gain(min(12, q)), -1)
    end
  elseif b.press then
    drag = { id = id, v = v, name = "Send level" }
  elseif b.held and b.moved and drag and drag.id == id then
    drag.now = max(0, min(1, drag.v - b.dy / U.k / (M.shift and 1200 or 150)))
    level(gain(r.SLIDER2DB(drag.now * 1000)), 0)
    U.dirty = true
  end
  if b.release and drag and drag.id == id then
    if drag.now then
      level(gain(r.SLIDER2DB(drag.now * 1000)), 1)
    end
    drag = nil
  end
end

-- 1: the long lines
local FADER = {
  { 12, 1 },
  { 6, 1 },
  { 0, 1 },
  { -6, 1 },
  { -12, 1 },
  { -24, 1 },
  { -42, 1 },
  { -150, 1 },
  { 10 },
  { 8 },
  { 4 },
  { 2 },
  { -2 },
  { -4 },
  { -8 },
  { -10 },
  { -15 },
  { -18 },
  { -21 },
  { -27 },
  { -30 },
  { -34 },
  { -38 },
  { -48 },
  { -56 },
  { -66 },
}
local NUMBERS = { 0, 3, 6, 9, 12, 15, 18, 21, 24, 30, 35, 40, 45, 50, 60 }
local function law(d)
  return r.DB2SLIDER(d) / 1000
end
local function volume_text(v)
  local d = db(v)
  return d <= -149 and "-inf" or (plain("%.1f")(d))
end
-- the groups of a track, REAPER has them for each property. Ours take volume, mute and solo together
local LINKS =
  { "VOLUME_LEAD", "VOLUME_FOLLOW", "MUTE_LEAD", "MUTE_FOLLOW", "SOLO_LEAD", "SOLO_FOLLOW" }
local function groups_of(t)
  local m = 0
  for _, n in ipairs(LINKS) do
    m = m | r.GetSetTrackGroupMembership(t, n, 0, 0)
  end
  return m & 0xFFFFFFFF
end
local function group_name(i)
  local _, n = r.GetSetProjectInfo_String(0, "TRACK_GROUP_NAME:" .. i, "", false)
  return n
end
local function group_slot(id, t, x, yy, w)
  local m, o = groups_of(t), {}
  for i = 0, 31 do
    if m >> i & 1 == 1 then
      o[#o + 1] = i + 1
    end
  end
  local a = U.hit(id, x, yy, w, px(20), "Group: volume, mute and solo of its tracks go together")
  local n = #o == 1 and group_name(o[1]) or ""
  U.box(x, yy, w, px(20), px(5), #o > 0 and C.button or C.empty)
  if a.over then
    U.box(x, yy, w, px(20), px(5), C.hover, 0.07)
  end
  U.text(
    #o == 0 and "Group"
      or #o == 1 and (n ~= "" and o[1] .. ": " .. n or "Group " .. o[1])
      or table.concat(o, ", "),
    x + px(3),
    yy,
    w - px(6),
    px(20),
    11,
    #o > 0 and C.button_text or a.over and C.dim or C.empty_text,
    "c"
  )
  if not a.press then
    return
  end
  M.held = nil
  local list, menu = selected_with(t), {}
  local function set(name, mask, value)
    return function()
      U.change(name, function()
        for _, q in ipairs(list) do
          for _, l in ipairs(LINKS) do
            r.GetSetTrackGroupMembership(q, l, mask, value)
          end
        end
      end)
    end
  end
  menu[1] = { "No Group", set("Leave groups", 0xFFFFFFFF, 0), on = #o == 0 }
  menu[2] = { "-" }
  for i = 1, 16 do
    local on, name = m >> (i - 1) & 1 == 1, group_name(i)
    menu[#menu + 1] = {
      "Group " .. i .. (name ~= "" and ": " .. name or ""),
      set(on and "Leave group " .. i or "Join group " .. i, 1 << (i - 1), on and 0 or 1 << (i - 1)),
      on = on,
    }
  end
  menu[#menu + 1] = { "-" }
  menu[#menu + 1] = {
    "Group Settings…",
    function()
      U.change("Select track", function()
        if not r.IsTrackSelected(t) then
          r.SetOnlyTrackSelected(t)
        end
      end)
      r.Main_OnCommand(40772, 0)
    end,
  }
  U.menu(menu, x, yy + px(20))
end
local function reductions(t) -- the plug-ins that tell how much they turn down
  local o = {}
  for i = 0, r.TrackFX_GetCount(t) - 1 do
    if
      r.TrackFX_GetEnabled(t, i)
      and not r.TrackFX_GetOffline(t, i)
      and r.TrackFX_GetNamedConfigParm(t, i, "GainReduction_dB")
    then
      o[#o + 1] = i
    end
  end
  return o
end
local function midi_effects(pick)
  local l, js = {}, {}
  for _, e in ipairs(P.all()) do
    if e.category == "MIDI" and not e.instrument then
      table.insert(e.kind == "JS" and js or l, {
        e.short,
        function()
          pick(e)
        end,
      })
    end
  end
  if #l > 0 and #js > 0 then
    l[#l + 1] = { "-" }
    l[#l + 1] = { "REAPER JSFX", sub = js }
  elseif #l == 0 then
    l = js
  end
  return #l > 0 and l or { { "No MIDI effects found", off = true } }
end
-- the rows of both strips, so that they stand side by side: how many plug-ins, sends and MIDI
-- effects the longer one has, and the upper edge of every part, counted
-- from the lower edge of the panel at 100%. The places are Logic's
local W = 71 -- width of a strip's parts
local function measure(list)
  local fx, sn, mid, any = 0, 0, 0, false
  for _, t in ipairs(list) do
    local inst = r.TrackFX_GetInstrument(t)
    mid = max(mid, inst)
    any = any or inst >= 0 or select(2, input_name(t)) and t ~= r.GetMasterTrack(0)
    fx = max(fx, r.TrackFX_GetCount(t) - inst - 1)
    if t ~= r.GetMasterTrack(0) then
      sn = max(sn, r.GetTrackNumSends(t, 0))
    end
  end
  local s = {
    name = 23,
    mute = 52,
    rec = 74,
    scale = 221,
    field = 266,
    pan = 310,
    auto = 339,
    group = 365,
    out = 391,
  }
  s.sends = sn
  s.fx = fx
  s.mid = mid
  s.sendh = sn == 0 and 20 or sn * PITCH + 9
  s.send = 399 + s.sendh
  s.fxh = fx == 0 and 20 or fx * PITCH + 10
  s.effect = s.send + 9 + s.fxh
  s.input = s.effect + 8 + 20
  s.midh = mid == 0 and 20 or mid * PITCH + 9
  s.midi = any and s.input + 8 + s.midh or s.input
  s.eq = s.midi + 9 + 29
  s.gain = s.eq + 4 + 8
  s.setting = s.gain + 8 + 20
  s.all = s.setting + 8
  return s
end
-- one strip, x and width of its half. The settings of region and track lie over it, down to the row
-- "top"; what is below that row answers
local function strip(side, t, x0, w0, top, S, base)
  local master = t == r.GetMasterTrack(0)
  local id = function(s)
    return side .. s
  end
  local w = min(w0 - px(6), px(W))
  local x = x0 + (w0 - w) // 2
  local half = (w - px(3)) // 2
  local x2 = x + w - half
  local H, R = px(20), px(5)
  -- shown at all, upper edge
  local function at(v, h)
    local yy = base - px(v)
    return yy + px(h or 20) > top and yy < U.h, yy
  end
  U.clip(x0, top, w0, U.h - top)
  -- name
  local ok, yy = at(S.name, 18)
  local n = tname(t)
  if ok then
    local nx, nw = x0 + px(5), w0 - px(10)
    if not U.typing(id("_name"), nx, yy, nw, px(18), 11, C.text, "c") then
      U.text(n, nx, yy, nw, px(18), 11, C.text, "c")
    end
    local a =
      U.hit(id("_namebox"), nx, yy, nw, px(18), not master and "Double-click to rename" or nil)
    if a.double and not master then
      rename_track(t, id("_name"))
      M.held = nil
    elseif a.click and side == "R" and not master then
      U.change("Select track", function()
        r.SetOnlyTrackSelected(t)
        r.SetMixerScroll(t)
      end)
    elseif a.right and not master then
      U.menu({
        {
          "Rename",
          function()
            rename_track(t, id("_name"))
          end,
        },
        {
          "Select in Track List",
          function()
            U.change("Select track", function()
              r.SetOnlyTrackSelected(t)
            end)
          end,
        },
        { "-" },
        {
          "Freeze",
          function()
            r.SetOnlyTrackSelected(t)
            r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_FREEZE_ON"), 0)
          end,
        },
        {
          "Unfreeze",
          function()
            r.SetOnlyTrackSelected(t)
            r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_FREEZE_OFF"), 0)
          end,
        },
      })
    end
  end
  -- mute, solo
  ok, yy = at(S.mute)
  if ok then
    local mute = r.GetMediaTrackInfo_Value(t, "B_MUTE") == 1
    if not master then
      local _, m = r.GetTrackUIMute(t)
      mute = m
    end
    if button(id("_mute"), x, yy, half, H, "M", mute and C.mute, nil, "Mute", 12).click then
      U.change(master and "Mute output on/off" or "Mute track on/off", function()
        if master then
          r.SetMediaTrackInfo_Value(t, "B_MUTE", mute and 0 or 1)
        else
          r.SetTrackUIMute(t, -1, 0)
        end
      end)
    end
    local solo
    if master then
      solo = r.AnyTrackSolo(0)
    else
      solo = num(t, "I_SOLO") > 0
    end
    if
      button(
        id("_solo"),
        x2,
        yy,
        half,
        H,
        "S",
        solo and C.solo,
        solo and { 20, 20, 20 },
        master and "Lit when any track is solo. Click: end all solos" or "Solo",
        12
      ).click
    then
      if not master then
        U.change("Solo track on/off", function()
          r.SetTrackUISolo(t, -1, 0)
        end)
      elseif solo then
        r.Main_OnCommand(40340, 0)
        U.dirty = true
      end
    end
  end
  -- record, input
  ok, yy = at(S.rec)
  if ok and master then
    if
      button(id("_bounce"), x2, yy, half, H, "Bnc", nil, nil, "Bounce: render the project", 12).click
    then
      r.Main_OnCommand(40015, 0)
    end
  elseif ok then
    -- one button in two halves
    local rw = (half - px(1)) // 2 + 1
    local iw = half - px(1) - rw
    local arm, mon = num(t, "I_RECARM") == 1, floor(num(t, "I_RECMON"))
    if
      button(id("_arm"), x2, yy, rw, H, "R", arm and C.rec, nil, "Record enable", 12, "left").click
    then
      U.change("Record enable on/off", function()
        r.SetTrackUIRecArm(t, -1, 0)
      end)
    end
    if
      button(
        id("_monitor"),
        x2 + half - iw,
        yy,
        iw,
        H,
        mon == 0 and "I" or "",
        nil,
        nil,
        "Input monitoring",
        12,
        "right"
      ).click
    then
      U.change("Input monitoring on/off", function()
        r.SetTrackUIInputMonitor(t, mon > 0 and 0 or 1, 0)
      end)
    end
    if mon > 0 then
      local bw = max(2, px(2))
      U.rect(x2 + half - iw + (iw - bw) // 2, yy + px(6), bw, px(8), C.input, mon == 2 and 0.6 or 1)
    end
  end
  -- fader, scale and meter: one length, as in Logic
  -- the row of the highest line and of 0 on the scale
  local travel = px(136)
  local zero = base - px(S.scale)
  local _, vol = r.GetTrackUIVolPan(t)
  local capw, caph = U.size("cap")
  if zero + travel + px(8) > top and zero < U.h then
    local line = floor(17 * U.k + 0.5) -- row of the line on the cap
    local function place(d)
      return zero + floor((1 - law(d)) * travel + 0.5)
    end
    local gx, gw = x + px(17), px(2)
    local lw = max(1, px(1))
    U.rect(gx, zero - px(1), gw, travel + px(2) + lw, C.slit)
    for _, e in ipairs(FADER) do
      local long = e[2] and px(11) or px(4)
      if e[1] == 0 then
        U.rect(gx - px(11), place(0), px(11), lw, C.text)
      else
        U.rect(gx - long, place(e[1]), long, lw, C.dash)
      end
    end
    -- the meter: numbers, dashes, a dot for every dB, then a dark block with two bars
    local mx, bar, gap = x + px(52), px(3), px(2)
    local mw = 2 * bar + 3 * gap
    U.box(mx, zero - px(2), mw, travel + px(4), px(2), C.block)
    for d = 0, 60, 1 do
      if d <= 50 or d % 2 == 0 then
        U.rect(mx - px(1), zero + floor((1 - U.level(-d)) * travel + 0.5), lw, lw, C.dot)
      end
    end
    for _, d in ipairs(NUMBERS) do
      local ly = zero + floor((1 - U.level(-d)) * travel + 0.5)
      U.text(tostring(d), mx - px(25), ly - px(6), px(20), px(12) + lw, 7, C.number, "r")
      U.rect(mx - px(4), ly, px(3), lw, C.dash)
    end
    U.meter(id("_meter"), mx + gap, zero, bar, gap, travel, function()
      if not alive(t) then
        return -150, -150
      end
      return db(r.Track_GetPeakInfo(t, 0)), db(r.Track_GetPeakInfo(t, 1))
    end, top)
    -- the cap. The dB value under the mouse stays under it
    local function set(d, done)
      local v = gain(max(-150, min(12, d)))
      r.SetTrackUIVolume(t, v, false, done, 0)
      U.dirty = true
    end
    local a = U.hit(
      id("_fader"),
      x,
      zero - line,
      px(30),
      travel + caph,
      not drag and "Volume. Drag, with Shift for small steps, double-click or Alt-click for 0 dB"
        or nil
    )
    local v = law(db(vol))
    if (a.press and M.alt) or a.double then
      set(0, true)
      M.held = nil
    elseif a.press then
      drag = { id = id("_fader"), v = v, y = M.y, t = t, name = "Volume" }
    elseif a.held and drag and drag.id == id("_fader") and drag.t == t and a.moved then
      if drag.fine ~= M.shift then
        drag.fine, drag.v, drag.y = M.shift, drag.now or drag.v, M.y
      end
      drag.now = max(0, min(1, drag.v - (M.y - drag.y) / travel * (M.shift and 0.1 or 1)))
      set(r.SLIDER2DB(drag.now * 1000), false)
      v = drag.now
    end
    if a.release and drag and drag.id == id("_fader") and drag.t == t then
      if drag.now then
        set(r.SLIDER2DB(drag.now * 1000), true)
      end
      drag = nil
    end
    local cx, cy = gx + (gw - capw) // 2, zero - line + floor((1 - v) * travel + 0.5)
    U.image("cap", cx, cy)
    if a.over or a.held then
      U.box(cx + 1, cy + 1, capw - 2, line * 2 - 1, px(4), C.hover, 0.07)
    end
  end
  -- volume and peak
  ok, yy = at(S.field)
  if ok then
    local function set(d)
      r.SetTrackUIVolume(t, gain(max(-150, min(12, d))), false, true, 0)
      U.dirty = true
    end
    U.box(x, yy, half, H, R, C.number_field)
    U.box(x2, yy, half, H, R, C.number_field)
    local q = U.hit(id("_value"), x, yy, half, H, "Volume in dB: double-click to type")
    if not U.typing(id("_value"), x + px(3), yy, half - px(6), H, 11, C.text, "c") then
      U.text(volume_text(vol), x + px(1), yy, half - px(2), H, 11, C.text, "c")
    end
    if q.double then
      M.held = nil
      ask(id("_value"), volume_text(vol), function(s)
        local d = s:lower():find("inf") and -150 or amount(s)
        if d and alive(t) then
          set(d)
        end
      end)
    end
    local peak = max(r.Track_GetPeakHoldDB(t, 0, false), r.Track_GetPeakHoldDB(t, 1, false)) * 100
    U.text(
      peak <= -149 and "" or plain(peak <= -99.95 and "%.0f" or "%.1f")(peak),
      x2 + px(1),
      yy,
      half - px(2),
      H,
      11,
      peak > 0 and C.clip or C.peak,
      "c"
    )
    if U.hit(id("_peak"), x2, yy, half, H, "Highest level: click to clear").click then
      for i = 0, 1 do
        r.Track_GetPeakHoldDB(t, i, true)
      end
      U.dirty = true
    end
  end
  -- pan
  local kw = U.size("knob")
  ok, yy = at(S.pan, 36)
  if ok then
    local _, _, pan = r.GetTrackUIVolPan(t)
    local kx = x + (w - kw) // 2
    local a =
      U.hit(id("_pan"), kx, yy, kw, kw, "Pan. Drag, double-click to type, Alt-click for the middle")
    local function set(v, done)
      r.SetTrackUIPan(t, max(-1, min(1, v)), false, done, 0)
      U.dirty = true
    end
    if a.press and M.alt then
      set(0, true)
      M.held = nil
    elseif a.double then
      M.held = nil
      ask(
        id("_pan"),
        tostring(floor(pan * 64 + (pan < 0 and -0.5 or 0.5) + (pan < 0 and 0.999 or 0))),
        function(s)
          local v = amount(s)
          if v and alive(t) then
            set(v / 64, true)
          end
        end
      )
    elseif a.press then
      drag = { id = id("_pan"), v = pan, t = t, name = "Pan" }
    elseif a.held and a.moved and drag and drag.id == id("_pan") and drag.t == t then
      drag.now = max(-1, min(1, drag.v - (a.dy - a.dx) / U.k / (M.shift and 600 or 75)))
      set(drag.now, false)
      pan = drag.now
    end
    if a.release and drag and drag.id == id("_pan") and drag.t == t then
      if drag.now then
        set(drag.now, true)
      end
      drag = nil
    end
    U.image("knob", kx, yy, 1, floor((pan + 1) * 50 + 0.5))
    if U.edit and U.edit.id == id("_pan") then
      U.box(kx, yy + kw // 2 - px(8), kw, px(16), px(3), C.number_field)
      U.typing(id("_pan"), kx + px(2), yy + kw // 2 - px(8), kw - px(4), px(16), 11, C.text, "c")
    elseif a.over or a.held then
      local v = floor(math.abs(pan) * 64 + 0.5)
      U.text(v == 0 and "0" or (pan < 0 and "-" or "+") .. v, kx, yy, kw, kw, 11, C.text, "c")
    end
  end
  ok, yy = at(S.auto)
  if ok then
    auto_button(id("_auto"), t, x, yy, w)
  end
  ok, yy = at(S.group)
  if ok and not master then
    group_slot(id("_group"), t, x, yy, w)
  end
  -- output
  ok, yy = at(S.out)
  if ok then
    local to, name = target(t)
    if master then
      local a = button(id("_out"), x, yy, w, H, name, DARK and C.empty, C.value, "Hardware outputs")
      if a.click then
        r.Main_OnCommand(42235, 0)
      end
    else
      local a = button(id("_out"), x, yy, w, H, name, nil, nil, "Output")
      if a.press then
        M.held = nil
        local on = num(t, "B_MAINSEND") == 1
        local p = r.GetParentTrack(t)
        U.menu(
          {
            {
              p and tname(p) .. " (its stack)" or "Stereo Out",
              function()
                each("Track output", selected_with(t), function(q)
                  r.SetMediaTrackInfo_Value(q, "B_MAINSEND", 1)
                end)
              end,
              on = on,
            },
            {
              "No Output (sends only)",
              function()
                each("Track output", selected_with(t), function(q)
                  r.SetMediaTrackInfo_Value(q, "B_MAINSEND", 0)
                end)
              end,
              on = not on,
            },
            { "-" },
            {
              "Show All Routing…",
              function()
                U.change("Select track", function()
                  r.SetOnlyTrackSelected(t)
                end)
                r.Main_OnCommand(40293, 0)
              end,
            },
          },
          x,
          yy + H
        )
      end
    end
  end
  -- sends. Behind the last one a free slot, half as high when no other strip needs the room
  local count, inst = r.TrackFX_GetCount(t), r.TrackFX_GetInstrument(t)
  if not master then
    local list = sends(t)
    local kn = U.size("sendknob")
    local bw = w - kn - px(2)
    for k = 1, #list + 1 do
      local s = list[k]
      local v = S.send - (k - 1) * PITCH
      local free = k <= max(1, S.sends)
      ok, yy = at(v)
      if ok and s then
        send_slot(id("_send") .. k, t, s, x, yy, w)
      elseif ok then
        local a = empty(
          id("_newsend"),
          x,
          yy,
          bw,
          free and 20 or 9,
          #list == 0 and "Send" or nil,
          function(ax, ay)
            U.menu(bus_menu(t, add_send(t)), ax, ay)
          end,
          "New send",
          not free and 6
        )
        if free then
          U.box(x + w - kn, yy + (H - kn) // 2, kn, kn, kn // 2, C.empty)
        end
      end
    end
  end
  -- audio effects, on a dark ground as long as the longer list
  local bottom = S.effect - S.fxh
  ok, yy = at(S.effect, S.fxh)
  if ok then
    U.box(x, yy, w, px(S.fxh), R, C.empty)
    for k = 1, count - inst - 1 do
      local i = inst + k
      local s, fy = at(S.effect - (k - 1) * PITCH)
      if s then
        plugin(id("_fx") .. i, t, i, x, fy, w, C.fx)
      end
    end
    local k = count - inst - 1
    local rest = S.fxh - k * PITCH
    local h = min(20, rest)
    local s, fy = at(S.effect - k * PITCH, h)
    if s then
      empty(id("_newfx"), x, fy, w, h, k == 0 and "Audio FX" or nil, function(ax, ay)
        U.menu(P.menu(false, add_plugin(t)), ax, ay)
      end, "Insert a plug-in", h < 20 and 6, true)
      targets[#targets + 1] = { t = t, i = count, x = x, y = fy, w = w, h = px(h) }
    end
  end
  -- instrument or input
  ok, yy = at(S.input)
  if ok then
    if inst >= 0 then
      plugin(id("_inst"), t, inst, x, yy, w, C.instrument)
    elseif master then
      local mono = r.GetToggleCommandState(40917) == 1
      if button(id("_mono"), x, yy, w, H, "", nil, nil, "Stereo or mono output").click then
        r.Main_OnCommand(40917, 0)
        U.dirty = true
      end
      U.icon(mono and "i_mono" or "i_stereo", x, yy, w, H, 0.95)
    else
      local n, is_midi = input_name(t)
      local folder, v = num(t, "I_FOLDERDEPTH") == 1, floor(num(t, "I_RECINPUT"))
      local ix, side2 = x, nil
      if not is_midi and v >= 0 and v & 2048 == 0 and not folder then
        local both = v & 1024 ~= 0
        local bw = px(20)
        ix, side2 = x + bw + px(1), "right"
        if
          button(
            id("_format"),
            x,
            yy,
            bw,
            H,
            "",
            nil,
            nil,
            both and "Stereo input: click for mono" or "Mono input: click for stereo",
            11,
            "left"
          ).click
        then
          each("Input format", selected_with(t), function(q)
            local o = floor(num(q, "I_RECINPUT"))
            if o < 0 or o & 4096 ~= 0 or o & 2048 ~= 0 then
              return false
            end
            r.SetMediaTrackInfo_Value(q, "I_RECINPUT", both and o & ~1024 or o | 1024)
          end)
        end
        U.icon(both and "i_stereo" or "i_mono", x, yy, bw, H, 0.95)
        n = n:gsub("^Input ", "In ")
      end
      local a = button(
        id("_input"),
        ix,
        yy,
        x + w - ix,
        H,
        folder and "Stack" or n,
        nil,
        (n == "No Input" or folder) and C.set_text or nil,
        "Input. The menu also has the instruments",
        11,
        side2
      )
      if a.press then
        M.held = nil
        U.menu(
          {
            { "Instrument", sub = P.menu(true, add_plugin(t, 0, true)) },
            {
              "Input…",
              function()
                input_menu(t, ix, yy)
              end,
            },
          },
          ix,
          yy + H
        )
      end
    end
  end
  -- MIDI effects: what stands in front of the instrument
  if S.midi > S.input and not master and (inst >= 0 or select(2, input_name(t))) then
    local k = max(0, inst)
    for i = 0, k - 1 do
      ok, yy = at(S.midi - i * PITCH)
      if ok then
        plugin(id("_midi") .. i, t, i, x, yy, w, C.midifx)
      end
    end
    local h = min(20, S.midh - k * PITCH)
    ok, yy = at(S.midi - k * PITCH, h)
    if ok then
      empty(id("_newmidi"), x, yy, w, h, k == 0 and "MIDI FX" or nil, function(ax, ay)
        U.menu(midi_effects(add_plugin(t, k)), ax, ay)
      end, "Insert a MIDI effect", h < 20 and 6)
    end
  end
  ok, yy = at(S.eq, 29)
  if ok then
    eq_box(id("_eq"), t, x, yy, w, px(29))
  end
  ok, yy = at(S.gain, 8)
  if ok then
    local list = reductions(t)
    local a = U.hit(
      id("_gain"),
      x,
      yy,
      w,
      px(8),
      #list > 0 and "Gain reduction: click to open the compressor"
        or "Gain reduction: no compressor on this strip"
    )
    U.box(x, yy, w, px(8), px(3), #list > 0 and C.number_field or C.empty)
    if #list > 0 then
      U.reduction(id("_reduction"), x + px(2), yy + px(2), w - px(4), px(4), function()
        if not alive(t) then
          return 0
        end
        local v = 0
        for _, i in ipairs(list) do
          local g, s = r.TrackFX_GetNamedConfigParm(t, i, "GainReduction_dB")
          v = max(v, g and math.abs(tonumber(s) or 0) or 0)
        end
        return v
      end, top)
      if a.click then
        float(t, list[1])
      end
    end
  end
  ok, yy = at(S.setting)
  if ok then
    local _, s = r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_setting", "", false)
    local a = button(
      id("_setting"),
      x,
      yy,
      w,
      H,
      s ~= "" and s or "Setting",
      nil,
      s == "" and C.set_text or nil,
      "Channel strip settings: load and save all plug-ins of this strip"
    )
    if a.press then
      M.held = nil
      setting_menu(t, x, yy + H)
    end
  end
  U.clip()
end

-- a plug-in on its way
local function drop()
  if not carry then
    U.over = nil
    return
  end
  if M.held and not M.released then
    local best
    for _, q in ipairs(targets) do
      if
        M.x >= q.x - px(8)
        and M.x < q.x + q.w + px(8)
        and M.y >= q.y - px(GAP)
        and M.y <= q.y + q.h + px(GAP)
      then
        best = q
      end
    end
    carry.to = best
    local s, c = best, carry
    U.over = function()
      if s then
        U.rect(s.x, s.y + (s.t == c.t and s.i > c.i and s.h or -px(2)), s.w, px(2), C.text)
      end
      U.box(M.x - c.w // 2, M.y - px(9), c.w, px(SLOT), px(4), c.color, 0.8)
      U.text(
        c.name .. (M.alt and "  +" or ""),
        M.x - c.w // 2 + px(5),
        M.y - px(9),
        c.w - px(10),
        px(SLOT),
        11,
        C.button_text,
        "c"
      )
    end
    U.dirty = true
    return
  end
  local c, q = carry, carry.to
  carry, U.over = nil, nil
  U.dirty = true
  if not q or not alive(c.t) or not alive(q.t) or c.t == q.t and (q.i == c.i and not M.alt) then
    return
  end
  if not thawed(q.t) or not M.alt and not thawed(c.t) then
    return
  end
  U.change(M.alt and "Copy plug-in" or "Move plug-in", function()
    local at = q.i
    local n = r.TrackFX_GetCount(q.t)
    if c.t == q.t and not M.alt and at >= n then
      at = n - 1
    end
    r.TrackFX_CopyToTrack(c.t, c.i, q.t, at, not M.alt)
  end)
end

-- the panel
-- -----------------------------------------------------------------------------------------------------------------
local shown
-- the settings scroll when they are higher than the window
local scroll, stack = 0, 0
-- how far the strips are scrolled to show what lies under the settings, in pixels
local lift = 0
local function draw()
  Q.hold(true)
  FIELD = max(40, min(64, floor(U.w / U.k) - 130))
  find_track()
  targets = {}
  local limit = U.h -- first the strips: the settings lie over them
  y = -scroll
  local list = regions()
  -- colours are for what was selected when they opened
  local what = tostring(track) .. tostring(list[1]) .. #list
  if what ~= shown then
    shown, U.pop = what, nil
  end
  local before = stack
  -- the strips have to know the height of the settings: the height of the last pass counts, and a
  -- change draws once more
  local top = max(0, before - scroll)
  U.note_hit(U.h - px(4)) -- a message lies over the strips and takes the click
  if top < limit - px(60) then
    U.rect(0, top, U.w, U.h - top, C.panel)
    local send = right_send and alive(right_send) and right_send or nil
    local to = send or not track and r.GetMasterTrack(0) or track and target(track)
    local two = to and U.w >= px(150)
    local w = two and U.w // 2 or U.w
    local S = measure(track and { track, two and to or nil } or { to })
    local most = max(0, px(S.all) - (U.h - top))
    lift = max(0, min(most, lift))
    local base = U.h + lift
    -- no track: the output keeps its place
    if track then
      strip("L", track, 0, w, top, S, base)
    elseif not two then
      strip("R", to, 0, w, top, S, base)
    end
    if two then
      U.rect(w, top, 1, U.h - top, C.split)
      strip("R", to, w + 1, U.w - w - 1, top, S, base)
    end
    if most > 0 and M.on and M.y >= top then -- a slim bar shows that there is more
      local room = U.h - top - px(8)
      local part = max(px(24), room * (U.h - top) // px(S.all))
      U.box(
        U.w - px(5),
        top + px(4) + floor((room - part) * (1 - lift / most)),
        px(3),
        part,
        px(1),
        C.hover,
        0.22
      )
      if M.wheel ~= 0 and U.inside(0, top, U.w, U.h - top) then
        lift = max(0, min(most, lift + M.wheel // 120 * px(PITCH)))
        M.wheel = 0
        U.dirty = true
      end
    end
  end
  U.clip(0, 0, U.w, min(U.h, max(0, top)))
  U.rect(0, 0, U.w, top, C.panel)
  region_section(list)
  track_section(track)
  U.rect(0, y - 1, U.w, 1, C.edge)
  stack = y + scroll
  if stack ~= before then
    U.dirty = true
  end
  U.clip()
  Q.hold(false)
  local most = max(0, stack - U.h)
  if M.wheel ~= 0 and most > 0 and M.y < top then
    scroll = scroll - M.wheel // 120 * px(ROW)
    U.dirty = true
  end
  local s = max(0, min(most, scroll))
  if s ~= scroll then
    scroll = s
    U.dirty = true
  end
  drop()
  U.note_draw()
  -- what was dragged is not shown any more: its change still needs its undo step
  if drag and (M.released or not M.held) then
    if drag.changed and drag.last ~= 0 or drag.now then
      r.Undo_OnStateChangeEx2(0, "ReaPertino: " .. drag.name, -1, -1)
    end
    drag = nil
  end
end

-- everything that is shown, as one text: when it changes, the panel is drawn again
local function signature()
  find_track()
  local o = {}
  local function add(v)
    o[#o + 1] = tostring(v)
  end
  add(r.GetProjectStateChangeCount(0))
  add(r.CountSelectedMediaItems(0))
  add(r.CountTracks(0))
  for i = 0, min(8, r.CountSelectedMediaItems(0)) - 1 do
    local it = r.GetSelectedMediaItem(0, i)
    add(it)
    for _, k in ipairs({
      "D_POSITION",
      "D_LENGTH",
      "B_MUTE",
      "B_LOOPSRC",
      "C_LOCK",
      "D_FADEINLEN",
      "D_FADEOUTLEN",
      "D_FADEINDIR",
      "D_FADEOUTDIR",
      "I_CUSTOMCOLOR",
    }) do
      add(r.GetMediaItemInfo_Value(it, k))
    end
    local t = take(it)
    if t then
      add(r.GetTakeName(t))
      add(r.GetMediaItemTakeInfo_Value(t, "D_VOL"))
      add(r.GetMediaItemTakeInfo_Value(t, "D_PITCH"))
    end
  end
  add(right_send)
  add(track)
  add(r.AnyTrackSolo(0))
  local to = track and target(track) or not track and r.GetMasterTrack(0) or nil
  if right_send and alive(right_send) then
    to = right_send
  end
  for _, t in ipairs({ track or to, track and to }) do
    add(t)
    add(tname(t))
    local _, v, p = r.GetTrackUIVolPan(t)
    add(v)
    add(p)
    if t == r.GetMasterTrack(0) then
      add(num(t, "D_VOL"))
      add(num(t, "D_PAN"))
    end
    for _, k in ipairs({
      "B_MUTE",
      "I_SOLO",
      "I_RECARM",
      "I_RECMON",
      "I_RECINPUT",
      "I_AUTOMODE",
      "I_CUSTOMCOLOR",
      "B_MAINSEND",
      "D_PLAY_OFFSET",
    }) do
      add(num(t, k))
    end
    add(
      string.format(
        "%.1f",
        max(r.Track_GetPeakHoldDB(t, 0, false), r.Track_GetPeakHoldDB(t, 1, false)) * 100
      )
    )
    for i = 0, r.TrackFX_GetCount(t) - 1 do
      add(P.slot_name(t, i))
      add(r.TrackFX_GetEnabled(t, i))
      add(r.TrackFX_GetOffline(t, i))
    end
    if t ~= r.GetMasterTrack(0) then
      add(groups_of(t))
      for _, s in ipairs(sends(t)) do
        add(s.vol)
        add(s.mute)
        add(s.to)
      end
    end
    local e = find_eq(t)
    if e then
      for q = 0, r.TrackFX_GetNumParams(t, e) - 1 do
        add(string.format("%.4f", (r.TrackFX_GetParam(t, e, q))))
      end
    end
  end
  return table.concat(o, " ")
end

U.run({
  name = "inspector",
  title = "Inspector",
  command = "INSPECTOR",
  w = 230,
  h = 900,
  dock = 1,
  draw = draw,
  signature = signature,
})
