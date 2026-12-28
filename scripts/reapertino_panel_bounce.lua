-- The window "Bounce Regions in Place", after the one of Logic 13. Control+B (Super+B) opens and closes it. What it does stands in reapertino_bounce.lua. Until OK is pressed it changes
-- nothing, neither the project nor what is remembered. While REAPER renders the window is away; when the bounce was stopped it comes back with the reason.
--
-- Keys: what is typed goes to the name. Enter: OK, Escape: Cancel, Tab and Shift+Tab walk through the fields, arrows choose within one, Space presses the one with the blue ring.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local B = dofile(HERE .. "reapertino_bounce.lua")
local s, why = B.look()                        -- the selection
local function mark(k) return r.GetExtState("ReaPertinoLive", "panel_bounce_" .. k) ~= "" end
if not s and not mark("end") and not mark("key") then B.core.tell(why) return end          -- with a mark it was open: the command closes it
local U = dofile(HERE .. "reapertino_ui.lua")
U.em = true
local C, M, K, px = U.c, U.mouse, U.KEY, U.px
local max, min, floor = math.max, math.min, math.floor
local DARK = U.look.variant == "dark13"
local WHITE = {255, 255, 255}

local o = B.read()
local name, own = s and B.name(s) or "", false          -- own: somebody has typed it, so it no longer follows the selection
local focus = "name"
local e = {no = {}}                            -- what counts: the choices as far as this selection allows them
local FILES = {{"one", "One File"}, {"track", "One File per Track"}, {"region", "One File per Region"}}
local LEVEL = {{"off", "Off"}, {"over", "Overload Protection Only"}, {"on", "On"}}
local DEST, SOURCE = {{"new", "New Track"}, {"sel", "Selected Track"}}, {{"leave", "Leave"}, {"mute", "Mute"}, {"delete", "Delete"}}
local CHECKS = {
  {"outs", "Include Instrument Multi-Outputs", "The other outputs of an instrument, which go to tracks of their own, are in the file as well", "The instrument has no other outputs"},
  {"bypass", "Bypass Effect Plug-ins", "Without the effects of the track. An instrument stays on"},
  {"tail", "Add Effects Tail to File", "The file goes on until reverb and echoes are silent"},
  {"tail_region", "Add Effects Tail to Region", "The new region is as long as its file", "First add the tail to the file"},
  {"automation", "Include Volume/Pan Automation", "Off: fader, pan and their automation are not in the file, the new track gets a copy", "Needed for one file out of several tracks and for the other outputs of an instrument"},
}

-- sizes in points -----------------------------------------------------------------------------------------------------------
local W, H, EDGE, LEFT = 400, 370, 16, 118      -- LEFT: where the fields begin, their names end 8 before it
local ROW = {name = 44, dest = 76, files = 104, source = 134, checks = 164, normalize = 272, foot = 322}
local function size() return W, H end

-- parts -----------------------------------------------------------------------------------------------------------------------
local X, Y = 0, 0
local stops, acts, turns = {}, {}, {}           -- the fields in the order of Tab; what Space and the arrows do with each
local function stop(id, act, turn) stops[#stops + 1] = id; acts[id] = act; turns[id] = turn end
local function x_(v) return X + px(v) end
local function y_(v) return Y + px(v) end
local function ring(id, x, y, w, h, R) if focus == id then local d = max(2, px(2)); U.box(x - d, y - d, w + 2 * d, h + 2 * d, R + d, C.nt_ring) end end
local function lighter(c, v) return {min(255, c[1] + v), min(255, c[2] + v), min(255, c[3] + v)} end
local function face(c, a) return a.held and a.over and lighter(c, -10) or a.over and lighter(c, 9) or c end
local function hit(id, live, x, y, w, h, tip) local a = U.hit(id, x, y, w, h, tip); return live and a or {} end          -- a grey field still has its help text
local function label(text, y) U.text(text, x_(0), y, px(LEFT - 8), px(24), 12, C.nt_text, "r") end
local function set(k, v) if o[k] ~= v then o[k] = v; U.dirty = true end end
local function button(id, text, x, y, w, c, ink, live, act)
  local h = px(24); if live then stop(id, act) end
  ring(id, x, y, w, h, px(6)); local a = hit(id, live, x, y, w, h)
  U.box(x, y, w, h, px(6), face(c, a)); U.text(text, x, y, w, h, 12, ink, "c"); if a.click then act() end
end
local function popup(k, y, list, tip)
  local x, w, h, R, live = x_(LEFT), px(W - LEFT - EDGE), px(24), px(DARK and 12 or 6), not e.no[k]
  local text, at = "", 1; for i, q in ipairs(list) do if q[1] == e[k] then text, at = q[2], i end end
  local function open() local m = {}; for i, q in ipairs(list) do m[i] = {q[2], function() set(k, q[1]) end, on = i == at} end U.menu(m, x, y + h) end
  if live then stop(k, open, open) end
  ring(k, x, y, w, h, R); local a = hit(k, live, x, y, w, h, tip)
  U.box(x, y, w, h, R, live and face(C.nt_popup, a) or C.nt_button); U.text(text, x + px(12), y, w - px(40), h, 12, live and C.nt_text or C.nt_off)
  local q = U.size("updown"); U.icon("updown", x + w - px(11) - q, y, q, h, live and .95 or .4)
  if a.press then M.held = nil; open() end
end
local function radios(k, y, list, off, tips)    -- off: {[value] = true} for those that cannot be chosen
  local x, b, h = x_(LEFT), px(14), px(24); local by = y + (h - b) // 2
  local function turn(d) local at = 1; for i, q in ipairs(list) do if q[1] == e[k] then at = i end end
    local n = max(1, min(#list, at + d)); if not off[list[n][1]] then set(k, list[n][1]) end end
  local live = false; for _, q in ipairs(list) do if not off[q[1]] and q[1] ~= e[k] then live = true end end
  if live then stop(k, function() local at = 1; for i, q in ipairs(list) do if q[1] == e[k] then at = i end end
    for i = 1, #list do local q = list[(at + i - 1) % #list + 1]; if not off[q[1]] then set(k, q[1]) return end end end, turn) end
  for _, q in ipairs(list) do local on, can = e[k] == q[1], not off[q[1]]; local text = q[2]; local w = b + px(7) + U.width(text, 12)
    if on then ring(k, x, by, b, b, b // 2) end
    local a = hit(k .. "_" .. q[1], can, x, y, w, h, tips and tips[q[1]])
    U.box(x, by, b, b, b // 2, not can and C.nt_button or face(on and C.nt_accent or C.nt_check, a))
    if on then local d = px(6); d = d + (b - d) % 2; U.box(x + (b - d) // 2, by + (b - d) // 2, d, d, d // 2, can and WHITE or C.nt_off) end
    U.text(text, x + b + px(7), y, w, h, 12, can and C.nt_text or C.nt_off)
    if a.click then set(k, q[1]) end
    x = x + w + px(18)
  end
end
local function check(q, y)
  local k, b, h = q[1], px(14), px(20); local x, w, by, live = x_(LEFT), b + px(7) + U.width(q[2], 12), y + (h - b) // 2, not e.no[q[1]]
  local function flip() set(k, not e[k]) end
  if live then stop(k, flip) end
  ring(k, x, by, b, b, px(4)); local a = hit(k, live, x, y, w, h, not live and q[4] or q[3])
  U.box(x, by, b, b, px(4), not live and C.nt_button or face(e[k] and C.nt_accent or C.nt_check, a)); if e[k] then U.icon("nt_tick", x, by, b, b, live and 1 or .35) end
  U.text(q[2], x + b + px(7), y, w, h, 12, live and C.nt_text or C.nt_off); if a.click then flip() end
end

-- actions ------------------------------------------------------------------------------------------------------------------------
local function ok()
  if not s then return end
  U.finish(true); U.say(); local want, called = {}, name; for k, v in pairs(o) do want[k] = v end
  U.away(function() local fine, fault = B.go(want, called); if not fine then return fault end B.write(want); if #B.lost > 0 then B.core.tell("The new track has no send to " .. table.concat(B.lost, ", ")) end end)
end
local function restore() o = B.normal(); own = false; if s then name = B.name(s) end; if U.edit then U.edit = nil end; U.dirty = true end
local function walk(d)
  U.finish(true); local at = 1; for i, q in ipairs(stops) do if q == focus then at = i end end
  focus = stops[(at - 1 + d) % #stops + 1]; U.dirty = true
end
local key
local function type_name(all)                  -- the line for the name, open as long as it has the keyboard
  U.type("name", name, function(t) name = t end, function(t) name, own = t, true end)
  U.edit.all = all and name ~= ""; U.edit.keys = function(c) if c == K.enter or c == K.escape or c == 9 then return key(c) end end
end
function key(c)
  if c == K.escape or U.own_key(c, "BOUNCE_REGIONS") then if U.said() and c == K.escape then U.say() else U.close() end
  elseif c == K.enter then ok()
  elseif c == 9 then walk(floor(gfx.mouse_cap) & 8 ~= 0 and -1 or 1)
  elseif c == 32 then if acts[focus] then acts[focus]() end
  elseif turns[focus] then if c == K.left or c == K.up then turns[focus](-1) elseif c == K.right or c == K.down then turns[focus](1) end end
  return true
end

-- the window -----------------------------------------------------------------------------------------------------------------------
local function draw()
  X, Y = max(0, (U.w - px(W)) // 2), max(0, (U.h - px(H)) // 2); stops, acts, turns = {}, {}, {}
  if s then e = B.fit(o, s) else e = {no = {}}; for k, v in pairs(o) do e[k] = v end end
  local no = e.no
  U.rect(0, 0, U.w, U.h, C.nt_back); U.bold("Bounce Regions in Place", X, y_(4), px(W), px(30), 13, C.nt_text, "c")
  if U.said() then U.note_hit(y_(ROW.foot - 6)) end          -- a message lies over the fields: it gets the mouse first
  local x, y, w, h = x_(LEFT), y_(ROW.name), px(W - LEFT - EDGE), px(24)
  label("Name:", y); stop("name", function() end); ring("name", x, y, w, h, px(6)); if focus ~= "name" then U.box(x - 1, y - 1, w + 2, h + 2, px(6) + 1, C.nt_check) end
  U.box(x, y, w, h, px(6), C.nt_field); local a = U.hit("name", x, y, w, h)
  if a.press and not U.edit then focus = "name"; type_name(a.double) elseif a.double and U.edit then U.edit.all = name ~= "" end
  if not U.typing("name", x + px(8), y, w - px(16), h, 12, C.nt_text) then U.text(name, x + px(8), y, w - px(16), h, 12, C.nt_text) end
  local t = s and B.target(#s.tracks == 1 and s.tracks[1] or nil); local into = t and "The files go to the selected track (" .. select(2, r.GetTrackName(t)) .. "), through its fader and effects once more. Bounced regions on it are replaced" or "The files go to the track that is selected"
  y = y_(ROW.dest); label("Destination:", y); radios("dest", y, DEST, {sel = no.sel}, {new = "A new audio track below the selected one", sel = no.sel and "No track is selected that could play an audio file. One with an instrument cannot" or into})
  y = y_(ROW.files); label("Destination File:", y); popup("files", y, FILES, no.files and "There is only one region" or nil)
  y = y_(ROW.source); label("Source:", y); radios("source", y, SOURCE, no.source and {leave = true, mute = true, delete = true} or {}, no.source and {leave = "The new region takes the place of the old one", mute = "The new region takes the place of the old one", delete = "The new region takes the place of the old one"} or {leave = "The old regions stay as they are", mute = "The old regions are muted", delete = "The old regions are deleted. Undo brings them back"})
  for i, q in ipairs(CHECKS) do check(q, y_(ROW.checks + (i - 1) * 20)) end
  y = y_(ROW.normalize); label("Normalize:", y); popup("normalize", y, LEVEL, "Overload Protection Only: softer only when it would be too loud. On: always as loud as possible")
  if not s then U.text(why, X, y_(ROW.foot - 24), px(W), px(18), 12, C.nt_warn, "c") end          -- the selection went away while the window was open
  y = y_(ROW.foot); local bw, right = px(76), x_(W - EDGE)
  button("restore", "Restore Defaults", x_(EDGE), y, px(124), C.nt_button, C.nt_text, true, restore)
  button("cancel", "Cancel", right - 2 * bw - px(8), y, bw, C.nt_button, C.nt_text, true, U.close)
  button("ok", "OK", right - bw, y, bw, s and C.nt_accent or C.nt_button, s and WHITE or C.nt_off, s ~= nil, ok)
  U.note_draw()
  local d = max(1, px(1)); for _, q in ipairs {{0, 0, U.w, d}, {0, U.h - d, U.w, d}, {0, 0, d, U.h}, {U.w - d, 0, d, U.h}} do U.rect(q[1], q[2], q[3], q[4], C.nt_tile_edge) end
  if not acts[focus] then focus = "name" end   -- the field with the ring has gone
end
local typed = false                            -- the first time the whole name is marked: the next letter replaces it
local function step() if focus == "name" and not U.edit and (U.focused or not typed) then type_name(not typed or not own); typed = true end end
local function signature()                     -- the window follows the selection
  local n = r.CountSelectedMediaItems(0); local q = {tostring(r.EnumProjects(-1)), r.GetProjectStateChangeCount(0), n, tostring(r.GetSelectedTrack(0, 0)), tostring(r.GetSelectedMediaItem(0, 0)), tostring(r.GetSelectedMediaItem(0, max(0, n - 1)))}
  for i = 0, r.CountTracks(0) - 1 do local _, z = r.GetSetMediaTrackInfo_String(r.GetTrack(0, i), "P_RAZOREDITS", "", false); if z ~= "" then q[#q + 1] = i .. z end end
  return table.concat(q, "|")
end
local seen
local function follow()
  local now = signature(); if now ~= seen then seen = now; s, why = B.look()
    if s and not own then local n = B.name(s); if n ~= name then name = n; U.edit = nil end end end
  return now
end
U.run {name = "bounce", title = "Bounce Regions in Place", command = "BOUNCE_REGIONS", dialog = true, size = size, draw = draw, signature = follow, key = key, step = step}
