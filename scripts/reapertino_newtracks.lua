-- What the New Tracks window does, without the window: the choices with their names, what is
-- remembered, and making the tracks. The window is reapertino_panel_newtracks.lua,
-- the track itself comes from L.add_track (reapertino_core.lua), the same one as for the commands
-- "New audio track" and so on.
--
-- Instruments can take long to load, so the tracks are made one after the other in several rounds,
-- and the window shows how far it is. REAPER forgets an undo block
-- between two rounds, and an action (Main_OnCommand) in a round would leave a step of its own. So
-- such a round only calls functions, and one step with everything is
-- made at the end. Without instruments, or for one track, everything happens in one block. When an
-- instrument cannot be loaded, or the user stops,
-- all tracks go again and there is no step.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local L = dofile(HERE .. "reapertino_core.lua")
local floor, max, min = math.floor, math.max, math.min
local N = { core = L, MOST = 255 }
local EXT, KEY = "ReaPertino", "new_tracks"

-- choices
-- -----------------------------------------------------------------------------------------------------------------
-- kind: "inst", "pattern", "audio", "midi". inst: "" (none), "fx:" and REAPER's name of the
-- plug-in, or "sound:" and the id of a favorite; inst_name: how it is shown
-- input: first channel from 0, -1 none. out: "main", "none" or "hw" with out_ch. dest: MIDI output,
-- -1 none; dest_name: its number can change. channel: 0 = all
local NORMAL = {
  kind = "inst",
  inst = "",
  inst_name = "",
  library = true,
  input = 0,
  stereo = false,
  input_up = true,
  monitor = false,
  arm = false,
  audio_library = false,
  out = "main",
  out_ch = 0,
  out_stereo = true,
  out_up = false,
  dest = -1,
  dest_name = "",
  channel = 0,
  channel_up = true,
  details = true,
}
N.KINDS = { "inst", "pattern", "audio", "midi" }
local function code(s)
  return (s:gsub("[%%;=%c]", function(c)
    return ("%%%02X"):format(c:byte())
  end))
end
local function plain(s)
  return (s:gsub("%%(%x%x)", function(h)
    return string.char(tonumber(h, 16))
  end))
end

-- the last choices; what is no longer there goes back to the first one
function N.read()
  local o = {}
  for k, v in pairs(NORMAL) do
    o[k] = v
  end
  for k, v in r.GetExtState(EXT, KEY):gmatch("([%w_]+)=([^;]*)") do
    local n = NORMAL[k]
    if type(n) == "boolean" then
      o[k] = v == "1"
    elseif type(n) == "number" then
      o[k] = floor(tonumber(v) or n)
    elseif n then
      o[k] = plain(v)
    end
  end
  local known
  for _, k in ipairs(N.KINDS) do
    known = known or k == o.kind
  end
  if not known then
    o.kind = NORMAL.kind
  end
  if o.out ~= "none" and o.out ~= "hw" then
    o.out = "main"
  end
  if o.inst ~= "" and not o.inst:find("^fx:.") and not o.inst:find("^sound:.") then
    o.inst, o.inst_name = "", ""
  end
  local ins, outs = r.GetNumAudioInputs(), r.GetNumAudioOutputs()
  if o.stereo and ins == 1 then
    o.stereo = false
  end
  if o.input < -1 or ins > 0 and o.input + (o.stereo and 1 or 0) >= ins then
    o.input = 0
  end
  if
    o.out == "hw" and (o.out_ch < 0 or outs > 0 and o.out_ch + (o.out_stereo and 1 or 0) >= outs)
  then
    o.out, o.out_ch = "main", 0
  end
  if o.channel < 0 or o.channel > 16 then
    o.channel = 0
  end
  -- by name, the numbers change when something is plugged in
  if o.dest >= 0 then
    local was = o.dest_name
    o.dest, o.dest_name = -1, ""
    for _, d in ipairs(N.midi_outputs()) do
      if d[2] == was then
        o.dest, o.dest_name = d[1], was
        break
      end
    end
  end
  return o
end
function N.write(o)
  local s = {}
  for k, n in pairs(NORMAL) do
    local v = o[k]
    if v ~= n then
      s[#s + 1] = k .. "=" .. (type(v) == "boolean" and (v and "1" or "0") or code(tostring(v)))
    end
  end
  table.sort(s)
  r.SetExtState(EXT, KEY, table.concat(s, ";"), true)
end
-- lists of {value, name}. REAPER counts from 0, people from 1
local function channels(word, n, name, stereo)
  local o = {}
  for i = 0, min(n, 256) - (stereo and 2 or 1), stereo and 2 or 1 do
    local a, b = name(i) or "", stereo and name(i + 1) or ""
    o[#o + 1] = {
      i,
      N.channel_name(word, i, stereo)
        .. (a ~= "" and ": " .. a .. (b ~= "" and " / " .. b or "") or ""),
    }
  end
  return o
end
function N.channel_name(word, i, stereo)
  return stereo and ("%s %d-%d"):format(word, i + 1, i + 2) or word .. " " .. i + 1
end
function N.inputs(stereo)
  return channels("Input", r.GetNumAudioInputs(), r.GetInputChannelName, stereo)
end
function N.outputs(stereo)
  return channels("Output", r.GetNumAudioOutputs(), r.GetOutputChannelName, stereo)
end
function N.midi_outputs() -- only those that are there now
  local o = {}
  for i = 0, r.GetNumMIDIOutputs() - 1 do
    local ok, n = r.GetMIDIOutputName(i, "")
    if ok then
      o[#o + 1] = { i, n ~= "" and n or "MIDI " .. i + 1 }
    end
  end
  return o
end
local function name_in(list, v)
  for _, e in ipairs(list) do
    if e[1] == v then
      return e[2]
    end
  end
end
function N.input_name(o)
  if o.input < 0 then
    return "No Input"
  end
  return name_in(N.inputs(o.stereo), o.input) or N.channel_name("Input", o.input, o.stereo)
end
-- the new tracks go below this one: the same as for the command New audio track. nil: there is none
local function above()
  local t = r.GetLastTouchedTrack()
  if r.CountSelectedTracks(0) > 0 and not (t and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack(0, 0)
  end
  if t and t ~= r.GetMasterTrack(0) then
    return t
  end
  return r.GetTrack(0, r.CountTracks(0) - 1)
end
function N.stack() -- the stack that will hold the new tracks, or nil
  local t = above()
  if not t then
    return nil
  end
  -- below all of it, and outside of the stacks that end with it
  if L.closed_stack(t) then
    local _, more = L.stack_end(t)
    t = r.GetParentTrack(t)
    while t and more > 0 do
      t = r.GetParentTrack(t)
      more = more - 1
    end
    return t
  end
  return r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") == 1 and t or r.GetParentTrack(t)
end
function N.output_name(o)
  if o.out == "none" then
    return "No Output"
  end
  if o.out == "hw" then
    return name_in(N.outputs(o.out_stereo), o.out_ch)
      or N.channel_name("Output", o.out_ch, o.out_stereo)
  end
  local t = N.stack()
  return t and select(2, r.GetTrackName(t)) .. " (its stack)" or "Stereo Out"
end
function N.device()
  local ok, n = r.GetAudioDeviceInfo("IDENT_IN", "")
  if not ok or n == "" then
    ok, n = r.GetAudioDeviceInfo("IDENT_OUT", "")
  end
  return ok and n ~= "" and n or nil
end
-- how many of n tracks get an input, an output of their own: the interface may have fewer
function N.enough(o, n)
  if o.kind == "audio" and o.input >= 0 and o.input_up and r.GetNumAudioInputs() > 0 then
    n = min(n, (r.GetNumAudioInputs() - o.input) // (o.stereo and 2 or 1))
  end
  return n
end

-- the tracks
-- ----------------------------------------------------------------------------------------------------------------
local function set(t, k, v)
  r.SetMediaTrackInfo_Value(t, k, v)
end
local function dress(t, o, k) -- what was chosen, for the track number k (from 0)
  if o.kind == "audio" then
    local i = o.input < 0 and -1 or o.input + (o.input_up and k * (o.stereo and 2 or 1) or 0)
    local all = r.GetNumAudioInputs()
    -- no input is left: none at all, not the same one twice
    if i >= 0 and all > 0 and i + (o.stereo and 1 or 0) >= all then
      i = -1
    end
    set(t, "I_RECINPUT", i < 0 and -1 or i | (o.stereo and 1024 or 0))
    set(t, "I_RECMON", o.monitor and 1 or 0)
    if o.arm then
      set(t, "I_RECARM", 1)
    end
  end
  if o.kind == "midi" then
    if o.dest >= 0 then
      set(
        t,
        "I_MIDIHWOUT",
        o.dest << 5 | (o.channel > 0 and o.channel_up and (o.channel - 1 + k) % 16 + 1 or o.channel)
      )
    end
  elseif o.out ~= "main" then
    set(t, "B_MAINSEND", 0)
    if o.out == "hw" then
      local ch, all =
        o.out_ch + (o.out_up and k * (o.out_stereo and 2 or 1) or 0), r.GetNumAudioOutputs()
      if all == 0 or ch + (o.out_stereo and 1 or 0) < all then
        r.SetTrackSendInfo_Value(
          t,
          1,
          r.CreateTrackSend(t, nil),
          "I_DSTCHAN",
          ch | (o.out_stereo and 0 or 1024)
        )
      end
    end
  end
end
local function title(o, n)
  local s = o.kind == "pattern" and "New pattern track" or L.NEW[o.kind]
  return n > 1 and s .. "s (" .. n .. ")" or s
end
local function alive(t, p)
  return t and r.ValidatePtr2(p or 0, t, "MediaTrack*")
end
-- what the library remembers about the sound of a track
local MARK = "P_EXT:reapertino_sound"

-- something has to be loaded
function N.heavy(o)
  return (o.kind == "inst" or o.kind == "pattern") and o.inst ~= ""
end
local function load(j, t) -- the instrument. true, or false and why
  local o = j.o
  local id = o.inst:match("^sound:(.+)$")
  if not id then
    if r.TrackFX_AddByName(t, o.inst:sub(4), false, -1) < 0 or r.TrackFX_GetCount(t) == 0 then
      return false, o.inst_name .. " could not be loaded."
    end
    return true
  end
  local e = j.S and j.S.find(id)
  if not e then
    return false, o.inst_name .. " is no longer in the Library."
  end
  j.name = e.name -- like New Track with Patch in the Library
  return j.S.load(t, e)
end
-- the plug-ins of a track as text, and into another track. Each one gets a number of its own
local function chain(t)
  local _, s = r.GetTrackStateChunk(t, "", false)
  local a = s:find("\n<FXCHAIN[ \n]")
  if not a then
    return nil
  end
  local p, depth = a + 1, 0
  repeat
    local b = s:find("\n", p, true) or #s
    local l = s:match("^%s*(.)", p)
    depth = depth + (l == "<" and 1 or l == ">" and -1 or 0)
    p = b + 1
  until depth == 0 or p > #s
  return s:sub(a + 1, p - 1), s:sub(1, a) .. s:sub(p)
end
local function put(t, text)
  local _, rest = chain(t)
  if not rest then
    rest = select(2, r.GetTrackStateChunk(t, "", false))
  end
  text = text:gsub("FXID {[^}]*}", function()
    return "FXID " .. r.genGuid("")
  end)
  return r.SetTrackStateChunk(
    t,
    rest:gsub(">%s*$", function()
      return text .. ">\n"
    end),
    false
  ) and r.TrackFX_GetCount(t) > 0
end

-- What the user or REAPER does between two rounds: Undo and Redo bring back a state from before,
-- the tracks that went with it are made again; what he deletes stays away.
-- The number of changes, and the names of Undo and Redo, tell the two apart: a new step always clears Redo
local function look(j)
  local p = j.project
  return {
    n = r.GetProjectStateChangeCount(p),
    undo = r.Undo_CanUndo2(p) or false,
    redo = r.Undo_CanRedo2(p) or false,
  }
end
local function find(j, guid)
  for i = 0, r.CountTracks(j.project) - 1 do
    local t = r.GetTrack(j.project, i)
    if r.GetTrackGUID(t) == guid then
      return t
    end
  end
end
local function open(j)
  return r.ValidatePtr(j.project, "ReaProject*")
end
-- S: reapertino_sounds.lua, for a favorite of the library
function N.start(o, n, S)
  n = max(1, min(N.MOST, floor(n)))
  -- there: true, or "gone" when the user deleted it
  local j = {
    o = o,
    n = n,
    S = S,
    done = 0,
    tracks = {},
    guid = {},
    there = {},
    project = r.EnumProjects(-1),
    rounds = n > 1 and N.heavy(o),
  }
  j.seen = look(j)
  return j
end
local function here(j)
  local o = {}
  for k = 1, j.n do
    if j.there[k] == true and alive(j.tracks[k], j.project) then
      o[#o + 1] = j.tracks[k]
    end
  end
  return o
end
local function count(j)
  j.done = 0
  for k = 1, j.n do
    if j.there[k] then
      j.done = j.done + 1
    end
  end
end
-- false: it is another project now
local function watch(j)
  if not open(j) then
    return false
  end
  local a, b = j.seen, look(j)
  local moved = a.n ~= b.n
  local ours, dead = 0, 0
  for k = 1, j.n do
    if j.there[k] == true then
      ours = ours + 1
      if not alive(j.tracks[k], j.project) then
        dead = dead + 1
      end
    end
  end
  -- opened in its place, or again: nothing else leaves neither Undo nor Redo. REAPER may use the
  -- place of a track in the memory again
  if moved and not b.undo and not b.redo then
    if a.undo or a.redo or ours > 0 and dead == ours then
      return false
    end
    if ours == 0 and j.sel then
      local t = j.anchor
      if
        not t and r.CountTracks(j.project) > 0
        or t and not (alive(t, j.project) and r.GetTrackGUID(t) == j.anchor_guid)
      then
        return false
      end
    end
  end
  local redid = moved and a.redo and not b.redo and b.undo == a.redo
  local back = moved and b.redo or redid
  for k = 1, j.n do
    if
      j.there[k]
      and not (j.there[k] == true and alive(j.tracks[k], j.project))
      and (moved or j.there[k] == true)
    then
      local t = find(j, j.guid[k])
      if t then
        j.tracks[k], j.there[k] = t, true
      elseif j.there[k] == true then
        j.there[k] = not back and "gone" or nil
      end
    end
  end
  -- a step that holds our tracks: Undo and Redo can bring them back
  if
    moved
    and not (redid and #here(j) == 0)
    and not (b.redo and (b.redo == a.undo or b.undo == a.undo and b.redo == a.redo))
  then
    j.marked = true
  end
  j.seen = b
  count(j)
  return true
end
-- the next track; false and why when its instrument cannot be loaded
local function add(j)
  local o, k, last = j.o, 1, nil
  while j.there[k] do
    if j.there[k] == true then
      last = j.tracks[k]
    end
    k = k + 1
  end
  if not last then
    last = alive(j.anchor) and j.anchor or j.anchor_guid and find(j, j.anchor_guid) or above()
  end
  if j.rounds and not last then
    last = false
  end
  local t = L.add_track(o.kind == "pattern" and "inst" or o.kind, last)
  j.half = t
  dress(t, o, k - 1)
  -- it is selected while the next ones load: a recording that runs would go on this one too
  if j.rounds then
    set(t, "I_RECARM", 0)
    set(t, "B_AUTO_RECARM", 0)
  end
  -- made again: the same one for Undo and Redo
  if j.guid[k] then
    r.GetSetMediaTrackInfo_String(t, "GUID", j.guid[k], true)
  end
  if j.rounds then
    if not put(t, j.chain) then
      return false, o.inst_name .. " could not be loaded."
    end
    if j.mark then
      r.GetSetMediaTrackInfo_String(t, MARK, j.mark, true)
    end
  elseif N.heavy(o) then
    local ok, why = load(j, t)
    if not ok then
      return false, why
    end
  end
  if j.name then
    r.GetSetMediaTrackInfo_String(t, "P_NAME", j.name, true)
  end
  j.half, j.tracks[k], j.guid[k], j.there[k] = nil, t, r.GetTrackGUID(t), true
  count(j)
  return true
end
-- The first round loads the instrument on a track that goes again at once, and keeps it as text.
-- REAPER makes a step "Add FX" whenever a plug-in is added, unless it is
-- gone at the end of the block; text makes none
local function prepare(j)
  local ok, why
  r.Undo_BeginBlock2(0)
  local n = r.CountTracks(0)
  r.InsertTrackAtIndex(n, true)
  local t = r.GetTrack(0, n)
  local ran, fault = xpcall(function()
    ok, why = load(j, t)
    if ok then
      j.chain = chain(t)
      local _, m = r.GetSetMediaTrackInfo_String(t, MARK, "", false)
      j.mark = m ~= "" and m or nil
    end
  end, debug.traceback)
  r.DeleteTrack(t)
  r.Undo_EndBlock2(0, "", 0)
  if not ran then
    error(fault, 0)
  end
  return ok and j.chain ~= nil, why or j.o.inst_name .. " could not be loaded."
end
local function drop(j, t)
  if not alive(t, j.project) then
    return
  end
  local d = r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH")
  local up = r.GetTrack(j.project, floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")) - 2)
  -- the end of the stack goes back
  r.DeleteTrack(t)
  if d < 0 and up then
    r.SetMediaTrackInfo_Value(up, "I_FOLDERDEPTH", d)
  end
end
local function saved(j) -- the file on the disk has our tracks
  local i, p, path = 0, nil, nil
  repeat
    p, path = r.EnumProjects(i)
    i = i + 1
  until not p or p == j.project
  local f = p and path ~= "" and next(j.guid) and io.open(path, "rb")
  if not f then
    return false
  end
  local s = f:read("a")
  f:close()
  for _, g in pairs(j.guid) do
    if s:find(g, 1, true) then
      return true
    end
  end
  return false
end
-- as it was before. The project may be behind another tab by now
local function away(j)
  drop(j, j.half)
  local l = here(j)
  for i = #l, 1, -1 do
    drop(j, l[i])
  end
  j.there = {}
  for i = 0, r.CountTracks(j.project) - 1 do
    r.SetTrackSelected(r.GetTrack(j.project, i), false)
  end
  for _, e in ipairs(j.sel or {}) do
    local t = alive(e[1], j.project) and e[1] or find(j, e[2])
    if t then
      r.SetTrackSelected(t, true)
    end
  end
  if r.IsProjectDirty(j.project) == 0 and saved(j) then
    r.MarkProjectDirty(j.project)
  end
  if r.EnumProjects(-1) == j.project then
    r.TrackList_AdjustWindows(false)
  end
end
local function still(fn)
  r.PreventUIRefresh(1)
  local ok, a, b = xpcall(fn, debug.traceback)
  r.PreventUIRefresh(-1)
  if not ok then
    error(a, 0)
  end
  return a, b
end
-- as L.add_track has made them, the first one selected
local function arm(j)
  if j.rounds then
    for i, t in ipairs(here(j)) do
      set(t, "I_RECARM", i == 1 and 1 or 0)
      set(t, "B_AUTO_RECARM", 1)
    end
  end
end
local function finish(j)
  j.over = true
  r.SetOnlyTrackSelected(here(j)[1])
  r.TrackList_AdjustWindows(false)
end
-- all of them in view when there is room, the first one always
local function show(j)
  local l = here(j)
  r.SetOnlyTrackSelected(l[#l])
  r.Main_OnCommand(40913, 0)
  r.SetOnlyTrackSelected(l[1])
  r.Main_OnCommand(40913, 0)
end
local CLOSED = "The project was closed, so loading has stopped."
-- raw: for us, the user gets the sentence
local function broken(j, raw)
  j.raw = raw
  return "The tracks could not be made."
end
-- before the end. Tracks that a step of the user holds already would come back with Undo or Redo:
-- the ready ones stay then, as a step of their own
local function give_up(j, why)
  j.over = true
  if not watch(j) then
    j.fault = CLOSED
    return
  end
  -- Undo has just taken them, Redo would bring them
  if
    j.marked
    and #here(j) == 0
    and j.chain
    and next(j.guid)
    and not why
    and r.EnumProjects(-1) == j.project
  then
    pcall(still, function()
      return add(j)
    end)
  end
  if j.marked and #here(j) > 0 then
    still(function()
      drop(j, j.half)
    end)
    local l = here(j)
    local n = #l
    for i = 0, r.CountTracks(j.project) - 1 do
      local t = r.GetTrack(j.project, i)
      r.SetTrackSelected(t, t == l[1])
    end
    arm(j)
    r.Undo_OnStateChangeEx2(j.project, "ReaPertino: " .. title(j.o, n), -1, -1)
    j.fault = (why or "The project was changed while the instruments were loading.")
      .. (
        n > 1 and " The " .. n .. " tracks that are ready stay." or " The track that is ready stays."
      )
  else
    still(function()
      away(j)
    end)
    j.fault = why and why .. " Nothing was created."
  end
end
-- one round. true: goes on. After it returned false: j.fault says what went wrong, or the tracks are there
function N.step(j)
  if j.over then
    return false
  end
  if not open(j) then
    j.over, j.fault = true, CLOSED
    return false
  end
  -- until its project is in front again
  j.waiting = r.EnumProjects(-1) ~= j.project or nil
  if j.waiting then
    return true
  end
  if not watch(j) then
    j.over, j.fault = true, CLOSED
    return false
  end
  if not j.sel then
    j.sel, j.anchor = {}, above()
    j.anchor_guid = j.anchor and r.GetTrackGUID(j.anchor)
    for i = 0, r.CountSelectedTracks(0) - 1 do
      local t = r.GetSelectedTrack(0, i)
      j.sel[i + 1] = { t, r.GetTrackGUID(t) }
    end
  end
  if not j.rounds then -- all in one block, that is the usual case
    local fine, why
    local ok = pcall(L.edit, title(j.o, j.n), function()
      local ran
      ran, fine, why = pcall(function()
        repeat
          local a, b = add(j)
          if not a then
            return a, b
          end
        until j.done >= j.n
        finish(j)
        return true
      end)
      if not ran then
        why, fine = broken(j, fine), false
      end
      if not fine then
        away(j)
        return false
      end
    end)
    j.over = true
    if not (ok and fine) then
      j.fault = (why or broken(j)) .. " Nothing was created."
      return false
    end
  else
    local ok, fine, why = pcall(still, function()
      if not j.chain then
        return prepare(j)
      end
      if j.done < j.n then
        local a, b = add(j)
        if not a then
          return a, b
        end
      end
      if j.done >= j.n and #here(j) > 0 then
        finish(j)
      end
      return true
    end)
    if not ok then
      why, fine = broken(j, fine), false
    end
    if not fine then
      give_up(j, why)
      return false
    end
    -- the user has deleted all of them
    if not j.over then
      j.seen = look(j)
      if j.done < j.n then
        return true
      end
      j.over, j.none = true, true
      return false
    end
    show(j)
    arm(j)
    r.Undo_OnStateChangeEx2(0, "ReaPertino: " .. title(j.o, #here(j)), -1, -1)
  end
  if not j.rounds then
    show(j)
  end
  return false
end
function N.stop(j)
  if not j.over then
    j.stopped = true
    give_up(j)
  end
end
-- afterwards: what the settings want to be open
function N.after(o)
  if o.kind == "audio" and o.audio_library then
    L.open_library("fx")
  elseif (o.kind == "inst" or o.kind == "pattern") and o.library then
    L.open_library()
  end
  -- the step sequencer goes to the selected track. When it is open already it only gets the wish
  if o.kind == "pattern" then
    r.SetExtState("ReaPertinoLive", "StepsNew", "1", false)
    local id = r.NamedCommandLookup("_RSREAPERTINO_STEPS")
    if id ~= 0 and r.GetToggleCommandState(id) ~= 1 then
      r.Main_OnCommand(id, 0)
    end
  end
end
return N
