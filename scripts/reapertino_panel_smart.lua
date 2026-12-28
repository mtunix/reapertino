-- Smart Controls: the most important knobs of the selected track without opening a plug-in, as in
-- Logic. Above: inspector, Track or Master, Compare, Controls or EQ.
-- Below: one part per plug-in with its groups of controls. At the left, when it is open, the
-- inspector: which parameters the chosen control turns, and how far.
--
-- Which controls there are, what they turn and where that is kept: reapertino_smart_engine.lua.
-- This file is only the window. Drawn with reapertino_ui.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local U = dofile(HERE .. "reapertino_ui.lua")
local E = dofile(HERE .. "reapertino_smart_engine.lua")
local P = E.plugins
local C, M, px = U.c, U.mouse, U.px
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
U.em = true
local DARK = U.look.variant == "dark13"
local EXT = "ReaPertino"
local function setting(name, v)
  if v ~= nil then
    r.SetExtState(EXT, "smart_" .. name, tostring(v), true)
  end
  return r.GetExtState(EXT, "smart_" .. name)
end
local HEAD = 32 -- height of the bar above
local alive, say = E.alive, U.say

-- what is shown
-- ---------------------------------------------------------------------------------------------------------------
-- the selected track; the one whose controls are shown: the same, or the second one of the header
local track, strip
-- the second one is shown: Master, or another strip the track plays through
local second = false
local other = {} -- track -> which one that is, nil: the master
-- the layout, what it was made from, when to look for changes
local L, sign, look_again = { blocks = {} }, nil, 0
local open = setting("inspector") == "1"
local view = "controls" -- or "eq"
-- of the controls: where they stand, how wide they are, how much is seen
local scroll, wide, room = 0, 0, 0
-- id of the chosen control, the chosen line of its mapping
local sel, row = nil, 1
-- {since = what was touched before, add = a new control is made, text, bad = what the bar above
-- says}
local learn
-- what is turned now, each with a turn of the engine: a knob, the wheel, the equalizer
local drag, wheel, pull
local side = 0 -- how far the inspector is scrolled

local function name_of(t)
  if t == r.GetMasterTrack(0) then
    return "Master"
  end
  local _, n = r.GetSetMediaTrackInfo_String(t, "P_NAME", "", false)
  return n ~= "" and n or "Track " .. floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER"))
end
local range -- a range in the inspector that is dragged: {id, v}
local function finish_drag()
  local g = drag
  drag = nil
  if g and g.turn then
    E.finish(g.turn)
  end
end
local function finish_wheel()
  local g = wheel
  wheel = nil
  if g then
    E.finish(g.turn)
  end
end
local function finish_pull()
  local g = pull
  pull = nil
  if g then
    E.finish(g.turn)
  end
end
-- the panel shows something else, is covered or ends: nothing may go on under the mouse, or
-- automation would be written until Stop
local function let_go()
  if drag or wheel or pull or range then
    finish_drag()
    finish_wheel()
    finish_pull()
    range, M.held = nil, nil
  end
end
r.atexit(let_go)
local function find_strip()
  local t = r.GetLastTouchedTrack()
  if not (alive(t) and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack2(0, 0, true)
  end
  if t ~= track then
    track, scroll, sel, row = t, 0, nil, 1
    look_again = 0
  end
  local to = track and other[track]
  if to and not alive(to) then
    other[track] = nil
    to = nil
  end
  local s = track and (second and (to or r.GetMasterTrack(0)) or track)
  if s ~= strip then
    -- a list or a line belongs to what was shown
    let_go()
    learn = nil
    if U.said() then
      say()
    end
    if U.edit or U.pop then
      U.finish(false)
      U.pop = nil
    end
    strip, sign, look_again, sel, U.dirty = s, nil, 0, nil, true
    L = { blocks = {} }
  end
end
local function targets(t) -- the strips behind a track: stacks, sends, master
  local o, seen = {}, { [t] = true }
  local function add(x)
    if alive(x) and not seen[x] then
      seen[x] = true
      o[#o + 1] = x
    end
  end
  local q = r.GetParentTrack(t)
  while q do
    add(q)
    q = r.GetParentTrack(q)
  end
  if t ~= r.GetMasterTrack(0) then
    for i = 0, r.GetTrackNumSends(t, 0) - 1 do
      add(r.GetTrackSendInfo_Value(t, 0, i, "P_DESTTRACK"))
    end
  end
  add(r.GetMasterTrack(0))
  return o
end
local function frozen()
  return strip and P.frozen(strip)
end
-- makes the layout again when something changed that it is made from
local function refresh(now)
  if not strip or not alive(strip) then
    L = { blocks = {} }
    sign = nil
    return
  end
  if not now and M.now < look_again then
    return
  end
  look_again = M.now + 0.4
  local s = E.sign(strip, L)
  if s ~= sign then
    L = E.layout(strip)
    sign = E.sign(strip, L)
    U.dirty = true
  end
end
local function controls(fn)
  for _, b in ipairs(L.blocks) do
    for _, g in ipairs(b.groups) do
      for _, c in ipairs(g) do
        fn(c, b, g)
      end
    end
  end
end
local function chosen()
  local f
  if sel then
    controls(function(c)
      if c.id == sel then
        f = c
      end
    end)
  end
  return f
end
-- the equalizer that was chosen when there are several, the number of its chosen band
local eq_guid, band
local function equalizers()
  local o, at = {}, nil
  for _, b in ipairs(L.blocks) do
    if b.key == "reaeq" then
      o[#o + 1] = b
      if b.guid == eq_guid then
        at = #o
      end
    end
  end
  return o[at or 1], o, at or 1
end
local function signature()
  E.watch()
  find_strip()
  refresh()
  local o = {
    tostring(track),
    tostring(strip),
    track and name_of(track) or "",
    tostring(second and strip and name_of(strip)),
  }
  if strip and alive(strip) then
    o[#o + 1] = r.GetMediaTrackInfo_Value(strip, "I_CUSTOMCOLOR")
      .. "/"
      .. r.GetTrackAutomationMode(strip)
      .. "/"
      .. r.GetGlobalAutomationOverride()
      .. "/"
      .. r.GetMediaTrackInfo_Value(strip, "I_FREEZECOUNT")
      .. "/"
      .. (sign or "")
    if view == "eq" then
      local b = equalizers()
      if b and E.there(strip, b) then
        o[#o + 1] = b.guid
        for p = 0, b.count - 1 do
          o[#o + 1] = ("%.5f"):format((r.TrackFX_GetParamNormalized(strip, b.fx, p)))
        end
      end
    else
      controls(function(c)
        if c.seen and c.main and E.there(strip, c.main.f) then
          o[#o + 1] = ("%.5f"):format(E.raw(strip, c.main)) .. (E.asleep(strip, c) and "z" or "")
          c.line = E.line(strip, c) ~= nil
          o[#o + 1] = c.line and "l" or ""
        end
      end)
    end
  end
  return table.concat(o, "\n")
end

-- changes
-- -----------------------------------------------------------------------------------------------------------------------
local function thawed()
  local no = frozen()
  if no then
    say(no, true)
  end
  return not no
end
-- can this plug-in be changed now, and this control be turned? Says why not
local function ready(b, c)
  if not strip or not thawed() then
    return false
  end
  if b.state == "offline" then
    say(b.name .. " is offline. Click its name to set it online.", true)
    return false
  end
  if b.state == "missing" then
    say(b.name .. " is not installed on this computer, or it could not be loaded.", true)
    return false
  end
  if not E.there(strip, b) then
    refresh(true)
    return false
  end
  local mode = c and E.held(strip, c)
  if mode then
    say(
      "Automation turns “"
        .. c.label
        .. "” now, because the track is in "
        .. mode
        .. ". Choose Touch or Latch to change it with the knob.",
      true
    )
    return false
  end
  -- after Undo in a parameter whose range nobody knows: a click may ask
  if c and E.unknown(strip, c) then
    E.ask_again(strip, c.main.f)
  end
  return true
end
local function change(name, fn) -- one step; the layout is read again at once
  local why
  U.change(name, function()
    local ok, w = fn()
    why = w
    return ok
  end)
  if why then
    say(why, true)
  end
  refresh(true)
end
local function edit(c, name, fn)
  if ready(c.block) then
    change(name, function()
      return E.edit(strip, c.block, function(gs)
        local d = E.at(gs, c)
        if not d then
          return false
        end
        return fn(d, gs)
      end)
    end)
  end
end
local function float(b)
  if b.state == "missing" then
    return ready(b)
  end
  local f = r.TrackFX_GetFloatingWindow(strip, b.fx)
  r.TrackFX_Show(strip, b.fx, f and 2 or 3)
end
local function show(b)
  if ready(b) and not r.TrackFX_GetFloatingWindow(strip, b.fx) then
    r.TrackFX_Show(strip, b.fx, 3)
  end
end
local function fx_chain()
  if not strip then
    return say("Select a track first.")
  end
  if r.TrackFX_GetChainVisible(strip) ~= -1 then
    r.TrackFX_Show(strip, 0, 0)
  else
    r.TrackFX_Show(strip, 0, 1)
  end
end
local function pick(c)
  if sel ~= c.id then
    sel, row = c.id, 1
    U.dirty = true
  end
end
local function remove(c)
  sel = nil
  edit(c, "Remove control " .. c.label, function(d, gs)
    table.remove(gs[c.at[1]], c.at[2])
  end)
end
local function rename(c, at)
  pick(c)
  U.type(at or "rename", c.label, function(s)
    s = s:gsub("^%s+", ""):gsub("%s+$", "")
    if s ~= c.label then
      edit(c, "Rename control " .. c.label, function(d)
        d.label, d.live = s, nil
      end)
    end
  end)
end
local function type_value(c)
  if not c.main or not ready(c.main.f.guid == c.block.guid and c.block or c.main.f, c) then
    return
  end
  pick(c)
  U.type("value" .. c.id, E.shown(strip, c), function(s)
    if not ready(c.block, c) or not E.there(strip, c.main.f) or s == E.shown(strip, c) then
      return
    end
    local m = c.main
    local v = E.value_of(strip, m.f.fx, m.p, s)
    if v then
      E.pick(strip, c, max(min(m.lo, m.hi), min(max(m.lo, m.hi), v)))
    else
      say("“" .. s .. "” is not a value of " .. c.label .. ".", true)
    end
  end)
end

-- a parameter from a list with a search field
-- ---------------------------------------------------------------------------------------
-- first: the plug-in whose parameters stand on top; done(plug-in, number)
local function choose(title, first, done)
  local all = {}
  local function add(b)
    if b.state == "ok" or b.state == "bypassed" then
      local s, any = E.scan(strip, b.f), false
      for p = 0, b.count - 1 do
        local n = s.name[p] or ""
        if
          not E.useless(n)
          and not (s.ident[p] or ""):find(":bypass$")
          and not (s.ident[p] or ""):find(":delta$")
        then
          if not any then
            all[#all + 1] = { head = b.name }
            any = true
          end
          all[#all + 1] = { b = b, p = p, name = E.tidy(n), low = (n .. " " .. b.name):lower() }
        end
      end
    end
  end
  if first then
    add(first)
  end
  for _, b in ipairs(L.blocks) do
    if not first or b.guid ~= first.guid then
      add(b)
    end
  end
  if #all == 0 then
    return say("There is no parameter to choose.")
  end
  local list, pos, cur, asked = {}, 0, 1, nil
  local H = px(20)
  local function filter(q)
    list, pos, asked = {}, 0, q
    local words = {}
    for w in q:lower():gmatch("%S+") do
      words[#words + 1] = w
    end
    local head
    for _, e in ipairs(all) do
      if e.head then
        head = e
      else
        local ok = true
        for _, w in ipairs(words) do
          if not e.low:find(w, 1, true) then
            ok = false
            break
          end
        end
        if ok then
          if head then
            list[#list + 1] = head
            head = nil
          end
          list[#list + 1] = e
        end
      end
    end
    cur = 1
    while list[cur] and list[cur].head do
      cur = cur + 1
    end
  end
  local function take(e)
    U.finish(false)
    U.pop = nil
    U.dirty = true
    if e and e.b then
      done(e.b, e.p)
    end
  end
  local w, h = min(px(330), U.w - px(16)), min(px(360), U.h - px(8))
  local function type_here(text)
    U.type("choose", text, nil)
    U.edit.all = false
    U.edit.stop = function()
      if not M.pressed then
        U.pop = nil
      end
    end
    U.edit.keys = function(c)
      local n = floor((h - px(40)) / H)
      local function move(d)
        local i = cur + d
        while list[i] and list[i].head do
          i = i + d
        end
        if list[i] then
          cur = i
          pos = max(0, min(pos, cur - 1 - (cur == 2 and 1 or 0)), cur - n)
        end
      end
      if c == 13 then
        take(list[cur])
        return true
      elseif c == U.KEY.up then
        move(-1)
        return true
      elseif c == U.KEY.down then
        move(1)
        return true
      end
    end
  end
  -- at once: else the toolkit gives the keyboard back to REAPER when the button goes down
  filter("")
  type_here("")
  U.popup(open and px(20) or (U.w - w) // 2, px(HEAD), w, h, function(x, y, w, h)
    if not U.edit and U.focused and not M.down then
      type_here(asked or "")
    end
    if U.edit and U.edit.text ~= asked then
      filter(U.edit.text)
    end
    U.box(x + px(8), y + px(8), w - px(16), px(22), px(6), C.field)
    U.icon("lens", x + px(12), y + px(8), px(16), px(22), 0.6)
    if asked == "" then
      U.text(title, x + px(32), y + px(8), w - px(48), px(22), 11, C.faint)
    end
    U.typing("choose", x + px(32), y + px(8), w - px(46), px(22), 11, C.text)
    local top = y + px(36)
    local n = (y + h - px(4) - top) // H
    if #list == 0 then
      U.text("Nothing found", x, top, w, px(40), 11, C.dim, "c")
    end
    pos = max(0, min(pos, #list - n))
    for i = 1, min(n, #list - pos) do
      local e = list[pos + i]
      local yy = top + (i - 1) * H
      if e.head then
        U.bold(e.head, x + px(12), yy, w - px(24), H, 11, C.dim)
      else
        local a = U.hit("choose" .. pos + i, x + px(4), yy, w - px(8), H)
        if pos + i == cur then
          U.box(x + px(4), yy, w - px(8), H, px(4), C.select)
        elseif a.over then
          U.box(x + px(4), yy, w - px(8), H, px(4), C.hover, 0.07)
        end
        local v = E.there(strip, e.b) and E.text_now(strip, e.b.f, e.p) or ""
        local vw = min(px(110), U.width(v, 11))
        U.text(e.name, x + px(20), yy, w - px(44) - vw, H, 11, C.text)
        U.text(v, x + w - px(14) - vw, yy, vw, H, 11, C.dim, "r")
        if a.click then
          take(e)
          return
        end
      end
    end
    if #list > n then
      local th = max(px(20), n * H * n // #list)
      U.box(
        x + w - px(5),
        top + (n * H - th) * pos // max(1, #list - n),
        px(3),
        th,
        px(1),
        C.hover,
        0.3
      )
    end
    if U.inside(x, y, w, h) and M.wheel ~= 0 then
      pos = max(0, min(pos - U.take_wheel() // 40, #list - n))
      U.dirty = true
    end
  end)
end

-- learn
-- -----------------------------------------------------------------------------------------------------------------------------
local function start_learn(add) -- add: a block that gets a new control
  if not strip or not thawed() then
    return
  end
  learn = { since = E.listen(), add = add, poll = 0 }
  if add then
    sel = nil
  end
  local b = add or chosen() and chosen().block
  if b and (b.state == "ok" or b.state == "bypassed") then
    show(b)
  end
  learn.text = add and "Move a knob in the window of a plug-in: it gets a control here."
    or chosen() and "Move a knob in the window of the plug-in: this control will turn it."
    or "Click a control, then move a knob in the window of the plug-in."
  say()
end
local function stop_learn()
  if learn then
    learn = nil
    U.dirty = true
  end
end
local function learned(text, bad)
  learn.text, learn.bad = text, bad
  U.dirty = true
end
local function step_learn()
  if not learn or M.now < learn.poll then
    return
  end
  learn.poll = M.now + 0.08
  local t, fx, p = E.heard(learn.since)
  if not t then
    return
  end
  -- automation moved it
  if
    r.GetPlayState() & 1 == 1
    and t == learn.since[1]
    and fx == learn.since[2]
    and p == learn.since[3]
    and r.GetFXEnvelope(t, fx, p, false)
  then
    learn.since = E.listen()
    return
  end
  learn.since = { t, fx, p, r.TrackFX_GetParamNormalized(t, fx, p) }
  if t ~= strip then
    return learned(
      "That plug-in is on another track. Only plug-ins of “"
        .. name_of(strip)
        .. "” can be used here.",
      true
    )
  end
  refresh(true)
  local b
  for _, q in ipairs(L.blocks) do
    if q.fx == fx then
      b = q
    end
  end
  if not b or p >= b.count then
    return
  end
  local c, label = chosen(), E.tidy(E.scan(strip, b.f).name[p] or "")
  if c then
    local k = max(1, min(row, #c.maps + 1))
    local m = c.maps[k]
    if m and m.p == p and m.f and m.f.guid == b.guid then
      return
    end
    change("Assign " .. label, function()
      return E.assign(strip, c, k, b.f, p)
    end)
    learned("“" .. label .. "” is on this control now. Click the next control, or Done.")
  else
    local to = learn.add and E.there(strip, learn.add) and learn.add or b
    if to.guid ~= b.guid then
      to = b
    end
    local have
    controls(function(q)
      if q.main and q.main.p == p and q.main.f.guid == b.guid then
        have = q
      end
    end)
    if have then
      return learned(
        "“"
          .. label
          .. "” is here already"
          .. (have.label ~= label and ", as “" .. have.label .. "”" or "")
          .. "."
      )
    end
    change("Add control " .. label, function()
      return E.add_control(strip, to, b.f, p)
    end)
    learned("“" .. label .. "” has a control now. Move the next knob, or click Done.")
  end
end

-- menus
-- -----------------------------------------------------------------------------------------------------------------------------
local clipboard -- a copied mapping
local SOURCE = {
  own = "Own, on this track",
  standard = "My standard",
  prepared = "Prepared",
  automatic = "Automatic",
}
local function layout_entries(b)
  local o = { { "Layout: " .. SOURCE[b.source], off = true } }
  o[#o + 1] = {
    "Add Control…",
    function()
      if ready(b) then
        choose("Parameter for a new control", b, function(q, p)
          local n = E.tidy(E.scan(strip, q.f).name[p] or "")
          change("Add control " .. n, function()
            return E.add_control(strip, b, q.f, p)
          end)
        end)
      end
    end,
  }
  o[#o + 1] = {
    "Add Controls by Learning",
    function()
      if ready(b) then
        start_learn(b)
      end
    end,
  }
  o[#o + 1] = { "-" }
  o[#o + 1] = {
    "Save as Standard for " .. b.short,
    function()
      if not ready(b) then
        return
      end
      local ok, why = E.save_standard(b)
      if not ok then
        return say(why, true)
      end
      if b.source == "own" then
        U.change("Use the standard controls of " .. b.short, function()
          return E.reset(strip, b)
        end)
      end
      refresh(true)
      say(
        "Every "
          .. b.short
          .. " without controls of its own shows this layout now, in all projects."
      )
    end,
    off = b.source == "standard" or #b.def == 0,
  }
  o[#o + 1] = {
    E.standard(b.key) and "Back to My Standard"
      or E.prepared[b.key] and "Back to the Prepared Layout"
      or "Back to the Automatic Layout",
    function()
      sel = nil
      change("Reset the controls of " .. b.short, function()
        return E.reset(strip, b)
      end)
    end,
    off = b.source ~= "own",
  }
  if E.standard(b.key) then
    o[#o + 1] = {
      "Remove My Standard…",
      function()
        if
          r.MB(
            "Remove your standard controls for "
              .. b.short
              .. " in all projects?\n\nThis cannot be undone.",
            "Smart Controls",
            1
          ) ~= 1
        then
          return
        end
        local ok, why = E.remove_standard(b.key)
        if not ok then
          say(why, true)
        end
        sel = nil
        refresh(true)
      end,
    }
  end
  return o
end
local function block_menu(b, x, y)
  local o = {
    {
      "Open Plug-in Window",
      function()
        show(b)
      end,
      off = b.state == "missing" or b.state == "offline",
    },
    {
      "Open FX Chain",
      function()
        r.TrackFX_Show(strip, b.fx < 0x1000000 and b.fx or 0, 1)
      end,
    },
    { "-" },
    {
      "Bypass",
      function()
        if thawed() then
          change("Bypass " .. b.name, function()
            r.TrackFX_SetEnabled(strip, b.fx, not r.TrackFX_GetEnabled(strip, b.fx))
          end)
        end
      end,
      on = not r.TrackFX_GetEnabled(strip, b.fx),
      off = b.state == "missing",
    },
    {
      "Offline",
      function()
        if thawed() then
          change((b.state == "offline" and "Set online " or "Set offline ") .. b.name, function()
            r.TrackFX_SetOffline(strip, b.fx, b.state ~= "offline")
          end)
        end
      end,
      on = b.state == "offline",
      off = b.state == "missing",
    },
    { "-" },
  }
  for _, e in ipairs(layout_entries(b)) do
    o[#o + 1] = e
  end
  U.menu(o, x, y)
end
local function parameter_menu(c, k) -- another parameter for line k of its mapping
  if ready(c.block) then
    choose(
      "Parameter for “" .. c.label .. "”",
      c.maps[k] and c.maps[k].f and c.maps[k].f.state and c.block or c.block,
      function(b, p)
        local n = E.tidy(E.scan(strip, b.f).name[p] or "")
        change("Assign " .. n, function()
          return E.assign(strip, c, k, b.f, p)
        end)
        row = k
      end
    )
  end
end
-- REAPER's own commands work on the parameter that was touched last
local function to_reaper_param(c, fn)
  local m = c.main
  if not m or not ready(c.block) then
    return
  end
  local v = E.raw(strip, m)
  r.TrackFX_SetParamNormalized(strip, m.f.fx, m.p, v)
  r.TrackFX_EndParamEdit(strip, m.f.fx, m.p)
  fn(m)
end
-- text of the MIDI or OSC control that turns it, nil: none
local function hardware(c)
  local m = c.main
  if not m or not E.there(strip, m.f) then
    return nil
  end
  local function g(k)
    local ok, s = r.TrackFX_GetNamedConfigParm(strip, m.f.fx, "param." .. m.p .. ".learn." .. k)
    return ok and s ~= "" and s or nil
  end
  local osc = g("osc")
  if osc then
    return osc
  end
  local a, b = tonumber(g("midi1")), tonumber(g("midi2"))
  if not a or a == 0 then
    return nil
  end
  local kind, ch = a >> 4, (a & 15) + 1
  return (
    kind == 11 and "CC " .. (b or 0)
    or kind == 9 and "Note " .. (b or 0)
    or kind == 14 and "Pitch bend"
    or kind == 12 and "Program change"
    or kind == 13 and "Channel pressure"
    or "MIDI " .. a
  )
    .. ", channel "
    .. ch
end
local function assign_hardware(c)
  to_reaper_param(c, function()
    r.defer(function()
      r.Main_OnCommand(41144, 0)
      refresh(true)
      U.dirty = true
    end)
  end)
end
local function control_menu(c, x, y)
  pick(c)
  local m = c.main
  local e = m and E.line(strip, c)
  local shown = e and E.line_shown(e)
  local ok = m and (c.block.state == "ok" or c.block.state == "bypassed")
  local hw = ok and hardware(c)
  U.menu({
    {
      "Open Plug-in Window",
      function()
        for _, q in ipairs(c.maps) do
          if q.f and E.there(strip, q.f) then
            show(q.f)
          end
        end
      end,
      off = not ok,
    },
    {
      shown and "Hide Automation" or "Show Automation",
      function()
        if ready(c.block) then
          change((shown and "Hide" or "Show") .. " automation of " .. c.label, function()
            return E.toggle_line(strip, c)
          end)
          if not shown and r.GetTrackAutomationMode(strip) == 0 then
            say(
              "This track is in Trim. Choose Touch or Latch, then turning the knob writes automation."
            )
          end
        end
      end,
      off = not ok,
    },
    { "-" },
    {
      "Enter Value…",
      function()
        type_value(c)
      end,
      off = not ok,
    },
    {
      "Set to Default",
      function()
        local v = E.normal(strip, c)
        if v and ready(c.block, c) then
          E.jump(strip, c, v)
        end
      end,
      off = not ok or not E.normal(strip, c),
    },
    { "-" },
    {
      "Learn",
      function()
        pick(c)
        start_learn()
      end,
      off = c.block.state == "missing",
    },
    {
      "Choose Parameter…",
      function()
        parameter_menu(c, 1)
      end,
      off = c.block.state == "missing",
    },
    {
      hw and "Hardware Control: " .. hw or "Assign Hardware Control…",
      function()
        assign_hardware(c)
      end,
      off = not ok,
    },
    { "-" },
    {
      "Rename…",
      function()
        rename(c, "name" .. c.id)
      end,
    },
    {
      "Remove Control",
      function()
        remove(c)
      end,
    },
    { "-" },
    { c.block.short, sub = layout_entries(c.block) },
  }, x, y)
end

-- drawing: small parts
-- --------------------------------------------------------------------------------------------------------------
-- how: "on", "off" (cannot be clicked), nil
local function button(id, x, y, w, h, text, how, tip, which)
  local a = how == "off" and {} or U.hit(id, x, y, w, h, tip)
  local dead = how == "off"
  U.box(x, y, w, h, px(5), how == "on" and C.on or dead and C.b_dead or C.b_button, 1, which)
  if a.over then
    U.box(x, y, w, h, px(5), C.hover, a.held and 0.16 or 0.08, which)
  end
  if U.art(text) then
    U.icon(text, x, y, w, h, dead and 0.3 or 0.9)
  else
    U.text(
      text,
      x + px(4),
      y,
      w - px(8),
      h,
      11,
      how == "on" and C.on_text or dead and C.off_text or C.b_text,
      "c"
    )
  end
  return a
end
local ROUND = {}
-- one corner of a line of T pixels with radius R: how much of each pixel is covered
local function round_line(R, T)
  local key = R * 100 + T
  if ROUND[key] then
    return ROUND[key]
  end
  local o = {}
  for y = 0, R - 1 do
    for x = 0, R - 1 do
      local n = 0
      for a = 0, 7 do
        for b = 0, 7 do
          local d = (R - x - (a + 0.5) / 8) ^ 2 + (R - y - (b + 0.5) / 8) ^ 2
          if d <= R * R and d >= (R - T) * (R - T) then
            n = n + 1
          end
        end
      end
      if n > 0 then
        o[#o + 1] = { x, y, n / 64 }
      end
    end
  end
  ROUND[key] = o
  return o
end
-- gap: free width in the middle of the upper line, for a title
local function outline(x, y, w, h, R, T, c, a, gap)
  gap = gap or 0
  local l = (w - 2 * R - gap) // 2
  U.rect(x + R, y, l, T, c, a)
  U.rect(x + R + l + gap, y, w - 2 * R - l - gap, T, c, a)
  U.rect(x + R, y + h - T, w - 2 * R, T, c, a)
  U.rect(x, y + R, T, h - 2 * R, c, a)
  U.rect(x + w - T, y + R, T, h - 2 * R, c, a)
  for _, p in ipairs(round_line(R, T)) do
    gfx.a = a * p[3]
    gfx.rect(x + p[1], y + p[2], 1, 1, 1)
    gfx.rect(x + w - 1 - p[1], y + p[2], 1, 1, 1)
    gfx.rect(x + p[1], y + h - 1 - p[2], 1, 1, 1)
    gfx.rect(x + w - 1 - p[1], y + h - 1 - p[2], 1, 1, 1)
  end
end
-- behind the knobs: from light above to dark below, in the colour of the track
local function backdrop(x, y, w, h)
  local a, b = C.sc_back1, C.sc_back2
  local n = strip
      and strip ~= r.GetMasterTrack(0)
      and floor(r.GetMediaTrackInfo_Value(strip, "I_CUSTOMCOLOR"))
    or 0
  if n & 0x1000000 ~= 0 then
    local q = { r.ColorFromNative(n & 0xFFFFFF) }
    local lum = 0.299 * q[1] + 0.587 * q[2] + 0.114 * q[3]
    -- the colour at this brightness, with less of its strength; white stands well on it
    local function shade(to, keep, m)
      local o = {}
      for i = 1, 3 do
        local v = lum > 4 and q[i] / lum * to or to
        o[i] = max(0, min(255, to + (v - to) * keep))
      end
      local l = 0.299 * o[1] + 0.587 * o[2] + 0.114 * o[3]
      for i = 1, 3 do
        o[i] = min(255, o[i] * to / max(1, l))
      end
      return o
    end
    local ta, tb =
      0.299 * a[1] + 0.587 * a[2] + 0.114 * a[3], 0.299 * b[1] + 0.587 * b[2] + 0.114 * b[3]
    a, b = shade(ta, 0.44), shade(tb, 0.42)
  end
  local d = 255 * h
  gfx.gradrect(
    x,
    y,
    w,
    h,
    a[1] / 255,
    a[2] / 255,
    a[3] / 255,
    1,
    0,
    0,
    0,
    0,
    (b[1] - a[1]) / d,
    (b[2] - a[2]) / d,
    (b[3] - a[3]) / d,
    0
  )
end

-- the controls
-- ----------------------------------------------------------------------------------------------------------------------
-- sizes: name of the picture, height of name and value, how far the value moves up into the open
-- end of the scale, letters, narrowest and widest column
local SIZE = {
  l = { name = 16, value = 15, up = 8, text = 11, low = 104, high = 132 },
  m = { name = 15, value = 14, up = 5, text = 11, low = 86, high = 112 },
  s = { name = 13, value = 13, up = 4, text = 10, low = 70, high = 96 },
}
local TICKS, TURN = 21, 150 -- as in panels/parts/smart.py
local function ring(s)
  return (U.size("sc_ticks_" .. s))
end
local function cell_height(s)
  local z = SIZE[s]
  return px(z.name) + ring(s) - px(z.up) + px(z.value)
end
local PAD, GAP = 10, 10 -- inside a frame, between frames
-- heights: line with the plug-ins, titles of the groups, inside a frame above and below together.
-- low: a window without room, there the title stands in the line of the frame
local TOP, TITLE, INNER, low = 24, 22, 12, false
local function plan(h, w) -- how large and in how many rows
  low = h < px(24 + 22 + 12 + 14) + cell_height("s")
  TOP, TITLE, INNER = low and 20 or 24, low and 6 or 22, low and 8 or 12
  local over = px(TOP + TITLE + INNER + (low and 10 or 14))
  local function fits(s, n)
    return over + n * cell_height(s) + (n - 1) * px(8) <= h
  end
  local function width(s, n)
    local z, x = SIZE[s], px(14)
    for _, b in ipairs(L.blocks) do
      local bx = 0
      for _, g in ipairs(b.groups) do
        local cols = -(-#g // n)
        local cw = px(z.low)
        for _, c in ipairs(g) do
          cw = max(
            cw,
            min(px(z.high), U.width(c.label, z.text) + px(10)),
            c.longest and min(px(z.high + 14), U.width(c.longest, z.text) + px(38)) or 0
          )
        end
        g.cols, g.cw, g.x = cols, cw, x + bx
        g.w = max(cols * cw + 2 * px(PAD), min(px(200), U.width(g.title, 13) + px(8)))
        bx = bx + g.w + px(GAP)
      end
      if #b.groups == 0 then
        bx = px(230) + px(GAP)
      end
      b.x = x
      b.w = max(
        bx - px(GAP),
        min(px(260), U.width(b.name, 12) + px(b.source == "automatic" and 110 or 50))
      )
      x = x + b.w + px(22)
    end
    return x - px(22) + px(14)
  end
  -- 4 controls stand as 2 x 2 in three rows too
  local function used(n)
    local most = 0
    for _, b in ipairs(L.blocks) do
      for _, g in ipairs(b.groups) do
        most = max(most, -(-#g // -(-#g // n)))
      end
    end
    return most >= n
  end
  local best
  for _, n in ipairs({ 3, 2, 1 }) do
    for _, s in ipairs({ "l", "m", "s" }) do
      if fits(s, n) and (n < 3 or h > px(480) and used(n)) then
        if not best then
          best = { s, n }
        end
        if width(s, n) <= w then
          return s, n, width(s, n)
        end
        -- too much for the window: it scrolls, but the knobs stay large enough
        if s == "m" or s == "s" and best[1] == "s" then
          return s, n, width(s, n)
        end
      end
    end
  end
  best = best or { "s", 1 }
  return best[1], best[2], width(best[1], best[2])
end
local function scale_lit(s, x, y, from, to) -- the lines of the scale between two places, lit
  local art = U.art("sc_lit_" .. s)
  local W, k = art[3], U.k
  local z = { l = 66, m = 48, s = 34 }
  local d = z[s]
  gfx.mode = 0
  for i = 0, TICKS - 1 do
    local v = i / (TICKS - 1)
    if v >= from - 1e-6 and v <= to + 1e-6 then
      local a = math.rad(-TURN + 2 * TURN * v)
      local sx, sy = math.sin(a), -math.cos(a)
      local r0, r1 =
        (d / 2 + max(2.2, d * 0.05) - 0.6) * k, (d / 2 + max(2.2, d * 0.05) + d * 0.105 + 0.6) * k
      local half = 1.4 * k
      local x0, x1 =
        min(sx * r0, sx * r1) - half * abs(sy) - 0.4, max(sx * r0, sx * r1) + half * abs(sy) + 0.4
      local y0, y1 =
        min(sy * r0, sy * r1) - half * abs(sx) - 0.4, max(sy * r0, sy * r1) + half * abs(sx) + 0.4
      x0, y0 = max(0, floor(W / 2 + x0)), max(0, floor(W / 2 + y0))
      x1, y1 = min(W, math.ceil(W / 2 + x1)), min(W, math.ceil(W / 2 + y1))
      gfx.a = 0.92
      gfx.blit(
        1,
        1,
        0,
        art[1] + x0,
        art[2] + y0,
        x1 - x0,
        y1 - y0,
        x + x0,
        y + y0,
        x1 - x0,
        y1 - y0
      )
    end
  end
end
local AUTO = { [0] = "dim", "read", "touch", "write", "latch", "preview" }
local function step_menu(c, x, y)
  local m = c.main
  local st = E.steps(strip, m.f.fx, m.p)
  if not st then
    return
  end
  local at, o = E.step_at(st, strip, m.f, m.p), {}
  local function entry(i)
    local q = st[i]
    return {
      q.text ~= "" and q.text or "-",
      function()
        if ready(c.block, c) then
          E.pick(strip, c, q.v)
        end
      end,
      on = i == at,
    }
  end
  if #st <= 40 then
    for i = 1, #st do
      o[i] = entry(i)
    end
  else
    for a = 1, #st, 25 do
      local s, on = {}, false
      for i = a, min(a + 24, #st) do
        s[#s + 1] = entry(i)
        on = on or i == at
      end
      o[#o + 1] = { st[a].text .. " … " .. st[min(a + 24, #st)].text, sub = s, on = on }
    end
  end
  U.menu(o, x, y)
end
-- one step on, for the wheel and switches; d 0: the other side of a switch
local function next_step(c, d)
  local m = c.main
  local st = E.steps(strip, m.f.fx, m.p)
  if not st then
    return
  end
  local i = E.step_at(st, strip, m.f, m.p)
  i = d == 0 and (i % #st + 1) or max(1, min(#st, i + d))
  E.pick(strip, c, st[i].v)
end
local function turn_wheel(c, d)
  if not wheel or wheel.id ~= c.id then
    finish_wheel()
    wheel = { id = c.id, turn = E.begin(strip, c.label, { c }) }
  end
  wheel.till = M.now + 0.35
  if not E.turn(wheel.turn, 1, max(0, min(1, wheel.turn.list[1].now + d))) then
    let_go()
  end
  U.dirty = true
end
local function control(c, x, y, w, s)
  local z, R = SIZE[s], ring(s)
  local h = cell_height(s)
  local rx, ry = x + (w - R) // 2, y + px(z.name)
  c.seen = x + w > 0 and x < U.w
  if not c.seen then
    return
  end
  local b, m = c.block, c.main
  local live = m and E.there(strip, m.f) and m.f.state == "ok"
  local works = m and E.there(strip, m.f) and (m.f.state == "ok" or m.f.state == "bypassed")
  local sleeps = live and E.asleep(strip, c) -- another parameter has switched it off
  local fade = live and (sleeps and 0.55 or 1) or 0.4
  local at = works and E.get(strip, c) or 0
  local tip = c.label
    .. (m and #c.maps > 1 and " (" .. #c.maps .. " parameters)" or m and m.name ~= c.label and "\n" .. E.tidy(
      m.name
    ) or "")
    .. (c.kind == "knob" and "\nDrag up and down, with Shift in small steps. Double-click to type, Alt-click for the default" or "")
    .. (sleeps and "\nNot heard now: " .. sleeps or "")
  local a = U.hit(c.id, x, y, w, h, not drag and tip or nil)
  -- name
  local nid = "name" .. c.id
  if U.typing(nid, x + px(4), y, w - px(8), px(z.name), z.text, C.text, "c") then
    U.rect(x + px(4), y + px(z.name) - max(1, px(1)), w - px(8), max(1, px(1)), C.accent)
  else
    U.text(
      c.label,
      x + px(2),
      y,
      w - px(4),
      px(z.name),
      z.text,
      C.sc_label,
      "c",
      live and (sleeps and 0.6 or 0.95) or 0.5
    )
  end
  if sel == c.id and (open or learn) then
    U.image("sc_glow_" .. s, rx, ry, learn and (0.65 + 0.35 * abs(math.sin(M.now * 3))) or 0.9)
  end
  local online = b.state == "ok" or b.state == "bypassed"
  local value = works and E.shown(strip, c) or (m or not online) and "" or "Unmapped"
  if c.kind == "switch" and works then
    c.steps = c.steps or E.steps(strip, m.f.fx, m.p) or false
    local st, i = c.steps, nil
    local on = at >= 0.5
    if st then
      i = E.step_at(st, strip, m.f, m.p)
      on = i == 2
      value = st[i].text
    end
    if m.lo > m.hi then
      on = not on
    end
    local sw, sh =
      px(s == "l" and 46 or s == "m" and 38 or 30), px(s == "l" and 26 or s == "m" and 22 or 17)
    local sx, sy = x + (w - sw) // 2, ry + (R - sh) // 2
    U.box(
      sx - px(1),
      sy - px(1),
      sw + 2 * px(1),
      sh + 2 * px(1),
      sh // 2 + px(1),
      C.sc_frame,
      0.30 * fade
    )
    U.box(sx, sy, sw, sh, sh // 2, on and C.on or C.sc_well, fade)
    if on then
      U.box(sx, sy, sw, sh, sh // 2, C.accent, 0.55 * fade)
    end
    local q = sh - 2 * px(3)
    U.box(
      on and sx + sw - q - px(3) or sx + px(3),
      sy + px(3),
      q,
      q,
      q // 2,
      C.sc_label,
      (a.over and 1 or 0.88) * fade
    )
  elseif c.kind == "menu" and works then
    local mh = px(s == "s" and 19 or 22)
    local mx, my, mw = x + px(4), ry + (R - mh) // 2, w - px(8)
    U.box(mx - px(1), my - px(1), mw + 2 * px(1), mh + 2 * px(1), px(6), C.sc_frame, 0.30 * fade)
    U.box(mx, my, mw, mh, px(5), C.sc_well, fade)
    if a.over then
      U.box(mx, my, mw, mh, px(5), C.hover, 0.08)
    end
    local uw = U.size("updown")
    U.text(value, mx + px(7), my, mw - px(14) - uw, mh, z.text, C.sc_label, nil, fade)
    U.icon("updown", mx + mw - uw - px(5), my, uw, mh, 0.7 * fade)
    value = ""
  else
    U.image("sc_shadow_" .. s, rx, ry, fade)
    U.image("sc_ticks_" .. s, rx, ry, m and (sleeps and 0.6 or 1) or 0.5)
    if works and not sleeps then
      local mid = c.two and 0.5 or 0
      scale_lit(s, rx, ry, min(mid, at), max(mid, at))
    end
    local kw = U.size("sc_knob_" .. s)
    local n = U.art("sc_knob_" .. s)[5]
    U.image(
      "sc_knob_" .. s,
      rx + (R - kw) // 2,
      ry + (R - kw) // 2,
      live and (sleeps and 0.6 or 1) or 0.55,
      floor(at * (n - 1) + 0.5)
    )
    if (a.over or a.held) and works then
      local q = kw - 2 * px(1)
      U.box(rx + (R - q) // 2, ry + (R - q) // 2, q, q, q // 2, C.hover, a.held and 0.07 or 0.04)
    end
  end
  -- value, with a small sign when there is an automation line
  local vy = ry + R - px(z.up)
  local vid = "value" .. c.id
  if U.edit and U.edit.id == vid then
    local q = min(w, px(96))
    U.box(x + (w - q) // 2, vy - px(1), q, px(z.value) + px(2), px(4), C.field)
    U.typing(vid, x + (w - q) // 2 + px(4), vy, q - px(8), px(z.value), z.text, C.text, "c")
  elseif value ~= "" or c.line then
    local iw = c.line and U.size("sc_line") + px(4) or 0
    value = U.shorten(value, z.text, w - px(4) - iw)
    local tw = U.width(value, z.text)
    local vx = x + (w - tw - iw) // 2
    if c.line then
      local _, ih = U.size("sc_line")
      local mode = r.GetGlobalAutomationOverride()
      if mode < 0 or mode > 5 then
        mode = r.GetTrackAutomationMode(strip)
      end
      local ink = C[AUTO[mode] or "dim"]
      U.box(vx - px(2), vy + (px(z.value) - ih) // 2 - px(2), iw, ih + px(4), px(3), ink, 0.95)
      U.icon("sc_line", vx - px(2), vy, iw, px(z.value), 1)
      vx = vx + px(2)
    end
    U.text(
      value,
      vx + iw,
      vy,
      tw + 2,
      px(z.value),
      z.text,
      C.sc_value,
      nil,
      live and (sleeps and 0.7 or 1) or 0.6
    )
  end
  -- mouse
  if a.right then
    control_menu(c)
    return
  end
  if a.press then
    pick(c)
  end
  -- a click only chooses which control learns
  if learn then
    return
  end
  if a.press and a.double and M.y < ry then
    M.held = nil
    rename(c, nid)
    return
  end
  if a.press and not m then
    M.held = nil
    parameter_menu(c, 1)
    return
  end
  if a.press and not ready(b, c) or a.press and not works then
    M.held = nil
    return
  end
  if not works then
    return
  end
  if a.press then
    finish_wheel()
  end
  if c.kind == "switch" then
    if a.click then
      next_step(c, 0)
    end
  elseif c.kind == "menu" then
    if a.press then
      M.held = nil
      step_menu(c, x + px(4), ry + (R + px(22)) // 2)
      return
    end
  elseif a.press and M.alt then
    M.held = nil
    local v = E.normal(strip, c)
    if v then
      E.jump(strip, c, v)
    end
  elseif a.double then
    M.held = nil
    type_value(c)
    return
  elseif a.press then
    drag = {
      id = c.id,
      v = at,
      y = M.y,
      fine = M.shift or M.ctrl,
      turn = E.begin(strip, c.label, { c }),
    }
  elseif a.held and a.moved and drag and drag.id == c.id then
    local now = drag.turn.list[1].now
    local fine = M.shift or M.ctrl
    if fine ~= drag.fine then
      drag.fine, drag.v, drag.y = fine, now, M.y
    end
    -- at its end it turns back at once
    local v = drag.v - (M.y - drag.y) / U.k / (fine and 1800 or 180)
    local to = max(0, min(1, v))
    if v ~= to then
      drag.v, drag.y = to, M.y
    end
    if to ~= now then
      if not E.turn(drag.turn, 1, to) then
        let_go()
      end
      U.dirty = true
    end
  end
  if a.release then
    finish_drag()
  end
  if a.wheel and not M.held then
    local d = U.take_wheel() / 120
    if c.kind ~= "knob" then
      if ready(b, c) then
        next_step(c, d > 0 and 1 or -1)
      end
    elseif ready(b, c) then
      turn_wheel(c, d * ((M.shift or M.ctrl) and 0.002 or 0.02))
    end
  end
end
-- a plug-in without controls: why, and what can be done
local function state_box(b, x, y, w, h)
  outline(x, y, w, h, px(6), px(1), C.sc_frame, 0.35)
  local text, does, fn = "It has no parameters for a knob.", nil, nil
  if b.state == "offline" then
    text, does, fn =
      "This plug-in is offline.", "Set Online", function()
        change("Set online " .. b.name, function()
          r.TrackFX_SetOffline(strip, b.fx, false)
        end)
      end
  elseif b.state == "missing" then
    text = "This plug-in is not installed here, or it could not be loaded."
  elseif b.container then
    text = "A container. The plug-ins inside follow."
  elseif #E.scan(strip, b.f).name > 3 then
    does, fn, text =
      "Add Control…", function()
        choose("Parameter for a new control", b, function(q, p)
          change("Add control", function()
            return E.add_control(strip, b, q.f, p)
          end)
        end)
      end, "No controls yet."
  end
  local l = U.wrap(text, 11, w - px(24), 4)
  local th = #l * px(16) + (does and px(32) or 0)
  local yy = y + (h - th) // 2
  for i, s in ipairs(l) do
    U.text(s, x + px(12), yy + (i - 1) * px(16), w - px(24), px(16), 11, C.sc_value, "c")
  end
  if does then
    local bw = U.width(does, 11) + px(24)
    local a =
      button("state" .. b.guid, x + (w - bw) // 2, yy + #l * px(16) + px(8), bw, px(22), does)
    if a.click and thawed() then
      fn()
    end
  end
end
local function draw_controls(x0, y0, w, h)
  local s, rows, all = plan(h, w)
  wide, room = all, w
  scroll = max(0, min(scroll, wide - room))
  local ox = x0 + (all < w and (w - all) // 2 or -scroll)
  local bar = all > w
  local ch = cell_height(s)
  local deep = rows * ch + (rows - 1) * px(8) + px(INNER)
  local free = h - px(TOP + TITLE) - deep - (bar and px(10) or px(4))
  local top = y0 + max(0, min(free // 2, px(90)))
  local gy = top + px(TOP)
  local fy = gy + px(TITLE)
  U.clip(x0, y0, w, h)
  for i, b in ipairs(L.blocks) do
    local x = ox + b.x
    if x + b.w > x0 and x < x0 + w then
      if i > 1 then
        U.rect(
          x - px(11),
          top + px(4),
          px(1),
          gy + px(TITLE) + deep - top - px(4),
          C.sc_frame,
          0.16
        )
      end
      -- the plug-in: switch, name, arrow. The name stays in sight while its controls are scrolled
      local tx = max(x, min(x0 + px(8), x + b.w - px(120)))
      local tw = min(U.width(b.name, 12), max(px(30), x + b.w - tx - px(46)))
      local on = b.state == "ok"
      local p = U.hit(
        "power" .. b.guid,
        tx - px(3),
        top,
        px(20),
        px(TOP),
        on and "Bypass this plug-in" or "Turn this plug-in on"
      )
      U.icon(
        "power",
        tx,
        top,
        px(14),
        px(TOP),
        on and (p.over and 1 or 0.85) or p.over and 0.7 or 0.35
      )
      if p.click and ready(b) then
        change("Bypass " .. b.name, function()
          r.TrackFX_SetEnabled(strip, b.fx, not r.TrackFX_GetEnabled(strip, b.fx))
        end)
      end
      local a = U.hit(
        "block" .. b.guid,
        tx + px(18),
        top,
        tw + px(24),
        px(TOP),
        b.name .. "\nClick: menu. Double-click: open its window"
      )
      U.bold(b.name, tx + px(20), top, tw, px(TOP), 12, C.sc_title, nil)
      U.icon("b_chev", tx + px(20) + tw + px(6), top, px(8), px(TOP), a.over and 1 or 0.6)
      if a.press or a.right then
        M.held = nil
        block_menu(b, tx + px(18), top + px(TOP))
        return U.clip()
      end
      local note = b.state ~= "ok"
          and ({ bypassed = "Bypassed", offline = "Offline", missing = "Missing" })[b.state]
        or b.source == "automatic" and #b.groups > 0 and "Automatic"
        or nil
      local nx = tx + tw + px(44)
      if note and nx + U.width(note, 10) <= x + b.w then
        U.text(note, nx, top, x + b.w - nx, px(TOP), 10, C.sc_value, nil, 0.75)
      end
      if #b.groups == 0 then
        state_box(b, x, fy, b.w, deep)
      end
      for _, g in ipairs(b.groups) do
        local gx = ox + g.x
        local fade = on and 1 or 0.5
        local tw = low and U.width(U.shorten(g.title, 10, g.w - px(30)), 10) + px(10) or 0
        outline(gx, fy, g.w, deep, px(6), px(1), C.sc_frame, 0.62 * fade, tw)
        if low then
          U.text(
            g.title,
            gx + px(15),
            fy - px(6),
            g.w - px(30),
            px(13),
            10,
            C.sc_title,
            "c",
            on and 0.95 or 0.55
          )
        else
          U.text(g.title, gx, gy, g.w, px(TITLE), 13, C.sc_title, "c", on and 0.95 or 0.55)
        end
        local n = -(-#g // g.cols)
        local inner = n * ch + (n - 1) * px(8)
        local cy = fy + (deep - inner) // 2 + (low and px(2) or 0)
        local cx = gx + (g.w - g.cols * g.cw) // 2
        for k, c in ipairs(g) do
          local col, line = (k - 1) % g.cols, (k - 1) // g.cols
          control(c, cx + col * g.cw, cy + line * (ch + px(8)), g.cw, s)
        end
      end
    else
      for _, g in ipairs(b.groups) do
        for _, c in ipairs(g) do
          c.seen = false
        end
      end
    end
  end
  if bar then
    local by, bh = y0 + h - px(8), px(4)
    local tw = max(px(40), (w - px(16)) * w // all)
    local span = w - px(16) - tw
    local tx = x0 + px(8) + floor(span * scroll / (all - w) + 0.5)
    local a = U.hit("bar", x0, y0 + h - px(12), w, px(12))
    U.box(x0 + px(8), by, w - px(16), bh, px(2), { 0, 0, 0 }, 0.25)
    U.box(tx, by, tw, bh, px(2), C.hover, (a.over or a.held) and 0.6 or 0.38)
    if a.press then
      if M.x < tx or M.x >= tx + tw then
        scroll = (M.x - x0 - px(8) - tw / 2) / span * (all - w)
      end
      drag = { bar = max(0, min(all - w, scroll)) }
      U.dirty = true
    end
    if a.held and drag and drag.bar and a.moved then
      scroll = max(0, min(all - w, drag.bar + a.dx * (all - w) / span))
      U.dirty = true
    end
    if a.release and drag and drag.bar then
      drag = nil
    end
  end
  local over = U.inside(x0, y0, w, h)
  if over and (M.wheel ~= 0 or M.hwheel ~= 0) and bar then
    scroll =
      max(0, min(all - w, scroll + (M.hwheel ~= 0 and M.hwheel or -U.take_wheel()) * U.k * 0.8))
    U.dirty = true
  end
  -- beside everything: nothing is chosen
  if over and M.pressed and not M.taken then
    M.taken = true
    if sel then
      sel = nil
    end
  end
  if over and M.right and not M.taken then
    M.taken = true
    local o = {
      { "Open FX Chain", fx_chain },
      {
        open and "Hide Inspector" or "Show Inspector",
        function()
          open = not open
          setting("inspector", open and 1 or 0)
        end,
      },
      { "-" },
    }
    for _, b in ipairs(L.blocks) do
      o[#o + 1] = { b.name, sub = layout_entries(b) }
    end
    U.menu(o)
  end
  U.clip()
end
local function friendly(x, y, w, h, line, small, does, fn) -- nothing to show: what to do
  local l = U.wrap(small, 11, min(w - px(40), px(420)), 4)
  local th = px(26) + #l * px(16) + (does and px(36) or 0)
  local yy = y + (h - th) // 2
  U.text(line, x + px(10), yy, w - px(20), px(22), 14, C.sc_title, "c")
  for i, s in ipairs(l) do
    U.text(s, x + px(10), yy + px(24) + (i - 1) * px(16), w - px(20), px(16), 11, C.sc_value, "c")
  end
  if does then
    local bw = U.width(does, 11) + px(28)
    local a = button("does", x + (w - bw) // 2, yy + px(34) + #l * px(16), bw, px(22), does)
    if a.press then
      M.held = nil
      fn(x + (w - bw) // 2, yy + px(56) + #l * px(16))
    end
  end
end
local function insert(x, y)
  local t, any = strip, r.TrackFX_GetInstrument(strip) >= 0
  local function add(e)
    change("Insert " .. e.short, function()
      if r.TrackFX_AddByName(t, e.name, false, -1) < 0 then
        return false, e.short .. " could not be loaded."
      end
    end)
  end
  local o = {}
  if t ~= r.GetMasterTrack(0) and not any then
    o = { { "Instrument", sub = P.menu(true, add) }, { "-" } }
  end
  for _, e in ipairs(P.menu(false, add)) do
    o[#o + 1] = e
  end
  U.menu(o, x, y)
end

-- the equalizer
-- ------------------------------------------------------------------------------------------------------------------------
-- Hz from left to right, dB from the middle to the edge
local LOW, HIGH, SPAN = 20, 20000, 18
local function eq_value(c, x, y, w, h, bright) -- a number below the picture: drag, type, Alt-click
  local a = U.hit(
    c.id,
    x,
    y,
    w,
    h,
    c.label
      .. "\nDrag up and down, with Shift in small steps. Double-click to type, Alt-click for the default"
  )
  if a.over or a.held then
    U.box(x, y, w, h, px(4), C.hover, 0.08)
  end
  if not U.typing("value" .. c.id, x + px(3), y, w - px(6), h, 11, C.text, "c") then
    U.text(
      E.shown(strip, c) .. (c.label:find("Bandwidth$") and " oct" or ""),
      x + px(2),
      y,
      w - px(4),
      h,
      11,
      bright and C.sc_label or C.sc_value,
      "c"
    )
  end
  if a.press then
    band = c.band
    if not ready(c.block, c) then
      M.held = nil
      return
    end
  end
  if a.press and M.alt then
    M.held = nil
    local v = E.normal(strip, c)
    if v then
      E.jump(strip, c, v)
    end
  elseif a.double then
    M.held = nil
    type_value(c)
  elseif a.press then
    pull = {
      id = c.id,
      v = E.get(strip, c),
      y = M.y,
      fine = M.shift or M.ctrl,
      turn = E.begin(strip, c.label, { c }),
    }
  elseif a.held and a.moved and pull and pull.id == c.id then
    local now, fine = pull.turn.list[1].now, M.shift or M.ctrl
    if fine ~= pull.fine then
      pull.fine, pull.v, pull.y = fine, now, M.y
    end
    if
      not E.turn(
        pull.turn,
        1,
        max(0, min(1, pull.v - (M.y - pull.y) / U.k / (fine and 1800 or 180)))
      )
    then
      let_go()
    end
    U.dirty = true
  end
  if a.release then
    finish_pull()
  end
end
local function draw_eq(x0, y0, w, h)
  local b = equalizers()
  if not b then
    return friendly(
      x0,
      y0,
      w,
      h,
      "No equalizer on “" .. name_of(strip) .. "”",
      "Insert ReaEQ and drag the points of its curve here.",
      "Insert ReaEQ",
      function()
        if not thawed() then
          return
        end
        local t = strip
        change("Insert EQ", function()
          local n = r.TrackFX_AddByName(t, "ReaEQ (Cockos)", false, -1)
          if n < 0 then
            return false, "ReaEQ could not be loaded."
          end
          local at = r.TrackFX_GetInstrument(t) + 1
          if at < n then
            r.TrackFX_CopyToTrack(t, n, t, at, true)
          end
        end)
      end
    )
  end
  if b.state ~= "ok" and b.state ~= "bypassed" then
    return state_box(b, x0 + px(16), y0 + px(16), w - px(32), h - px(32))
  end
  if not E.there(strip, b) then
    return
  end
  local bands = E.bands(strip, b)
  local on = b.state == "ok"
  local table_h = h >= px(210) and px(70) or 0
  local gx, gy = x0 + px(14), y0 + px(12)
  local gw, gh = w - px(28), h - px(24) - table_h
  U.box(gx - px(1), gy - px(1), gw + 2 * px(1), gh + 2 * px(1), px(7), C.sc_frame, 0.30)
  U.box(gx, gy, gw, gh, px(6), C.sc_well)
  local ax = gx + px(8)
  local aw = gw - px(8) - px(34)
  local mid = gy + (gh - px(18)) // 2
  local half = (gh - px(18)) // 2 - px(9)
  local function at_hz(f)
    return ax + math.log(f / LOW) / math.log(HIGH / LOW) * aw
  end
  local function at_db(d)
    return mid - max(-SPAN - 0.8, min(SPAN + 0.8, d)) / SPAN * half
  end
  for _, d in ipairs({ -18, -12, -6, 0, 6, 12, 18 }) do
    local y = floor(at_db(d))
    U.rect(ax, y, aw, px(1), C.hover, d == 0 and 0.26 or 0.08)
    if gh > px(110) or d % 12 == 0 and d == 0 then
      U.text(
        d > 0 and "+" .. d or d,
        gx + gw - px(32),
        y - px(7),
        px(26),
        px(14),
        9,
        C.sc_value,
        "r",
        0.75
      )
    end
  end
  for _, f in ipairs({ 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000 }) do
    local x = floor(at_hz(f))
    U.rect(x, gy + px(4), px(1), gh - px(22), C.hover, 0.08)
    U.text(
      f >= 1000 and f // 1000 .. "k" or f,
      max(gx + px(4), min(x - px(20), gx + gw - px(44))),
      gy + gh - px(17),
      px(40),
      px(14),
      9,
      C.sc_value,
      f == 20 and nil or "c",
      0.75
    )
  end
  -- the curve
  local step = 2
  local n = aw // step
  local e = E.response(strip, b, n)
  local ink = on and C.curve or C.dim
  local thick = 0.8 * U.k
  local function v(i)
    local p = i / step
    local k = floor(p)
    local q = p - k
    k = max(1, min(n - 1, k + 1))
    return at_db(e[k] + (e[k + 1] - e[k]) * q) + 0.5
  end
  for i = 0, aw - 1 do
    local q = v(i)
    U.rect(ax + i, floor(min(q, mid)), 1, max(1, floor(abs(q - mid))), ink, 0.16)
    local a, c = (v(max(0, i - 1)) + q) / 2, (q + v(min(aw - 1, i + 1))) / 2
    local y1, y2 = min(a, c, q) - thick, max(a, c, q) + thick
    for yk = floor(y1), math.ceil(y2) - 1 do
      U.rect(ax + i, yk, 1, 1, ink, min(1, yk + 1 - y1, y2 - yk))
    end
  end
  -- a point per band. The mouse asks those that are on first; they are drawn last
  local hot
  local order = {}
  for i, q in ipairs(bands) do
    if q.on then
      order[#order + 1] = i
    end
  end
  for i, q in ipairs(bands) do
    if not q.on then
      order[#order + 1] = i
    end
  end
  local R = px(9)
  local act = {}
  for _, i in ipairs(order) do
    local q = bands[i]
    local x, y = floor(at_hz(max(LOW, min(HIGH, q.hz)))), floor(at_db(q.level and q.db or 0))
    q.x, q.y = x, y
    local a = U.hit(
      "eq" .. i,
      x - R,
      y - R,
      2 * R,
      2 * R,
      not pull
          and q.name .. ": " .. E.shown(strip, q.freq) .. (q.level and ", " .. E.shown(
            strip,
            q.gain
          ) or "") .. "\nDrag it. The mouse wheel makes it wider or narrower"
        or nil
    )
    act[i] = not hot and (a.over or a.held) or false
    if act[i] then
      hot = i
    end
    if a.right then
      band = i
      local fr = q.freq
      U.menu({
        { q.name, off = true },
        {
          "Band On",
          function()
            if ready(b) then
              change((q.on and "Turn off " or "Turn on ") .. q.name, function()
                return r.TrackFX_SetNamedConfigParm(
                  strip,
                  b.fx,
                  "BANDENABLED" .. i - 1,
                  q.on and "0" or "1"
                )
              end)
            end
          end,
          on = q.on,
        },
        {
          "Flat",
          function()
            if q.level and ready(b, q.gain) then
              E.jump(strip, q.gain, E.normal(strip, q.gain))
            end
          end,
          off = not q.level,
        },
        { "-" },
        {
          "Automation of the Frequency",
          function()
            if ready(b) then
              change("Automation of " .. fr.label, function()
                return E.toggle_line(strip, fr)
              end)
            end
          end,
          on = E.line(strip, fr) and E.line_shown(E.line(strip, fr)),
        },
        {
          "Automation of the Gain",
          function()
            if ready(b) then
              change("Automation of " .. q.gain.label, function()
                return E.toggle_line(strip, q.gain)
              end)
            end
          end,
          off = not q.level,
          on = E.line(strip, q.gain) and E.line_shown(E.line(strip, q.gain)),
        },
        { "-" },
        {
          "Open Plug-in Window",
          function()
            show(b)
          end,
        },
      })
      return
    end
    if a.press then
      band = i
      local both = { label = q.name, maps = { q.freq.main, q.level and q.gain.main or nil } }
      if not ready(b, both) then
        M.held = nil
        return
      end
      if M.alt or a.double then
        M.held = nil
        if q.level then
          E.jump(strip, q.gain, E.normal(strip, q.gain))
        end
      else
        pull = {
          point = i,
          x = M.x,
          y = M.y,
          hz = q.hz,
          db = q.db,
          turn = E.begin(strip, "EQ " .. q.name, { q.freq, q.level and q.gain or nil }),
        }
      end
    elseif a.held and a.moved and pull and pull.point == i then
      -- each direction for itself, from where the point stood: a move to the side leaves the gain
      -- alone, also one that is beyond the picture
      local g, dx, dy = pull.turn, M.x - pull.x, M.y - pull.y
      pull.wide, pull.tall = pull.wide or abs(dx) >= px(3), pull.tall or abs(dy) >= px(3)
      local ok = true
      if pull.wide then
        local f =
          max(min(LOW, pull.hz), min(max(HIGH, pull.hz), pull.hz * (HIGH / LOW) ^ (dx / aw)))
        local z = dx == 0 and g.list[1].at
          or E.value_of(strip, b.fx, q.freq.main.p, ("%.1f Hz"):format(f))
        if z then
          ok = E.turn(g, 1, z)
        end
      end
      if pull.tall and g.list[2] then
        local d = max(min(-SPAN, pull.db), min(max(SPAN, pull.db), pull.db - dy / half * SPAN))
        if abs(d) < 0.25 then
          d = 0
        end
        local z = dy == 0 and g.list[2].at
          or E.value_of(strip, b.fx, q.gain.main.p, ("%.1f dB"):format(d))
        if z then
          ok = E.turn(g, 2, z) and ok
        end
      end
      if not ok then
        let_go()
      end
      U.dirty = true
    end
    if a.release then
      finish_pull()
    end
    if a.wheel and not M.held and ready(b, q.q) then
      band = i
      turn_wheel(q.q, U.take_wheel() / 120 * 0.02)
    end
  end
  for k = #order, 1, -1 do
    local i = order[k]
    local q = bands[i]
    local x, y = q.x, q.y
    local lit = act[i] or band == i
    U.box(x - R, y - R, 2 * R, 2 * R, R, C.field, q.on and 1 or 0.6)
    U.box(
      x - R + px(1),
      y - R + px(1),
      2 * R - 2 * px(1),
      2 * R - 2 * px(1),
      R - px(1),
      lit and C.sc_label or ink,
      q.on and on and 1 or 0.4
    )
    U.text(i, x - R, y - R, 2 * R, 2 * R, 10, C.field, "c")
  end
  if table_h == 0 then
    return
  end
  local cw = min(px(150), (gw - px(8)) // (#bands + 1))
  local tx = gx + (gw - cw * (#bands + 1)) // 2
  local ty = gy + gh + px(8)
  local rh = px(16)
  for i, q in ipairs(bands) do
    local x = tx + (i - 1) * cw
    local act = band == i or hot == i
    if act then
      U.box(x + px(2), ty - px(2), cw - px(4), table_h - px(2), px(5), C.hover, 0.07)
    end
    U.text(
      i .. "  " .. q.name,
      x + px(4),
      ty,
      cw - px(8),
      rh,
      10,
      C.sc_title,
      "c",
      q.on and 0.9 or 0.5
    )
    eq_value(q.freq, x + px(8), ty + rh, cw - px(16), rh, act)
    if q.level then
      eq_value(q.gain, x + px(8), ty + 2 * rh, cw - px(16), rh, act)
    else
      U.text("-", x, ty + 2 * rh, cw, rh, 11, C.sc_value, "c", 0.6)
    end
    eq_value(q.q, x + px(8), ty + 3 * rh, cw - px(16), rh, act)
  end
  local g = bands.gain
  if g then
    local x = tx + #bands * cw
    U.text("Volume", x + px(4), ty, cw - px(8), rh, 10, C.sc_title, "c", 0.9)
    eq_value(g, x + px(8), ty + rh, cw - px(16), rh, false)
  end
end

-- the inspector
-- -----------------------------------------------------------------------------------------------------------------------
local function mapping_menu(c, x, y)
  local m = c.maps[row]
  U.menu({
    {
      "Add Mapping…",
      function()
        parameter_menu(c, #c.maps + 1)
      end,
      off = #c.maps >= 8 or not c.main,
    },
    {
      "Add Mapping by Learning",
      function()
        row = #c.maps + 1
        start_learn()
      end,
      off = #c.maps >= 8 or not c.main,
    },
    {
      "Choose Parameter…",
      function()
        parameter_menu(c, row)
      end,
    },
    {
      "Delete Mapping",
      function()
        local k = row
        row = max(1, row - 1)
        edit(c, "Delete mapping of " .. c.label, function(d)
          table.remove(d.maps, k)
        end)
      end,
      off = not m,
    },
    { "-" },
    {
      "Move Up",
      function()
        local k = row
        row = k - 1
        edit(c, "Move mapping of " .. c.label, function(d)
          table.insert(d.maps, k - 1, table.remove(d.maps, k))
        end)
      end,
      off = not m or row < 2,
    },
    {
      "Move Down",
      function()
        local k = row
        row = k + 1
        edit(c, "Move mapping of " .. c.label, function(d)
          table.insert(d.maps, k + 1, table.remove(d.maps, k))
        end)
      end,
      off = not m or row >= #c.maps,
    },
    { "-" },
    {
      "Copy All Mappings",
      function()
        local o = {}
        for _, q in ipairs(c.maps) do
          if q.f and q.p then
            o[#o + 1] = {
              key = q.f.key,
              ident = q.ident,
              name = q.name,
              nth = q.nth,
              lo = q.lo,
              hi = q.hi,
              def = q.def,
            }
          end
        end
        clipboard =
          { maps = o, label = c.label, curve = c.curve, kind = c.kind ~= "knob" and c.kind or nil }
      end,
      off = not c.main,
    },
    {
      "Paste Mappings",
      function()
        local list, lost = {}, 0 -- to the plug-ins of the same kind on this track
        for _, q in ipairs(clipboard.maps) do
          local f = c.block.key == q.key and c.block.f
          if not f then
            for _, b in ipairs(L.blocks) do
              if b.key == q.key then
                f = f or b.f
              end
            end
          end
          local p = f and E.find(strip, f, q)
          if p then
            local n = E.target(strip, c.block, f, p)
            n.lo, n.hi, n.def = q.lo, q.hi, q.def
            list[#list + 1] = n
          else
            lost = lost + 1
          end
        end
        if #list == 0 then
          return say("This track has no plug-in with that parameter.", true)
        end
        edit(c, "Paste mappings to " .. c.label, function(d)
          d.maps, d.label, d.curve, d.kind, d.live =
            list, clipboard.label, clipboard.curve, clipboard.kind, nil
        end)
        if lost > 0 then
          say(
            lost == 1 and "One parameter is not on this track and was left out."
              or lost .. " parameters are not on this track and were left out."
          )
        end
      end,
      off = not clipboard,
    },
  }, x, y)
end
local function draw_inspector(y0, w, h)
  U.rect(0, y0, w, h, C.panel)
  U.rect(w - px(1), y0, px(1), h, C.line)
  U.clip(0, y0, w, h)
  local y = y0 - side
  local I = px(10)
  local H = px(22)
  local c = chosen()
  local b = c and c.block or L.blocks[1]
  local function gap(n)
    y = y + px(n)
  end
  gap(8)
  -- the layout
  local a = U.hit(
    "i_layout",
    I,
    y,
    w - 2 * I,
    H,
    "The controls of this plug-in: add some, save them as your standard, go back"
  )
  U.box(I, y, w - 2 * I, H, px(5), C.b_button)
  if a.over then
    U.box(I, y, w - 2 * I, H, px(5), C.hover, 0.08)
  end
  local uw = U.size("updown")
  local st = b and SOURCE[b.source] or ""
  local sw = U.width(st, 11)
  U.text(
    b and b.short or "No plug-in",
    I + px(9),
    y,
    w - 2 * I - px(34) - sw - uw,
    H,
    11,
    b and C.text or C.dim
  )
  U.text(st, w - I - uw - px(14) - sw, y, sw + 2, H, 11, C.dim)
  U.icon("updown", w - I - uw - px(7), y, uw, H, 0.75)
  if a.press and b then
    M.held = nil
    local o = layout_entries(b)
    table.remove(o, 1)
    U.menu(o, I, y + H)
    return U.clip()
  end
  y = y + H
  gap(6)
  -- the name
  U.box(I, y, w - 2 * I, H, px(5), C.entry)
  a = c and U.hit("i_name", I, y, w - 2 * I, H, "Name of the control: click to type") or {}
  if not U.typing("i_name", I + px(9), y, w - 2 * I - px(18), H, 11, C.text) then
    U.text(
      c and c.label or "No control is chosen",
      I + px(9),
      y,
      w - 2 * I - px(18),
      H,
      11,
      c and C.text or C.faint
    )
  end
  if a.click and not U.edit then
    rename(c, "i_name")
  end
  y = y + H
  gap(8)
  U.rect(0, y, w, px(1), C.line)
  gap(1)
  -- mapping
  local head = px(30)
  local lw = U.width("Learn", 11) + px(20)
  U.text("Parameter Mapping", I, y, w - 2 * I - lw - px(50), head, 12, C.text)
  a = button(
    "i_learn",
    w - I - lw,
    y + (head - H) // 2,
    lw,
    H,
    "Learn",
    learn and "on" or not strip and "off" or nil,
    "Move a parameter in the window of the plug-in, and the chosen control turns it"
  )
  if a.click then
    if learn then
      stop_learn()
    else
      start_learn(not c and b or nil)
    end
  end
  a = button(
    "i_more",
    w - I - lw - px(42),
    y + (head - H) // 2,
    px(36),
    H,
    "",
    not c and "off" or nil,
    "Add, delete, copy and paste mappings"
  )
  U.icon("b_dots", w - I - lw - px(42) + px(5), y, px(13), head, c and 0.9 or 0.3)
  U.icon("b_chev", w - I - lw - px(42) + px(22), y, px(9), head, c and 0.7 or 0.2)
  if a.press then
    M.held = nil
    mapping_menu(c, w - I - lw - px(42), y + (head + H) // 2)
    return U.clip()
  end
  y = y + head
  local list = c and c.maps or {}
  row = max(1, min(row, max(1, #list + (learn and 1 or 0))))
  local RH = px(24)
  for k = 1, max(1, #list + (learn and row > #list and #list > 0 and 1 or 0)) do
    local m = list[k]
    local iw = px(28)
    U.rect(0, y, w, RH, k == row and c and C.group or k % 2 == 0 and C.row_a or C.box)
    local win = m
        and m.f
        and U.hit("i_win" .. k, w - iw - px(4), y, iw, RH, "Open the window of " .. m.f.name)
      or {}
    a = c and U.hit("i_map" .. k, 0, y, w - iw - px(4), RH, "Click to choose another parameter")
      or {}
    local name = m and E.tidy(m.p and E.scan(strip, m.f).name[m.p] or m.name) or "Unmapped"
    if m and m.f and c and m.f.guid ~= c.block.guid then
      name = name .. " (" .. m.f.name .. ")"
    end
    if m and not m.p and (not m.f or m.f.state == "ok" or m.f.state == "bypassed") then
      name = name .. " (not found)"
    end
    U.text(name, I, y, w - I - iw - uw - px(16), RH, 11, m and C.text or C.dim)
    if c then
      U.icon("updown", w - iw - uw - px(8), y, uw, RH, a.over and 0.95 or 0.6)
    end
    U.icon("sc_window", w - iw - px(4), y, iw, RH, m and (win.over and 1 or 0.65) or 0.2)
    if win.click then
      float(m.f)
    end
    if a.press then
      M.held = nil
      local again = row == k or not m or M.x > w - iw - uw - px(16)
      row = k
      U.dirty = true
      if again then
        parameter_menu(c, k)
      end
    end
    y = y + RH
  end
  gap(8)
  -- range
  local m = list[row]
  local usable = m and m.p and E.there(strip, m.f)
  local fw = (w - 2 * I - px(74) - px(38)) // 2
  local function number(id, x, which)
    local v = usable and m[which] or 0
    if range and range.id == id then
      v = range.v
    end
    a = usable
        and U.hit(
          id,
          x,
          y,
          fw,
          H,
          "Where the parameter stands at this end of the control.\nDrag, double-click to type, Alt-click for the whole range"
        )
      or {}
    U.box(x, y, fw, H, px(5), C.entry)
    if a.over or a.held then
      U.box(x, y, fw, H, px(5), C.hover, 0.05)
    end
    if not U.typing(id, x + px(6), y, fw - px(12), H, 11, C.text, "r") and usable then
      U.text(E.text(strip, m.f.fx, m.p, v), x + px(4), y, fw - px(10), H, 11, C.text, "r")
    end
    local function put(q)
      if ready(c.block) then
        local k = row
        edit(c, "Range of " .. c.label, function(d)
          if abs(d.maps[k][which] - q) < 1e-9 then
            return false
          end
          d.maps[k][which] = q
        end)
      end
    end
    if a.press and M.alt then
      M.held = nil
      local flip = m.lo > m.hi
      put((which == "lo") ~= flip and 0 or 1)
    elseif a.double then
      M.held = nil
      U.type(id, E.text(strip, m.f.fx, m.p, v), function(s)
        if not E.there(strip, m.f) or s == E.text(strip, m.f.fx, m.p, v) then
          return
        end
        local q = E.value_of(strip, m.f.fx, m.p, s)
        if q then
          put(q)
        else
          say("“" .. s .. "” is not a value of this parameter.", true)
        end
      end)
    elseif a.press then
      range = { id = id, v = v, from = v }
    elseif a.held and a.moved and range and range.id == id then
      range.v = max(0, min(1, range.from - a.dy / U.k / ((M.shift or M.ctrl) and 1800 or 180)))
      U.dirty = true
    end
    if a.release and range then
      local q = range
      range = nil
      if q.v ~= q.from then
        put(q.v)
      end
    end
  end
  local col = px(74)
  U.text("Range Min:", 0, y, I + col - px(8), H, 11, usable and C.text or C.off_text, "r")
  number("i_lo", I + col, "lo")
  U.text("Max:", I + col + fw, y, px(32), H, 11, usable and C.text or C.off_text, "r")
  number("i_hi", w - I - fw, "hi")
  y = y + H
  gap(8)
  U.text("Invert:", 0, y, I + col - px(8), H, 11, usable and C.text or C.off_text, "r")
  local on = usable and m.lo > m.hi
  local s = px(14)
  a = usable
      and U.hit("i_invert", I + col - px(4), y, px(24), H, "Turn the parameter the other way round")
    or {}
  U.box(
    I + col,
    y + (H - s) // 2,
    s,
    s,
    px(3.5),
    on and C.accent or C.b_button,
    usable and 1 or 0.6
  )
  if a.over then
    U.box(I + col, y + (H - s) // 2, s, s, px(3.5), C.hover, 0.1)
  end
  if on then
    U.icon("check", I + col, y + (H - s) // 2, s, s)
  end
  if a.click then
    local k = row
    edit(c, "Invert " .. c.label, function(d)
      local q = d.maps[k]
      q.lo, q.hi = q.hi, q.lo
    end)
  end
  local CURVE = { "Even", "Fine", "Very Fine" }
  local cx = I + col + px(20)
  U.text("Scaling:", cx, y, px(66), H, 11, c and c.main and C.text or C.off_text, "r")
  a = c
      and c.main
      and U.hit(
        "i_curve",
        cx + px(72),
        y,
        w - I - cx - px(72),
        H,
        "How the way of the knob is shared out: fine gives more room to the low values"
      )
    or {}
  U.box(cx + px(72), y, w - I - cx - px(72), H, px(5), C.b_button, c and c.main and 1 or 0.6)
  if a.over then
    U.box(cx + px(72), y, w - I - cx - px(72), H, px(5), C.hover, 0.08)
  end
  if c and c.main then
    U.text(
      CURVE[max(1, min(3, floor(c.curve + 0.5)))],
      cx + px(80),
      y,
      w - I - cx - px(88) - uw - px(8),
      H,
      11,
      C.text
    )
  end
  U.icon("updown", w - I - uw - px(7), y, uw, H, c and c.main and 0.75 or 0.25)
  if a.press then
    M.held = nil
    local o = {}
    for i, t in ipairs(CURVE) do
      o[i] = {
        t,
        function()
          edit(c, "Scaling of " .. c.label, function(d)
            if d.curve == i then
              return false
            end
            d.curve = i
          end)
        end,
        on = floor(c.curve + 0.5) == i,
      }
    end
    U.menu(o, cx + px(72), y + H)
    return U.clip()
  end
  y = y + H
  gap(8)
  U.rect(0, y, w, px(1), C.line)
  gap(1)
  -- hardware
  local hw = c and hardware(c)
  U.text("External Assignment", I, y, w - 2 * I - lw - px(8), head, 12, C.text)
  a = button(
    "i_hard",
    w - I - lw,
    y + (head - H) // 2,
    lw,
    H,
    "Learn",
    not (c and c.main) and "off" or nil,
    "Turn this parameter with a knob of your keyboard or controller: opens REAPER's MIDI Learn"
  )
  if a.click then
    assign_hardware(c)
  end
  y = y + head
  U.text(
    hw or "No hardware control",
    I,
    y,
    w - 2 * I - (hw and px(24) or 0),
    px(20),
    11,
    hw and C.text or C.faint
  )
  if hw then
    a = U.hit("i_soft", w - I - px(16), y, px(16), px(20), "Remove the assignment")
    U.icon("cross", w - I - px(16), y, px(16), px(20), a.over and 1 or 0.7)
    if a.click and ready(c.block) then
      local q = c.main
      change("Remove hardware control of " .. c.label, function()
        r.TrackFX_SetNamedConfigParm(strip, q.f.fx, "param." .. q.p .. ".learn.midi1", "")
        r.TrackFX_SetNamedConfigParm(strip, q.f.fx, "param." .. q.p .. ".learn.osc", "")
      end)
    end
  end
  y = y + px(20)
  gap(8)
  local over = max(0, y + side - y0 - h)
  if side > over then
    side = over
    U.dirty = true
  end
  if over > 0 then
    local th = max(px(20), h * h // (h + over))
    U.box(w - px(5), y0 + (h - th) * side // over, px(3), th, px(1), C.hover, 0.3)
  end
  if U.inside(0, y0, w, h) then
    if M.wheel ~= 0 then
      side = max(0, min(over, side - U.take_wheel() * U.k // 3))
      U.dirty = true
    end
    if M.pressed then
      M.taken = true
    end
    if M.right then
      M.taken = true
    end
  end
  U.clip()
end

-- the bar above
-- ----------------------------------------------------------------------------------------------------------------------
local function header()
  local h = px(HEAD)
  local H = px(21)
  local y = (h - H) // 2
  local x = px(8)
  U.rect(0, 0, U.w, h, C.head)
  U.rect(0, h - px(1), U.w, px(1), C.line)
  local a = button(
    "inspector",
    x,
    y,
    px(28),
    H,
    "sc_inspector",
    open and view == "controls" and "on" or nil,
    "Show or hide the Smart Control inspector"
  )
  if a.click then
    open = view == "eq" or not open
    view = "controls"
    setting("inspector", open and 1 or 0)
    if not open then
      stop_learn()
    end
    U.dirty = true
  end
  x = x + px(36)
  local right = U.w - px(8) - px(28) * 2 - px(6)
  -- what to do now, where nothing is covered and nothing has to move
  if learn then
    local done = U.width("Done", 11) + px(24)
    local w = right - px(8) - x
    local tw = w - done - px(18)
    local l = U.wrap(learn.text, U.width(learn.text, 11) > tw and 10 or 11, tw, 2)
    local th = #l > 1 and px(13) or H
    U.box(x, y - (#l > 1 and px(3) or 0), w, H + (#l > 1 and px(6) or 0), px(6), C.card)
    U.rect(x, y + px(3), px(2), H - px(6), learn.bad and C.latch or C.accent)
    for i, s in ipairs(l) do
      U.text(
        s,
        x + px(10),
        #l > 1 and h // 2 - px(13) + (i - 1) * th or y,
        tw,
        th,
        #l > 1 and 10 or 11,
        C.text
      )
    end
    if
      button("done", x + w - done - px(2), y + px(2), done, H - px(4), "Done", "on", "End learning").click
    then
      stop_learn()
    end
  else
    -- Track | Master
    local tight = U.w < px(620)
    local to = track and (other[track] or r.GetMasterTrack(0))
    local label = to and alive(to) and name_of(to) or "Master"
    local tw, mw =
      px(tight and 48 or 76),
      max(px(tight and 48 or 72), min(px(tight and 70 or 130), U.width(label, 11) + px(20)))
    local uw = U.size("updown")
    a = button(
      "track",
      x,
      y,
      tw,
      H,
      "Track",
      not second and "on" or nil,
      track and "Controls of the selected track: " .. name_of(track)
        or "Controls of the selected track",
      "left"
    )
    if a.click and second then
      second = false
      scroll = 0
      U.dirty = true
    end
    a = button(
      "master",
      x + tw,
      y,
      mw + px(20),
      H,
      "",
      second and "on" or nil,
      "Controls of a strip the track plays through. The arrows choose which one",
      "right"
    )
    U.text(label, x + tw + px(4), y, mw - px(8), H, 11, second and C.on_text or C.b_text, "c")
    if not second then
      U.rect(x + tw, y + px(4), px(1), H - px(8), C.b_edge)
    end
    U.rect(
      x + tw + mw,
      y + px(4),
      px(1),
      H - px(8),
      second and C.on_text or C.b_edge,
      second and 0.35 or 1
    )
    U.icon("updown", x + tw + mw + (px(20) - uw) // 2, y, uw, H, 0.8)
    if a.press and M.x >= x + tw + mw then
      M.held = nil
      local o = {}
      if track then
        for _, t in ipairs(targets(track)) do
          o[#o + 1] = {
            name_of(t),
            function()
              other[track] = t
              second = true
              scroll = 0
            end,
            on = t == to,
          }
        end
      end
      if #o > 0 then
        U.menu(o, x + tw, y + H)
      end
      return
    elseif a.click and not second then
      second = true
      scroll = 0
      U.dirty = true
    end
    x = x + tw + mw + px(28)
    -- compare
    local cw = U.width("Compare", 11) + px(20)
    local sw = px(tight and 58 or 76)
    local mid = max(x + (U.w >= px(560) and cw + px(8) or 0), (U.w - 2 * sw) // 2)
    mid = min(mid, right - px(8) - 2 * sw)
    if U.w >= px(560) then
      local state = strip and alive(strip) and not frozen() and E.compare_state(strip, L) or ""
      a = button(
        "compare",
        x,
        y,
        cw,
        H,
        "Compare",
        state == "" and "off" or state == "before" and "on" or nil,
        state == "before" and "You hear the sound before your changes. Click for the changes"
          or "Hear the sound as it was before you turned the first control"
      )
      if a.click then
        if E.writing(strip) then
          say("Automation is written now. Stop first.", true)
        else
          let_go()
          E.compare(strip, L)
          U.dirty = true
        end
      end
    end
    if mid >= x then
      a = button(
        "controls",
        mid,
        y,
        sw,
        H,
        "Controls",
        view == "controls" and "on" or nil,
        "Show the controls",
        "left"
      )
      if a.click then
        view = "controls"
        U.dirty = true
      end
      a = button(
        "eq",
        mid + sw,
        y,
        sw,
        H,
        "EQ",
        view == "eq" and "on" or nil,
        "Show the equalizer of this strip",
        "right"
      )
      if a.click then
        view = "eq"
        U.dirty = true
      end
      -- several equalizers: which one
      local b, all, at = equalizers()
      x = mid + 2 * sw + px(10)
      if view == "eq" and #all > 1 then
        local function name(i)
          local n = 0
          for _, q in ipairs(all) do
            if q.name == all[i].name then
              n = n + 1
            end
          end
          return n > 1 and all[i].name .. " " .. i or all[i].name
        end
        local w = min(right - px(8) - x, U.width(name(at), 11) + uw + px(22))
        a = button(
          "which",
          x,
          y,
          w,
          H,
          "",
          nil,
          "This strip has " .. #all .. " equalizers. Choose the one to see"
        )
        U.text(name(at), x + px(8), y, w - uw - px(16), H, 11, C.b_text)
        U.icon("updown", x + w - uw - px(6), y, uw, H, 0.8)
        if a.press then
          M.held = nil
          local o = {}
          for i, q in ipairs(all) do
            o[i] = {
              name(i),
              function()
                let_go()
                eq_guid, band = q.guid, nil
                U.dirty = true
              end,
              on = i == at,
            }
          end
          U.menu(o, x, y + H)
          return
        end
      end
    end
  end
  local c = chosen()
  local b = view == "eq" and equalizers() or c and c.block or L.blocks[1]
  a = button(
    "window",
    right,
    y,
    px(28),
    H,
    "sc_window",
    not b and "off" or nil,
    b and "Open or close the window of " .. b.name .. "\nRight-click: all plug-ins"
  )
  if a.click then
    float(b)
  end
  if a.right or a.press and #L.blocks > 1 and M.alt then
    M.held = nil
    local o = {}
    for _, q in ipairs(L.blocks) do
      o[#o + 1] = {
        q.name,
        function()
          float(q)
        end,
        on = r.TrackFX_GetFloatingWindow(strip, q.fx) ~= nil,
        off = q.state == "missing",
      }
    end
    U.menu(o, right, y + H)
    return
  end
  a = button(
    "chain",
    right + px(34),
    y,
    px(28),
    H,
    "sc_chain",
    not strip and "off" or nil,
    "Open or close the FX chain of this strip"
  )
  if a.click then
    fx_chain()
  end
end

local function draw()
  find_strip()
  if sign == nil then
    refresh(true)
  end
  local top = px(HEAD)
  local iw = open and view == "controls" and min(px(300), max(px(236), U.w * 42 // 100)) or 0
  if iw > U.w - px(120) then
    iw = 0
  end
  U.note_hit(U.h)
  local w, h = U.w - iw, U.h - top
  backdrop(iw, top, w, h)
  controls(function(c)
    c.seen = false
  end)
  if not strip or not alive(strip) then
    friendly(
      iw,
      top,
      w,
      h,
      "Select a track",
      "Its most important knobs appear here, ready to turn."
    )
  elseif frozen() then
    friendly(
      iw,
      top,
      w,
      h,
      "“" .. name_of(strip) .. "” is frozen",
      "Unfreeze the track to turn its knobs. The snowflake button in the track header does that."
    )
  elseif #L.blocks == 0 and view ~= "eq" then
    friendly(
      iw,
      top,
      w,
      h,
      "No plug-ins on “" .. name_of(strip) .. "”",
      "Choose a sound in the Library or insert a plug-in. Its most important knobs appear here.",
      "Insert Plug-in",
      insert
    )
  elseif view == "eq" then
    draw_eq(iw, top, w, h)
  else
    draw_controls(iw, top, w, h)
  end
  if iw > 0 then
    draw_inspector(top, iw, h)
  end
  header()
  U.note_draw()
end
local function step()
  -- while it is held: REAPER takes half a second of rest for the end and makes an undo step
  for _, g in ipairs({ drag or false, pull or false }) do
    local n = g and g.turn
    if n and n.moved and M.now - n.set > 0.1 and not E.again(n) then
      let_go()
      break
    end
  end
  -- another tab of the docker covers the panel
  if (drag or pull) and U.covered then
    let_go()
  end
  if drag and not M.held then
    finish_drag()
  end
  if pull and not M.held then
    finish_pull()
  end
  if range and not M.held then
    range = nil
  end
  if wheel and M.now > wheel.till then
    finish_wheel()
  end
  if learn then
    if not strip or not alive(strip) then
      learn = nil
    else
      step_learn()
      if chosen() then
        U.dirty = true
      end
    end
  end
end
local function key(c)
  if c == 27 and U.pop then
    U.pop = nil
    U.dirty = true
    return true
  elseif c == 27 and learn then
    stop_learn()
    return true
  end
end
U.run({
  name = "smart",
  title = "Smart Controls",
  command = "SMART",
  w = 900,
  h = 300,
  dock = 0,
  draw = draw,
  signature = signature,
  step = step,
  key = key,
})
