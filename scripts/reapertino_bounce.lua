-- What Bounce Regions in Place does, without the window: what is selected, what is remembered, the audio file, and what happens to the regions. The window is
-- reapertino_panel_bounce.lua. The options and their meaning are those of Logic (User Guide, "Bounce regions in place").
--
-- How the sound is made: every track with selected regions gets a send, behind its fader, to a track that exists for this moment only, and REAPER renders that one as a stem.
-- So the output with its volume and effects is not in the file, nor are the stacks around the track: the new track goes through them again. All that has to be different while
-- REAPER renders is written down in a journal and taken back from it, also after an error.
--
-- The regions are touched at the very end, when all files are there, as long as they have to be and with sound in them. REAPER leaves a file that is too short when somebody presses
-- Cancel, and may offer to keep it. A file gets a name that no file has, so REAPER never asks and an older bounce stays as it is. When something goes wrong, our files go, the project
-- is as before and there is no undo step.
-- Not to be used here: RENDER_STATS. To read it opens a window when the statistics are switched off. And RENDER_SETTINGS = 2 renders the output as well, stems alone are 3.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local L = dofile(HERE .. "reapertino_core.lua")
local floor, max, min = math.floor, math.max, math.min
local B = {core = L}
local EXT, KEY = "ReaPertino", "bounce_regions"
local TINY = 1e-6
local TAILS, REST = {5, 30}, 2                 -- seconds behind the end: usually 5 are enough. When the last 2 of them are not silent, once more with 30
local QUIET = 3e-5                             -- -90 dB: no signal any more

-- choices -----------------------------------------------------------------------------------------------------------------------
-- dest: "new" or "sel" (the selected track). files: "one", "track", "region". source: "leave", "mute", "delete". normalize: "off", "over" (only when it is too loud), "on"
local NORMAL = {dest = "new", files = "one", source = "mute", outs = true, bypass = false, tail = true, tail_region = false, automation = true, normalize = "over"}
local ALLOWED = {dest = {new = 1, sel = 1}, files = {one = 1, track = 1, region = 1}, source = {leave = 1, mute = 1, delete = 1}, normalize = {off = 1, over = 1, on = 1}}
function B.normal() local o = {}; for k, v in pairs(NORMAL) do o[k] = v end return o end
function B.read()
  local o = B.normal()
  for k, v in r.GetExtState(EXT, KEY):gmatch("([%w_]+)=([%w_]*)") do
    if type(NORMAL[k]) == "boolean" then o[k] = v == "1" elseif ALLOWED[k] and ALLOWED[k][v] then o[k] = v end
  end
  return o
end
function B.write(o)
  local s = {}; for k, n in pairs(NORMAL) do local v = o[k]; if v ~= n then s[#s + 1] = k .. "=" .. (type(v) == "boolean" and (v and "1" or "0") or v) end end
  table.sort(s); r.SetExtState(EXT, KEY, table.concat(s, ";"), true)
end

-- what is selected ----------------------------------------------------------------------------------------------------------------
local function get(t, k) return r.GetMediaTrackInfo_Value(t, k) end
local function item(it, k) return r.GetMediaItemInfo_Value(it, k) end
local function number(t) return floor(get(t, "IP_TRACKNUMBER")) end
local function areas(t)                        -- the marquee on this track, without the parts on automation
  local o, _, s = {}, r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS_EXT", "", false)
  for a, b, rest in s:gmatch('([%d%.]+) ([%d%.]+) ""([^,]*)') do
    local top, low = rest:match("([%d%.]+) ([%d%.]+)"); a, b = tonumber(a), tonumber(b); if b - a > TINY then o[#o + 1] = {a = a, b = b, top = tonumber(top) or 0, low = tonumber(low) or 1} end
  end
  table.sort(o, function(x, y) return x.a < y.a end); return o
end
-- {tracks = {{t = track, pieces = {{it, a, b}, ...}}, ...}, a, b, n, first (piece)}, or nil and why. A marquee comes before selected regions, as everywhere. Locked and muted regions, and
-- those in a take folder that do not play, are not taken
function B.look()
  local o, marked, seen, locked, silent = {tracks = {}, n = 0}, false, false, false, false
  local function take(e, it, a, b)
    seen = true
    if floor(item(it, "C_LOCK")) & 1 == 1 then locked = true return end
    if item(it, "B_MUTE") > 0 or get(e.t, "I_FREEMODE") == 2 and item(it, "C_LANEPLAYS") <= 0 then silent = true return end
    local p = {it = it, a = a, b = b}; e.pieces[#e.pieces + 1] = p; o.n = o.n + 1
    if not o.first or a < o.first.a - TINY then o.first = p end
  end
  local list = {}
  for i = 0, r.CountTracks(0) - 1 do local t = r.GetTrack(0, i); local z = areas(t); list[i + 1] = {t = t, pieces = {}, areas = z}; if #z > 0 then marked = true end end
  for _, e in ipairs(list) do
    if not marked or #e.areas > 0 then
      for k = 0, r.CountTrackMediaItems(e.t) - 1 do local it = r.GetTrackMediaItem(e.t, k)
        if r.GetActiveTake(it) then
          local a = item(it, "D_POSITION"); local b = a + item(it, "D_LENGTH")
          if not marked then if r.IsMediaItemSelected(it) and b - a > TINY then take(e, it, a, b) end
          else
            local y, h = item(it, "F_FREEMODE_Y"), item(it, "F_FREEMODE_H"); if get(e.t, "I_FREEMODE") == 0 or h <= 0 then y, h = 0, 1 end
            for _, z in ipairs(e.areas) do
              if min(b, z.b) - max(a, z.a) > TINY and y < z.low - 1e-3 and y + h > z.top + 1e-3 then take(e, it, max(a, z.a), min(b, z.b)) end
            end
          end
        end
      end
    end
    if #e.pieces > 0 then table.sort(e.pieces, function(x, y) return x.a < y.a end); o.tracks[#o.tracks + 1] = e end
  end
  if o.n == 0 then return nil, not seen and (marked and "There is no region in the marquee" or "Select a region first") or locked and "The region is locked" or silent and "The region is muted" end
  for _, e in ipairs(o.tracks) do
    for _, p in ipairs(marked and e.areas or e.pieces) do o.a = min(o.a or p.a, p.a); o.b = max(o.b or p.b, p.b) end          -- with a marquee all of it, also where it is empty
  end
  return o
end
local SOUND = {wav = 1, wave = 1, aif = 1, aiff = 1, aifc = 1, flac = 1, mp3 = 1, ogg = 1, opus = 1, m4a = 1, caf = 1, wv = 1, w64 = 1, rf64 = 1, mid = 1, midi = 1}
function B.name(o)                             -- as Logic: the name of the first region with _bip behind it
  local s = r.GetTakeName(r.GetActiveTake(o.first.it)) or ""; local a, e = s:match("^(.+)%.(%w+)$"); if e and SOUND[e:lower()] then s = a end
  if not s:find("%S") then s = select(2, r.GetTrackName(r.GetMediaItem_Track(o.first.it))) end
  return s:gsub("%c", " ") .. "_bip"
end

-- the instrument of a track: does this plug-in play notes? A container does when something in it does
local function plays(t, fx)
  local _, kind = r.TrackFX_GetNamedConfigParm(t, fx, "fx_type"); if kind:find("i$") then return true end
  if kind ~= "Container" then return false end
  local _, n = r.TrackFX_GetNamedConfigParm(t, fx, "container_count")
  for i = 0, (tonumber(n) or 0) - 1 do local ok, id = r.TrackFX_GetNamedConfigParm(t, fx, "container_item." .. i); if ok and tonumber(id) and plays(t, floor(tonumber(id))) then return true end end
  return false
end
local function instrument(t)                   -- the last one, counted from 0; -1: there is none. What stands before it are MIDI effects
  local n = r.TrackFX_GetInstrument(t); for i = n + 1, r.TrackFX_GetCount(t) - 1 do if plays(t, i) then n = i end end return n
end
local function send(t, kind, i, k) return r.GetTrackSendInfo_Value(t, kind, i, k) end
local function further(ch) ch = floor(ch); return ch >= 0 and ch & 1023 >= 2 end          -- not the first two channels
-- the tracks that get the other outputs of its instrument. true behind it: the first two channels have a track of their own as well, nothing goes from the instrument to the output itself
local function outputs(t)
  local o, first = {}, {}; if instrument(t) < 0 then return o, false end
  for i = 0, r.GetTrackNumSends(t, 0) - 1 do local ch = send(t, 0, i, "I_SRCCHAN")
    if ch >= 0 and not further(send(t, 0, i, "I_DSTCHAN")) and send(t, 0, i, "B_MUTE") == 0 then local l = further(ch) and o or first; l[#l + 1] = send(t, 0, i, "P_DESTTRACK") end
  end
  local all = #o > 0 and #first > 0 and get(t, "B_MAINSEND") == 0
  if all then for _, d in ipairs(first) do o[#o + 1] = d end end
  return o, all
end
local function has(l, v) for _, x in ipairs(l) do if x == v then return true end end return false end
-- where the files can go when the selected track is the destination: the track of the regions when that one is selected itself, else the first selected one. An instrument would not
-- let audio through, so such a track is none, as in Logic
local function fits(t) return t and instrument(t) < 0 end
function B.target(e) if e and r.IsTrackSelected(e.t) then return fits(e.t) and e.t or nil end local t = r.GetSelectedTrack(0, 0); return fits(t) and t or nil end
-- what of the choices is possible with this selection: a copy with the values that count, and .no = {[choice] = true} for the fields that cannot be changed
function B.fit(o, s)
  local e, no = {}, {}; for k, v in pairs(o) do e[k] = v end; e.no = no
  if s.n == 1 then e.files = "one"; no.files = true end
  local groups = {}; if e.files ~= "one" then groups = s.tracks elseif #s.tracks == 1 then groups = {s.tracks[1]} else groups = {false} end
  for _, g in ipairs(groups) do if not B.target(g or nil) then no.sel = true end end
  if no.sel then e.dest = "new" end
  if e.dest == "sel" then                      -- what lies on the destination is always replaced
    local all = true; for i, x in ipairs(s.tracks) do if B.target(groups[1] and groups[i] or nil) ~= x.t then all = false end end
    if all then e.source = "delete"; no.source = true end
  end
  local any = false; for _, x in ipairs(s.tracks) do if #outputs(x.t) > 0 then any = true end end
  if not any then e.outs = false; no.outs = true end
  if not e.tail then e.tail_region = false; no.tail_region = true end
  if e.files == "one" and #s.tracks > 1 or e.outs then e.automation = true; no.automation = true end          -- one track cannot have the faders of several
  return e
end

-- the journal: what is different for a moment ---------------------------------------------------------------------------------------
local Journal = {}; Journal.__index = Journal
function Journal:add(fn) self[#self + 1] = fn end
function Journal:track(t, k, v) local old = get(t, k); if old ~= v then self:add(function() r.SetMediaTrackInfo_Value(t, k, old) end); r.SetMediaTrackInfo_Value(t, k, v) end end
function Journal:send(t, kind, i, k, v) local old = send(t, kind, i, k); if old ~= v then self:add(function() r.SetTrackSendInfo_Value(t, kind, i, k, old) end); r.SetTrackSendInfo_Value(t, kind, i, k, v) end end
function Journal:hush(it)                      -- a region that is not bounced. To set the mute button takes away the solo of a region, which comes back too
  local solo, was = item(it, "C_MUTE_SOLO"), item(it, "B_MUTE_ACTUAL"); if was > 0 and solo >= 0 then return end
  self:add(function() r.SetMediaItemInfo_Value(it, "B_MUTE_ACTUAL", was); if solo ~= 0 then r.SetMediaItemInfo_Value(it, "C_MUTE_SOLO", solo) end end)
  r.SetMediaItemInfo_Value(it, "B_MUTE", 1)
end
function Journal:project(k, v) local old = r.GetSetProjectInfo(0, k, 0, false); if old ~= v then self:add(function() r.GetSetProjectInfo(0, k, old, true) end); r.GetSetProjectInfo(0, k, v, true) end end
function Journal:text(k, v) local _, old = r.GetSetProjectInfo_String(0, k, "", false); if old ~= v then self:add(function() r.GetSetProjectInfo_String(0, k, old, true) end); r.GetSetProjectInfo_String(0, k, v, true) end end
function Journal:back() local bad; for i = #self, 1, -1 do local ok, e = pcall(self[i]); self[i] = nil; if not ok then bad = bad or e end end if bad then error(bad, 0) end end
local function journal() return setmetatable({}, Journal) end

-- the file --------------------------------------------------------------------------------------------------------------------------
local SEP = package.config:sub(1, 1)
local function file_name(s)                    -- what every system takes, and no $ of REAPER's wildcards
  s = s:gsub('[%c/\\:*?"<>|$]', "_"):gsub("^[%s%.]+", ""):gsub("[%s%.]+$", "")
  while #s > 120 do s = s:sub(1, (utf8.offset(s, -1) or #s) - 1) end
  s = s:gsub("%s+$", ""); local dos = s:upper():match("^[^.]*"); if s == "" or dos:find("^COM%d$") or dos:find("^LPT%d$") or ({CON = 1, PRN = 1, AUX = 1, NUL = 1})[dos] then s = "Bounce" .. (s ~= "" and " " .. s or "") end
  return s
end
local function free(dir, name)                 -- a name that no file has: "Vocal_bip", "Vocal_bip_2" ...
  local s, n = name, 1; while r.file_exists(dir .. SEP .. s .. ".wav") do n = n + 1; s = name .. "_" .. n end return s
end
local function folder() local p = r.GetProjectPathEx(0, ""); r.RecursiveCreateDirectory(p, 0); return (p:gsub("[/\\]+$", "")) end
local function peak(src, a, b) local x = r.CalculateNormalization(src, 2, 1, a, b); return x == 1 and 0 or 10 ^ .05 / x end          -- 1 dB as the target: the answer 1 can only mean that there is nothing
local function last_sound(src, len)            -- where the signal ends
  local e = len
  for _, step in ipairs {.5, .05} do while e > 0 and peak(src, max(0, e - step), e) < QUIET do e = e - step end end
  return max(0, e)
end
-- the first seconds of a WAV file as a file of their own. false: it is not one of the simple kind, then the long one is good enough
local function shorten(from, to, seconds)
  local f = io.open(from, "rb"); if not f then return false end
  local out
  local ok = pcall(function()
    local head = f:read(12); assert(head and #head == 12 and head:sub(1, 4) == "RIFF" and head:sub(9) == "WAVE")
    local parts, size, align, rate = {}, 4, nil, nil
    while true do
      local h = f:read(8); assert(h and #h == 8); local id, n = h:sub(1, 4), string.unpack("<I4", h, 5)
      if id == "data" then
        local want = floor(seconds * rate + .5) * align; assert(want > 0 and want < n and n < 0xFFFFFF00)
        out = assert(io.open(to, "wb")); local pad = want & 1
        assert(out:write("RIFF", string.pack("<I4", size + 8 + want + pad), "WAVE", table.concat(parts), "data", string.pack("<I4", want)))
        while want > 0 do local s = f:read(min(want, 1 << 20)); assert(s and #s > 0); assert(out:write(s)); want = want - #s end
        if pad == 1 then assert(out:write("\0")) end
        assert(out:close()); return
      end
      assert(n < 1 << 24); local body = f:read(n + (n & 1)); assert(body and #body == n + (n & 1))
      if id == "fmt " then rate, align = string.unpack("<I4", body, 5), string.unpack("<I2", body, 13); assert(rate > 0 and align > 0) end
      parts[#parts + 1] = h .. body; size = size + 8 + #body
    end
  end)
  f:close(); if not ok and out then pcall(out.close, out); os.remove(to) end
  return ok
end
local STOPPED, UNABLE = "The bounce was stopped.", "The regions could not be bounced."
-- one file from a to b. Returns {path, len (what has sound), whole (is there a tail behind b)}, or nil and why. All that is left behind then is in "made"
local function rate_of() return r.GetSetProjectInfo(0, "PROJECT_SRATE_USE", 0, false) > 0 and r.GetSetProjectInfo(0, "PROJECT_SRATE", 0, false) or tonumber((select(2, r.GetAudioDeviceInfo("SRATE", "")))) or 44100 end
local function render(j, dir, name, a, b, o, made)
  -- the bounds of a render are cut to whole milliseconds, those of the time selection are exact. A region that begins between two samples
  -- is heard from the second one on: there the file begins, and "front" (0 or less) is what lies between
  local rate = rate_of(); local function sample(t) return math.ceil(t * rate - 1e-3) / rate end
  local start, stop = sample(a), sample(b); local front, long = min(0, a - start), stop - start
  local x, y = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false); local u, v = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  j:add(function() r.GetSet_LoopTimeRange2(0, true, false, x, y, false); r.GetSet_LoopTimeRange2(0, true, true, u, v, false) end); r.GetSet_LoopTimeRange2(0, true, false, start, stop, false)
  for k, v in pairs {RENDER_SRATE = 0, RENDER_CHANNELS = 2, RENDER_ADDTOPROJ = 0, RENDER_BOUNDSFLAG = 2, RENDER_DITHER = 0, RENDER_NORMALIZE_TARGET = 1,
    RENDER_NORMALIZE = ({off = 0, over = 1 | 4 | 256, on = 1 | 4})[o.normalize], RENDER_SETTINGS = 3 | floor(r.GetSetProjectInfo(0, "RENDER_SETTINGS", 0, false)) & 16 << 16} do j:project(k, v) end          -- the last bit: time for plug-ins to load their samples
  j:text("RENDER_FILE", dir); j:text("RENDER_FORMAT", "ZXZhdxgAAQ=="); j:text("RENDER_FORMAT2", "")          -- WAV with 24 bits, as Logic
  for i, tail in ipairs(o.tail and TAILS or {0}) do
    local final = free(dir, name); local raw = tail > 0 and free(dir, name .. " with tail") or final; local path = dir .. SEP .. raw .. ".wav"
    j:project("RENDER_TAILFLAG", tail > 0 and 4 or 0); j:project("RENDER_TAILMS", tail * 1000); j:text("RENDER_PATTERN", raw)
    made[#made + 1] = path
    local extra = {}; for _, x in ipairs {raw .. ".wav.RPP", raw .. ".render_stats.html"} do x = dir .. SEP .. x; if not r.file_exists(x) then extra[#extra + 1] = x end end          -- preferences of REAPER: a copy of the project and a report beside each file
    r.Main_OnCommand(42230, 0)                 -- renders with these settings and closes its window
    for _, x in ipairs(extra) do if r.file_exists(x) then os.remove(x) end end
    if not r.file_exists(path) then return nil, STOPPED end
    local src = r.PCM_Source_CreateFromFile(path); local len = src and r.GetMediaSourceLength(src) or 0
    local whole = math.abs(len - long - tail) < .001; local e = whole and last_sound(src, len) or 0; if src then r.PCM_Source_Destroy(src) end
    if not whole then return nil, len < long + tail and STOPPED or "The file has another length than the regions." end
    if tail == 0 or i == #TAILS or e < len - REST then
      if tail == 0 then return {path = path, len = long, sound = e > 0, front = front} end
      local want, to = max(long, min(len, e + .05)), dir .. SEP .. final .. ".wav"          -- the silence at the end goes
      made[#made + 1] = to
      if want < len and shorten(path, to, want) then os.remove(path); path = to
      elseif os.rename(path, to) then path = to end
      return {path = path, len = want, front = front, sound = e > 0, more = e > long + .001}
    end
    os.remove(path)
  end
end

-- the tracks while REAPER renders -----------------------------------------------------------------------------------------------------
local function without_effects(j, t)           -- the instrument and what stands before it stay
  for i = instrument(t) + 1, r.TrackFX_GetCount(t) - 1 do
    local p = r.TrackFX_GetParamFromIdent(t, i, ":bypass"); local e = p >= 0 and r.GetFXEnvelope(t, i, p, false)          -- automation would switch it on again
    if e and select(2, r.GetSetEnvelopeInfo_String(e, "ACTIVE", "", false)) == "1" then r.GetSetEnvelopeInfo_String(e, "ACTIVE", "0", true); j:add(function() r.GetSetEnvelopeInfo_String(e, "ACTIVE", "1", true) end) end
    if r.TrackFX_GetEnabled(t, i) then assert(p >= 0); r.TrackFX_SetParam(t, i, p, 1); j:add(function() r.TrackFX_SetParam(t, i, p, 0) end) end          -- not TrackFX_SetEnabled: that is a step of its own in the history, with the regions as they are now
  end
end
-- pass: {tracks = {{t =, pieces =}, ...}, a, b, post (behind the fader)}. Everything but the pieces falls silent on the way to our track
local function prepare(j, pass, o)
  local all = {}; for i = 0, r.CountTracks(0) - 1 do all[i + 1] = r.GetTrack(0, i) end
  local from, take, playing, only = {}, {}, {}, {}          -- the tracks with the regions; those and their further outputs; the regions; instruments that are heard through their outputs only
  for _, e in ipairs(pass.tracks) do from[e.t] = true; take[e.t] = true; for _, p in ipairs(e.pieces) do playing[p.it] = true end end
  if o.outs then for _, e in ipairs(pass.tracks) do local l, all = outputs(e.t); only[e.t] = all or nil; for _, d in ipairs(l) do take[d] = true end end end
  if o.bypass then for _, e in ipairs(pass.tracks) do without_effects(j, e.t) end end
  for _, t in ipairs(all) do
    j:track(t, "I_SOLO", 0)
    local p = r.GetParentTrack(t); if p and take[p] and get(t, "C_MAINSEND_OFFS") < 2 then j:track(t, "B_MAINSEND", 0) end          -- a stack with regions of its own: without what is in it
  end
  if pass.delay then for t in pairs(from) do j:track(t, "I_PLAY_OFFSET_FLAG", floor(get(t, "I_PLAY_OFFSET_FLAG")) | 1) end end          -- the new track gets it
  for t in pairs(from) do local p = t; while p do j:track(p, "B_MUTE", 0); p = r.GetParentTrack(p) end end
  for t in pairs(take) do
    for i = 0, r.CountTrackMediaItems(t) - 1 do local it = r.GetTrackMediaItem(t, i)
      if not playing[it] and item(it, "D_POSITION") < pass.b + TAILS[#TAILS] and item(it, "D_POSITION") + item(it, "D_LENGTH") > pass.a then j:hush(it) end end
    for i = 0, r.GetTrackNumSends(t, -1) - 1 do -- what other tracks send here is not ours. A side chain stays (channel 3 and up): the compressor hears the same as before
      local ours = o.outs and from[send(t, -1, i, "P_SRCTRACK")] and (only[send(t, -1, i, "P_SRCTRACK")] or further(send(t, -1, i, "I_SRCCHAN")))
      if not ours and not (send(t, -1, i, "I_SRCCHAN") >= 0 and further(send(t, -1, i, "I_DSTCHAN"))) then j:send(t, -1, i, "B_MUTE", 1) end
    end
  end
  local sel = {}; for i, t in ipairs(all) do sel[i] = r.IsTrackSelected(t) end; local master = r.IsTrackSelected(r.GetMasterTrack(0))
  j:add(function() for i, t in ipairs(all) do r.SetTrackSelected(t, sel[i]) end; r.SetTrackSelected(r.GetMasterTrack(0), master) end)
  r.InsertTrackAtIndex(0, false); local bus = r.GetTrack(0, 0);          -- on top: at the end it would be inside a stack that nobody has closed
  j:add(function() r.DeleteTrack(bus) end)
  r.SetMediaTrackInfo_Value(bus, "B_MAINSEND", 0); r.SetMediaTrackInfo_Value(bus, "D_PANLAW", 1)          -- without the pan law of the project: it is in the signal already, and the new track has one
  for t in pairs(take) do if not only[t] then
    local i = r.CreateTrackSend(t, bus); assert(i >= 0)
    for k, v in pairs {I_SENDMODE = (pass.post or not from[t]) and 0 or 3, D_VOL = 1, D_PAN = 0, D_PANLAW = 1, B_MUTE = 0, B_PHASE = 0, B_MONO = 0, I_SRCCHAN = 0, I_DSTCHAN = 0, I_MIDIFLAGS = 31, I_AUTOMODE = -1} do r.SetTrackSendInfo_Value(t, 0, i, k, v) end
  end end
  r.SetTrackSelected(r.GetMasterTrack(0), false); r.SetOnlyTrackSelected(bus)
end

-- the regions at the edges of a marquee ---------------------------------------------------------------------------------------------------
-- cut there before REAPER renders: what lies beside the marquee must not sound in the tail. No fades at the cuts, the bounce goes on with the next sample. The way back is the text of
-- the region from before
local function cut(e)                           -- e.cuts takes it back, for this track
  local j = journal(); e.cuts = j
  local by, order = {}, {}; for _, p in ipairs(e.pieces) do if not by[p.it] then by[p.it] = {}; order[#order + 1] = p.it end; table.insert(by[p.it], p) end
  for _, it in ipairs(order) do
    local _, text = r.GetItemStateChunk(it, "", false); local rest, more = it, {}; local sel = r.IsMediaItemSelected(it)
    local function split(at)
      local right = r.SplitMediaItem(rest, at); if not right then return end
      r.SetMediaItemInfo_Value(rest, "D_LENGTH", at - item(rest, "D_POSITION"))          -- a preference of REAPER lets the halves overlap
      if #more == 0 then j:add(function() for _, x in ipairs(more) do r.DeleteTrackMediaItem(e.t, x) end; r.SetItemStateChunk(it, text, false); r.SetMediaItemSelected(it, sel) end) end
      for _, k in ipairs {"D_FADEOUTLEN", "D_FADEOUTLEN_AUTO"} do r.SetMediaItemInfo_Value(rest, k, 0) end; for _, k in ipairs {"D_FADEINLEN", "D_FADEINLEN_AUTO"} do r.SetMediaItemInfo_Value(right, k, 0) end
      more[#more + 1] = right; return right
    end
    for _, p in ipairs(by[it]) do
      if p.a > item(rest, "D_POSITION") + TINY then rest = assert(split(p.a), "split") end
      p.it = rest
      if p.b < item(rest, "D_POSITION") + item(rest, "D_LENGTH") - TINY then rest = assert(split(p.b), "split") end
    end
  end
end

-- the new track ------------------------------------------------------------------------------------------------------------------------------
local function inside(t, stack) t = r.GetParentTrack(t); while t do if t == stack then return true end t = r.GetParentTrack(t) end return false end
-- below the last one of these tracks, in the same stack, so that it is heard the same way. Below all of it when that one is a stack itself; with tracks out of several stacks: below those
local function insert(list)
  local last = list[#list].t
  while r.GetParentTrack(last) do
    local p, all = r.GetParentTrack(last), true; for _, e in ipairs(list) do if not inside(e.t, p) then all = false end end
    if all then break end; last = p
  end
  local e, more = last, max(0, -get(last, "I_FOLDERDEPTH")); if get(last, "I_FOLDERDEPTH") == 1 then e, more = L.stack_end(last) end
  local n = number(e); r.InsertTrackAtIndex(n, false); local t = r.GetTrack(0, n)
  if more > 0 then r.SetMediaTrackInfo_Value(e, "I_FOLDERDEPTH", get(e, "I_FOLDERDEPTH") + more); r.SetMediaTrackInfo_Value(t, "I_FOLDERDEPTH", -more) end          -- it is the last one of the stacks around it now
  L.dress_track(t, false); return t
end
local function near(a, b) return math.abs(a - b) < 1e-6 end
local LIKE = {"D_VOL", "D_PAN", "D_PANLAW", "B_MUTE", "B_PHASE", "B_MONO", "I_SENDMODE", "I_AUTOMODE", "I_SRCCHAN", "I_DSTCHAN"}
-- the output and the sends of the old track: a reverb, a bus, a side chain. With several tracks those that all of them have in the same way
local LINES = {"<VOLENV", "<PANENV", "<MUTEENV"}
local function line(t, kind, i, k)             -- the automation of a send as text, "" when there is none; and the envelope
  local e = send(t, kind, i, "P_ENV:" .. k); if type(e) ~= "userdata" then return "" end
  if select(2, r.GetSetEnvelopeInfo_String(e, "ACTIVE", "", false)) ~= "1" then return "", e end
  local _, s = r.GetEnvelopeStateChunk(e, "", false); return s:gsub("EGUID {[^}]*}\r?\n", ""), e
end
local function wire(t, list, o)
  local post, first, main, heard, kept = o.automation, list[1].t, 0, {}, {}; for _, e in ipairs(list) do if get(e.t, "B_MAINSEND") > 0 then main = 1 end end
  if o.outs then for _, e in ipairs(list) do local l, all = outputs(e.t); if all then main = 1; for _, d in ipairs(l) do heard[#heard + 1] = d end end end end          -- what comes back through these is in the file
  r.SetMediaTrackInfo_Value(t, "B_MAINSEND", main); if #list == 1 then r.SetMediaTrackInfo_Value(t, "C_MAINSEND_OFFS", get(first, "C_MAINSEND_OFFS")) end
  for _, kind in ipairs {0, 1} do
    for i = 0, r.GetTrackNumSends(first, kind) - 1 do
      local ch = floor(send(first, kind, i, "I_SRCCHAN")); local to = kind == 0 and send(first, 0, i, "P_DESTTRACK") or nil
      local shared = ch >= 0 and not further(ch) and not has(heard, to)
      for k = 2, #list do local same = false
        for n = 0, r.GetTrackNumSends(list[k].t, kind) - 1 do
          local alike = kind == 1 or send(list[k].t, 0, n, "P_DESTTRACK") == to; for _, q in ipairs(LIKE) do alike = alike and near(send(first, kind, i, q), send(list[k].t, kind, n, q)) end; for _, q in ipairs(LINES) do alike = alike and (line(first, kind, i, q)) == (line(list[k].t, kind, n, q)) end
          same = same or alike
        end
        shared = shared and same
      end
      if shared then
        local n = r.CreateTrackSend(t, to); for _, q in ipairs(LIKE) do r.SetTrackSendInfo_Value(t, kind, n, q, send(first, kind, i, q)) end
        if kind == 0 then r.SetTrackSendInfo_Value(t, 0, n, "I_MIDIFLAGS", 31) end
        for _, q in ipairs(LINES) do local s = line(first, kind, i, q); if s ~= "" then local _, e = line(t, kind, n, q); if e then r.SetEnvelopeStateChunk(e, s, false) end end end
        local v = get(first, "D_VOL"); if post and #list == 1 and send(first, kind, i, "I_SENDMODE") > 0 and v > 1e-4 then r.SetTrackSendInfo_Value(t, kind, n, "D_VOL", send(first, kind, i, "D_VOL") / v) end          -- it takes its signal before the fader, which is in the file now
        if to then kept[to] = true end
      end
    end
  end
  -- the others cannot be on one track: a reverb of only one of the tracks, one behind a further output of the instrument, a send of channels that are not in the file
  local from, inside = {}, {}; for _, e in ipairs(list) do from[#from + 1] = e.t; inside[e.t] = true; for _, d in ipairs(o.outs and outputs(e.t) or {}) do from[#from + 1] = d; inside[d] = true end end
  for _, s in ipairs(from) do for i = 0, r.GetTrackNumSends(s, 0) - 1 do local to = send(s, 0, i, "P_DESTTRACK")
    if send(s, 0, i, "I_SRCCHAN") >= 0 and send(s, 0, i, "B_MUTE") == 0 and send(s, 0, i, "D_VOL") > 0 and not inside[to] and not kept[to] then kept[to] = true; B.lost[#B.lost + 1] = select(2, r.GetTrackName(to)) end end end
end
-- volume and pan with their automation, when they are not in the file
local function fader(t, from)
  for _, k in ipairs {"VOLUME_VCA_FOLLOW", "VOLUME_VCA_FOLLOW_ISPREFX"} do for _, get_set in ipairs {r.GetSetTrackGroupMembership, r.GetSetTrackGroupMembershipHigh} do get_set(t, k, -1, get_set(from, k, 0, 0)) end end
  for _, k in ipairs {"D_VOL", "I_PANMODE", "D_PAN", "D_WIDTH", "D_DUALPANL", "D_DUALPANR", "D_PANLAW", "I_PANLAW_FLAGS", "B_PHASE", "I_AUTOMODE"} do r.SetMediaTrackInfo_Value(t, k, get(from, k)) end
  local lines = {}
  for _, n in ipairs {"VOLENV2", "PANENV2", "WIDTHENV2", "DUALPANENV2", "DUALPANENVL2", "VOLENV3", "MUTEENV"} do
    local e = r.GetTrackEnvelopeByChunkName(from, "<" .. n)
    if e then local ok, s = r.GetEnvelopeStateChunk(e, "", false); if ok and s:find("^<" .. n) then lines[#lines + 1] = s:gsub("EGUID {[^}]*}\r?\n", ""):gsub("%s+$", "") end end
  end
  if #lines == 0 then return end
  local _, s = r.GetTrackStateChunk(t, "", false); r.SetTrackStateChunk(t, (s:gsub(">%s*$", function() return table.concat(lines, "\n") .. "\n>\n" end)), false)
end
local function lane(t)                         -- of a take folder: the one that plays
  if get(t, "I_FREEMODE") ~= 2 then return nil end
  for i = 0, floor(get(t, "I_NUMFIXEDLANES")) - 1 do if get(t, "C_LANEPLAYS:" .. i) > 0 then return i end end
end
local function put(t, f, a, long, name, o, at)
  local it = r.AddMediaItemToTrack(t); local tk = r.AddTakeToMediaItem(it); local src = assert(r.PCM_Source_CreateFromFile(f.path)); if r.PCM_Source_BuildPeaks(src, 0) ~= 0 then while r.PCM_Source_BuildPeaks(src, 1) > 0 do end r.PCM_Source_BuildPeaks(src, 2) end
  r.SetMediaItemTake_Source(tk, src); r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", name, true)
  if at then r.SetMediaItemInfo_Value(it, "I_FIXEDLANE", at) end
  local whole, skip = o.tail_region and f.more, max(0, -a); a, long = a + skip, long - skip; skip = skip + f.front; r.SetMediaItemTakeInfo_Value(tk, "D_STARTOFFS", skip)          -- what lies before the start of the project
  for k, v in pairs {D_POSITION = a, D_LENGTH = whole and f.len - skip or long, B_LOOPSRC = 0, D_FADEINLEN = 0, D_FADEOUTLEN = f.more and not whole and min(.01, long) or 0} do r.SetMediaItemInfo_Value(it, k, v) end          -- the fade: a tail that is cut off would click
  return it
end

-- a MIDI region that plays an instrument on another track, or a device: its own track is silent, and what it plays would be lost
local function elsewhere(e)
  local t = e.t; if instrument(t) >= 0 then return false end
  local notes = false; for _, p in ipairs(e.pieces) do local k = r.GetActiveTake(p.it); if r.TakeIsMIDI(k) and r.TakeFX_GetCount(k) == 0 then notes = true end end
  if not notes then return false end
  if get(t, "I_MIDIHWOUT") >= 0 then return true end
  for i = 0, r.GetTrackNumSends(t, 0) - 1 do if floor(send(t, 0, i, "I_MIDIFLAGS")) & 31 ~= 31 and send(t, 0, i, "B_MUTE") == 0 and instrument(send(t, 0, i, "P_DESTTRACK")) >= 0 then return true end end
  while get(t, "B_MAINSEND") > 0 do t = r.GetParentTrack(t); if not t then break end if instrument(t) >= 0 then return true end end
  return false
end
-- everything together --------------------------------------------------------------------------------------------------------------------------
local function delay(t)                        -- of the track, in seconds
  local how, v = floor(get(t, "I_PLAY_OFFSET_FLAG")), get(t, "D_PLAY_OFFSET"); if how & 1 == 1 then return 0 end
  if how & 2 == 2 then v = v / rate_of() end return v
end
local function passes(s, o, name)
  local l = {}
  if o.files == "one" then
    local low, high, one = 0, 0, true; for _, e in ipairs(s.tracks) do local d = delay(e.t); low, high = min(low, d), max(high, d); one = one and near(d, delay(s.tracks[1].t)) end
    if one then low, high = 0, 0 end           -- tracks with different delays: it has to be in the file, which gets longer by that
    l[1] = {tracks = s.tracks, a = max(0, s.a + low), b = s.b + high, name = name, track = name, delay = one} return l
  end
  local several = #s.tracks > 1
  for _, e in ipairs(s.tracks) do
    local own = several and name .. "_" .. select(2, r.GetTrackName(e.t)) or name
    if o.files == "track" then l[#l + 1] = {delay = true, tracks = {e}, a = s.a, b = s.b, name = own, track = own}
    else for i, p in ipairs(e.pieces) do l[#l + 1] = {delay = true, tracks = {{t = e.t, pieces = {p}}}, a = p.a, b = p.b, name = #e.pieces > 1 and own .. "_" .. i or own, track = own, group = e} end end
  end
  return l
end
-- o: the choices, name: of the bounce. Returns true, or false and why; then nothing has changed
function B.go(o, name)
  B.lost = {}                                  -- the names of the tracks that got a send which the new track cannot have
  if r.GetPlayState() & 4 == 4 then return false, "Not while recording." end
  local s, why = B.look(); if not s then return false, why .. "." end
  for _, e in ipairs(s.tracks) do if elsewhere(e) then return false, ("The notes of “%s” play an instrument that is not on this track, so they cannot be bounced. Nothing was changed."):format(select(2, r.GetTrackName(e.t))) end end
  if not name:find("%S") then name = B.name(s) end
  o = B.fit(o, s); r.PreventUIRefresh(1); if r.GetPlayState() ~= 0 then r.OnStopButton() end
  local rate = r.Master_GetPlayRate(0); if rate ~= 1 then r.CSurf_OnPlayRateChange(1) end
  local marks = {}; for i = 0, r.CountTracks(0) - 1 do local t = r.GetTrack(0, i); local _, z = r.GetSetMediaTrackInfo_String(t, "P_RAZOREDITS_EXT", "", false); if z ~= "" then marks[#marks + 1] = {t, z} end end
  local made, dir, l, sound = {}, nil, nil, false
  -- first the files, without an undo block: at the end of one REAPER may write "(Unknown action)" into the history, although everything is as before
  local ran, res = xpcall(function()
    dir = folder(); for _, e in ipairs(s.tracks) do cut(e) end; l = passes(s, o, name)
    for _, p in ipairs(l) do
      p.post = o.automation; local j = journal()
      local went, f, no = xpcall(function() prepare(j, p, o) return render(j, dir, file_name(p.name), p.a, p.b, o, made) end, debug.traceback)
      j:back(); if not went then error(f, 0) end
      if not f then return no end
      p.file = f; sound = sound or f.sound
    end
    if not sound then return "The bounce would be silent." end
  end, debug.traceback)
  if rate ~= 1 then r.CSurf_OnPlayRateChange(rate) end          -- before the undo block: after it there would be a second step "Set project playspeed"
  local fault, raw = ran and res, not ran and res or nil; if not ran then fault = UNABLE end
  if fault then for _, e in ipairs(s.tracks) do if e.cuts then e.cuts:back() end end
  else                                         -- all files are there: now the project
    local ok, err = pcall(L.edit, "Bounce regions in place", function()
      local new, on = {}, {}
      for _, p in ipairs(l) do local key = p.group or p
        if o.dest == "sel" then p.t = B.target(#p.tracks == 1 and p.tracks[1] or nil); p.at = p.a + (p.delay and delay(p.tracks[1].t) or 0) - delay(p.t)          -- a track with another delay than the old one
        else
          if not new[key] then local t = insert(p.tracks); r.GetSetMediaTrackInfo_String(t, "P_NAME", p.track, true); wire(t, p.tracks, o)
            if p.post then r.SetMediaTrackInfo_Value(t, "D_PANLAW", 1) else fader(t, p.tracks[1].t) end          -- the pan law is in the file
            if p.delay then for _, k in ipairs {"D_PLAY_OFFSET", "I_PLAY_OFFSET_FLAG"} do r.SetMediaTrackInfo_Value(t, k, get(p.tracks[1].t, k)) end end
            for _, e in ipairs(p.tracks) do for _, k in ipairs {"I_SOLO", "B_SOLO_DEFEAT"} do if get(e.t, k) > get(t, k) then r.SetMediaTrackInfo_Value(t, k, get(e.t, k)) end end end          -- heard when they were heard
            new[key] = t
          end
          p.t = new[key]
        end
        p.lane = lane(p.t)
        on[p.t] = true
      end
      for _, p in ipairs(l) do p.item = put(p.t, p.file, p.at or p.a, p.b - p.a, p.name, o, p.lane) end          -- before the old ones go: an empty lane would vanish
      for _, e in ipairs(s.tracks) do local how = o.dest == "sel" and on[e.t] and "delete" or o.source
        for _, p in ipairs(e.pieces) do if how == "delete" then r.DeleteTrackMediaItem(e.t, p.it) elseif how == "mute" then r.SetMediaItemInfo_Value(p.it, "B_MUTE", 1) end end
        if how == "leave" then e.cuts:back() end
      end
      for _, m in ipairs(marks) do r.GetSetMediaTrackInfo_String(m[1], "P_RAZOREDITS_EXT", "", true) end
      r.SelectAllMediaItems(0, false); for i = 0, r.CountTracks(0) - 1 do local t = r.GetTrack(0, i); r.SetTrackSelected(t, on[t] or false) end
      for _, p in ipairs(l) do r.SetMediaItemSelected(p.item, true) end
      r.TrackList_AdjustWindows(false)
    end)
    if not ok then                             -- half of it is done, as one step: Undo takes it back
      fault, raw = UNABLE, err; r.Undo_DoUndo2(0)
      for _, m in ipairs(marks) do if r.ValidatePtr2(0, m[1], "MediaTrack*") then r.GetSetMediaTrackInfo_String(m[1], "P_RAZOREDITS_EXT", m[2], true) end end
    end
  end
  if fault then for _, p in ipairs(made) do if r.file_exists(p) then os.remove(p) end end end
  r.PreventUIRefresh(-1); r.UpdateArrange()
  B.raw = raw                                  -- for the tests, the user gets the sentence
  if fault then return false, fault .. " Nothing was changed." end
  return true
end
return B
