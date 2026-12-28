-- The sounds of this computer for the library: finds the patches of the installed instruments,
-- sorts them by kind of sound as Logic does (not by plug-in), searches
-- them, and puts one on a track. Without a window, so that it can be tested alone
-- (tests/test_library.py); the window is reapertino_panel_library.lua.
--
-- Files are only read, never changed, and never run as Lua. Every sound is a file (or a voice in a
-- file), or an instrument itself.
--
-- How a patch gets into its plug-in: REAPER hands out the state of a VST3 as text ("vst_chunk",
-- base64) and takes it back. Inside is what the plug-in itself writes:
--   u32 length, u32 1, state, u32 length of the window's state, u32 0, that state
-- and for each of these plug-ins that state is close to its own patch file. All of it was found by
-- experiment with these versions: Surge XT 1.3.4, DecentSampler
-- 1.49, sfizz 1.2.3, Dexed 1.0.1, Vital 1.6, Diva and Hive 2, Six Sines 1.2. After loading, the
-- name is read back from the plug-in: only when it agrees does the
-- sound count as loaded, otherwise the track is left as it was and there is a message.
local r = reaper
local floor = math.floor
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local P = dofile(HERE .. "reapertino_plugins.lua")
local N = dofile(HERE .. "reapertino_track_names.lua")
local S = { plugins = P, names = N }
local EXT = "ReaPertino"
-- "win", "mac" or "linux". Folders have / between their parts everywhere, also on Windows: REAPER
-- understands both there
S.os = (os.getenv("REAPERTINO_OS") or r.GetOS()):lower()
S.os = S.os:find("^win") and "win" or (S.os:find("osx") or S.os:find("mac")) and "mac" or "linux"
function S.slash(p)
  return S.os == "win" and (p:gsub("\\", "/")) or p
end
function S.absolute(p)
  return p:sub(1, 1) == "/" or S.os == "win" and p:find("^%a:/") ~= nil
end
local HOME = S.slash(S.os == "win" and os.getenv("USERPROFILE") or os.getenv("HOME") or "")
S.home = HOME
-- favourites, own folders, the list of the last search
local DATA = r.GetResourcePath() .. "/Data/ReaPertino/"
S.data = DATA

-- kinds of sounds
-- ---------------------------------------------------------------------------------------------------------
-- key, title, symbol of the track list ("l_..." in the panel), parent. The order is the order in the list
S.CATEGORIES = {
  { "piano", "Piano", "piano" },
  { "keys", "Keyboards", "keys" },
  { "organ", "Organ", "organ" },
  { "mallet", "Mallets and Bells", "bells" },
  { "guitar", "Guitar", "guitar" },
  { "bass", "Bass", "bass" },
  { "strings", "Strings", "strings" },
  { "brass", "Brass", "brass" },
  { "winds", "Woodwinds", "flute" },
  { "voice", "Choir and Voice", "choir" },
  { "drums", "Drums", "drums" },
  { "perc", "Percussion", "percussion" },
  { "syn", "Synthesizer", "synth" },
  { "syn_bass", "Bass", nil, "syn" },
  { "syn_lead", "Lead", nil, "syn" },
  { "syn_pad", "Pad", nil, "syn" },
  { "syn_pluck", "Pluck", nil, "syn" },
  { "syn_keys", "Keys", nil, "syn" },
  { "syn_poly", "Poly", nil, "syn" },
  { "syn_chord", "Chords", nil, "syn" },
  { "syn_seq", "Sequence and Arpeggio", nil, "syn" },
  { "syn_scape", "Soundscape", nil, "syn" },
  { "syn_fx", "Effects", nil, "syn" },
  { "syn_other", "Other", nil, "syn" },
  { "other", "Instruments", "midi" },
}
local CAT = {}
for i, c in ipairs(S.CATEGORIES) do
  CAT[c[1]] = { key = c[1], title = c[2], icon = c[3], parent = c[4], order = i }
end
S.category = CAT
-- symbol of a name (reapertino_track_names.lua) -> kind. The second table: what it means for a synthesizer
local SYMBOL = {
  kick = "drums",
  snare = "drums",
  clap = "drums",
  hihat = "drums",
  cymbal = "drums",
  tom = "drums",
  drums = "drums",
  loop = "drums",
  percussion = "perc",
  shaker = "perc",
  tambourine = "perc",
  bass = "bass",
  upright_bass = "bass",
  guitar = "guitar",
  acoustic_guitar = "guitar",
  piano = "piano",
  keys = "keys",
  organ = "organ",
  bells = "mallet",
  synth = "syn_poly",
  pad = "syn_pad",
  arp = "syn_seq",
  strings = "strings",
  violin = "strings",
  cello = "strings",
  harp = "strings",
  brass = "brass",
  sax = "winds",
  flute = "winds",
  vocal = "voice",
  choir = "voice",
  voice = "voice",
  fx = "syn_fx",
  noise = "syn_fx",
}
local SYNTH = { bass = "syn_bass", upright_bass = "syn_bass", loop = "syn_seq" }
-- folders and tags of synthesizers, plain words in lower case; the longest that is found counts
local FOLDERS = {
  bass = "syn_bass",
  basses = "syn_bass",
  lead = "syn_lead",
  leads = "syn_lead",
  solo = "syn_lead",
  pad = "syn_pad",
  pads = "syn_pad",
  ["dream synth"] = "syn_pad",
  pluck = "syn_pluck",
  plucks = "syn_pluck",
  stab = "syn_pluck",
  stabs = "syn_pluck",
  ["keys:plucks"] = "syn_pluck",
  percussive = "syn_pluck",
  keys = "syn_keys",
  keyboards = "syn_keys",
  ["keys & classic"] = "syn_keys",
  synth = "syn_poly",
  synths = "syn_poly",
  polysynth = "syn_poly",
  polysynths = "syn_poly",
  ["poly synth"] = "syn_poly",
  chord = "syn_chord",
  chords = "syn_chord",
  ["keys:chords"] = "syn_chord",
  sequence = "syn_seq",
  sequences = "syn_seq",
  seq = "syn_seq",
  ["seq+arp"] = "syn_seq",
  arp = "syn_seq",
  arps = "syn_seq",
  rhythm = "syn_seq",
  rhythms = "syn_seq",
  rhythmic = "syn_seq",
  loops = "syn_seq",
  atmosphere = "syn_scape",
  atmospheres = "syn_scape",
  soundscape = "syn_scape",
  soundscapes = "syn_scape",
  ["pads:soundscape"] = "syn_scape",
  ambiance = "syn_scape",
  ambience = "syn_scape",
  drone = "syn_scape",
  drones = "syn_scape",
  fx = "syn_fx",
  effect = "syn_fx",
  effects = "syn_fx",
  sfx = "syn_fx",
  drum = "drums",
  drums = "drums",
  ["drums & hits"] = "drums",
  percussion = "perc",
  organ = "organ",
  organs = "organ",
  ["keys:organs"] = "organ",
  ["keys:brass"] = "brass",
  ["keys:strings"] = "strings",
  ["pads:strings"] = "strings",
  ["keys:mallets"] = "mallet",
  ["keys:bells"] = "mallet",
  ["keys:guitars"] = "guitar",
  ["keys:piano"] = "keys",
  ["keys:pianos"] = "keys",
  ["keys:e-piano"] = "keys",
  bell = "mallet",
  bells = "mallet",
  mallet = "mallet",
  mallets = "mallet",
  string = "strings",
  strings = "strings",
  ["pads & strings"] = "syn_pad",
  brass = "brass",
  wind = "winds",
  winds = "winds",
  woodwinds = "winds",
  guitar = "guitar",
  guitars = "guitar",
  piano = "piano",
  pianos = "piano",
  voice = "voice",
  voices = "voice",
  vox = "voice",
  vocal = "voice",
  vocals = "voice",
  vocoder = "voice",
  choir = "voice",
  choirs = "voice",
}
-- here the name may say more: "Clav" in "Keys"
local VAGUE = { syn_keys = true, syn_poly = true, syn_other = true }
local FAMILY = {
  piano = true,
  keys = true,
  organ = true,
  mallet = true,
  guitar = true,
  strings = true,
  brass = true,
  winds = true,
  voice = true,
  drums = true,
  perc = true,
}
local WORDS = {
  lead = "syn_lead",
  ld = "syn_lead",
  solo = "syn_lead",
  pluck = "syn_pluck",
  plucked = "syn_pluck",
  stab = "syn_pluck",
  chord = "syn_chord",
  chords = "syn_chord",
  seq = "syn_seq",
  sequence = "syn_seq",
  sweep = "syn_fx",
  drone = "syn_scape",
  bass = "syn_bass",
}
local function folder_kind(s)
  s = s:lower():gsub("^[%d%s._-]+", ""):gsub("%s+$", "") -- "01 Basses"
  return FOLDERS[s]
    or FOLDERS[s:match("^(.-)%s*[(%-,]") or ""]
    or FOLDERS[s:match("^([^:]+):") or ""]
end
-- kind of a sound. synth: it comes from a synthesizer. hints: folders or tags, the first known one counts
function S.sort_in(name, synth, hints)
  local k
  for _, h in ipairs(hints or {}) do
    k = folder_kind(h)
    if k then
      break
    end
  end
  local s = N.match(name)
  local n = s and (synth and SYNTH[s] or SYMBOL[s])
  -- "Kick" in "Percussion"
  if k == "perc" and n == "drums" then
    return n
  end
  if k and not VAGUE[k] then
    return k
  end
  if k then
    return n and FAMILY[n] and n or k
  end
  if s == "synth" or not n and synth then
    n = nil
    for w in name:lower():gmatch("%a+") do
      n = WORDS[w] or n
    end
    n = n or s and "syn_poly"
  end
  if not synth and s then -- "bass" of an orchestra is a string instrument
    if n == "bass" then
      for _, h in ipairs(hints or {}) do
        if h:lower():find("orchest", 1, true) then
          n = "strings"
        end
      end
    end
  end
  return n or synth and "syn_other" or "other"
end
function S.for_symbol(symbol) -- kinds for a track with this symbol, best first
  local a = SYMBOL[symbol]
  if not a then
    return {}
  end
  if symbol == "synth" then
    return { "syn" }
  end
  if symbol == "bass" then
    return { "bass", "syn_bass" }
  elseif symbol == "upright_bass" then
    return { "bass", "strings" }
  end
  return { a }
end

-- small helpers
-- -------------------------------------------------------------------------------------------------------------
local function clean(s)
  return (s:gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", ""))
end
-- gfx and utf8.codes want proper UTF-8
local function legal(s)
  return utf8.len(s) and s or (s:gsub("[\x80-\xFF]", "?"))
end
-- for the search: small letters without accents, however they are written ("Ü" as one character or as U and two dots)
local PLAIN = "aaaaaaaceeeeiiiidnooooo ouuuuyps"
local function fold(s)
  s = s:lower()
  if not s:find("[\x80-\xFF]") then
    return s
  end
  return (
    s:gsub("\xC3([\x80-\xBF])", function(c)
      local n = c:byte() & 31
      return PLAIN:sub(n + 1, n + 1)
    end)
      :gsub("\xCC[\x80-\xBF]", "")
      :gsub("\xCD[\x80-\xAF]", "")
  )
end
S.fold = fold
local function base(p)
  return p:match("[^/\\]+$") or p
end
local function stem(p)
  return (base(p):gsub("%.[^.]*$", ""))
end
local function dir(p)
  return p:match("^(.*)[/\\]") or ""
end
local SHORT = {
  SEC = "Section",
  SOLO = "Solo",
  KS = "Keyswitch",
  FEMALE = "Female",
  MALE = "Male",
  MIXED = "Mixed",
}
-- "1st-violin-SEC-pizzicato" -> "1st Violin Section Pizzicato"; names with spaces stay as they are
function S.nice(s)
  s = clean(legal(s))
  if s:match("^%l+$") then
    return (s:gsub("^%l", string.upper))
  end
  if s:find(" ") or not s:find("%a[-_]%a") then
    return s
  end
  return clean((s:gsub("[-_]+", " "):gsub("[^ ]+", function(w)
    return SHORT[w] or w:gsub("^%l", string.upper)
  end)))
end
local function read(path, most, from)
  local f = io.open(path, "rb")
  if not f then
    return nil
  end
  -- 64 MB: no patch is that large
  if not most then
    local n = f:seek("end")
    if not n or n > 1 << 26 then
      f:close()
      return nil
    end
    f:seek("set")
  end
  if from then
    f:seek("set", from)
  end
  local s = f:read(most or "a")
  f:close()
  return s
end
local function write(name, s) -- into the data folder, whole or not at all
  r.RecursiveCreateDirectory(DATA:sub(1, -2), 0)
  local f = io.open(DATA .. name .. ".tmp", "wb")
  if not f then
    return false
  end
  local ok = f:write(s) and f:close()
  return ok and os.rename(DATA .. name .. ".tmp", DATA .. name) or false
end
-- a list that is there but cannot be read must not be written anew: everything in it would be gone
-- 2: there is no such file yet
local function safe(name)
  local f, _, code = io.open(DATA .. name, "rb")
  if f then
    f:close()
  end
  return f ~= nil or code == 2
end
local function lines(name)
  local o = {}
  for l in (read(DATA .. name) or ""):gmatch("[^\n]+") do
    o[#o + 1] = l
  end
  return o
end
local function is_dir(p)
  return r.EnumerateFiles(p, 0) ~= nil or r.EnumerateSubdirectories(p, 0) ~= nil
end

-- base64
local A64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local E2, D2 = {}, {}
for i = 0, 4095 do
  local s = A64:sub(i // 64 + 1, i // 64 + 1) .. A64:sub(i % 64 + 1, i % 64 + 1)
  E2[i] = s
  D2[s] = i
end
function S.encode(s)
  local o, k, n = {}, 0, #s // 3 * 3
  for i = 1, n, 3 do
    local a, b, c = s:byte(i, i + 2)
    o[k + 1] = E2[a << 4 | b >> 4]
    o[k + 2] = E2[(b & 15) << 8 | c]
    k = k + 2
  end
  if #s - n == 1 then
    o[k + 1] = E2[s:byte(-1) << 4] .. "=="
  elseif #s - n == 2 then
    local a, b = s:byte(-2, -1)
    o[k + 1] = E2[a << 4 | b >> 4] .. E2[(b & 15) << 8]:sub(1, 1) .. "="
  end
  return table.concat(o)
end
function S.decode(s, most) -- most: only about the first so many bytes
  if most then
    s = s:sub(1, (most + 2) // 3 * 4)
  end
  s = s:gsub("=+$", "")
  local o, k, n, char = {}, 0, #s // 4 * 4, string.char
  for i = 1, n, 4 do
    local a, b = D2[s:sub(i, i + 1)], D2[s:sub(i + 2, i + 3)]
    if not a or not b then
      return nil
    end
    k = k + 1
    o[k] = char(a >> 4, (a & 15) << 4 | b >> 8, b & 255)
  end
  local rest = s:sub(n + 1)
  if #rest >= 2 then
    local v = (D2[rest:sub(1, 2)] or 0) << 12 | (#rest == 3 and D2[rest:sub(3, 3) .. "A"] or 0)
    o[k + 1] = #rest == 2 and char(v >> 16) or char(v >> 16, v >> 8 & 255)
  end
  return table.concat(o)
end

-- instruments
-- ----------------------------------------------------------------------------------------------------------------
-- the installed VST3 with this short name: {name = as REAPER adds it, ident}
local vst3
local function instrument(short)
  if not vst3 then
    vst3 = {}
    local i = 0
    while true do
      local ok, name, ident = r.EnumInstalledFX(i)
      if not ok then
        break
      end
      i = i + 1
      local s, _, kind, inst = P.parse(name)
      if kind == "VST3" and inst and not vst3[s] then
        vst3[s] = { name = name, ident = ident, short = s }
      end
    end
  end
  return vst3[short]
end
S.instrument = instrument
-- "/x/sfizz.vst3<1110523426{E8..." -> "sfizz.vst3", "1110523426"
local function ident(s)
  local f, id = s:match("^(.-)<(%d+)")
  f = base((f or s):gsub("{.*$", ""))
  return f, id
end
-- plug-in i of the track is the one with this ident
local function is_plugin(t, i, id)
  local _, a = r.TrackFX_GetNamedConfigParm(t, i, "fx_ident")
  if not a or a == "" then
    return false
  end
  local f1, n1 = ident(a)
  local f2, n2 = ident(id)
  return f1 == f2 and (not n1 or not n2 or n1 == n2)
end
local function get(t, i)
  local ok, s = r.TrackFX_GetNamedConfigParm(t, i, "vst_chunk")
  return ok and s ~= "" and s or nil
end
local function set(t, i, s)
  return r.TrackFX_SetNamedConfigParm(t, i, "vst_chunk", s)
end
-- the state itself
local function inner(s)
  local b = s and S.decode(s)
  if not b or #b < 8 then
    return nil
  end
  local n = string.unpack("<I4", b)
  return b:sub(9, 8 + n)
end
local function wrap(b, window)
  return S.encode(
    string.pack("<I4I4", #b, 1)
      .. b
      .. string.pack("<I4I4", window and #window or 0, 0)
      .. (window or "")
  )
end
-- its first bytes
local function head(t, i, n)
  local s = get(t, i)
  s = s and S.decode(s, n)
  return s and s:sub(9)
end
local function unxml(s)
  return (
    s:gsub("&(#?x?%w+);", function(e)
      local n = e:match("^#(%d+)$") or e:match("^#x(%x+)$") and tonumber(e:sub(3), 16)
      return n and utf8.char(math.min(tonumber(n), 0x10FFFF))
        or ({ lt = "<", gt = ">", quot = '"', apos = "'", amp = "&" })[e]
    end)
  )
end
local function xml(s)
  return (
    s:gsub(
      "[&<>\"']",
      { ["&"] = "&amp;", ["<"] = "&lt;", [">"] = "&gt;", ['"'] = "&quot;", ["'"] = "&apos;" }
    )
  )
end

-- One entry for each kind of file:
-- plug(e): short name of the plug-in; read(e): the file, or nil and why not; put(t, i, data, e):
-- loads it into plug-in i;
--   label(t, i): the name the plug-in shows now; want(data, e): the name it has to show after loading
local K = {}
S.KINDS = K
local function meta(s)
  local m = s:match("<meta ([^>]*)")
  local n = m and (m:match('name="([^"]*)"') or m:match("name='([^']*)'"))
  return n and unxml(n)
end
-- REAPER's audio goes on meanwhile
local function rest(seconds)
  local till = r.time_precise() + seconds
  repeat
  until r.time_precise() >= till
end
-- Two plug-ins do not bear it to be changed while they play. Surge XT takes a patch in in the
-- thread of the audio, and REAPER crashes when somebody reads its state at
-- that moment (5 of 6 test runs with 150 sounds; REAPER reads it itself for the undo step).
-- DecentSampler may never come back from its audio thread. An instance
-- that has not played yet takes everything at once. So the plug-in is bypassed, started anew in its
-- place (offline and online: slot, envelopes and window stay)
-- and plays again when the sound is in.
local function set_anew(t, i, s)
  r.TrackFX_SetEnabled(t, i, false)
  r.TrackFX_SetOffline(t, i, true)
  r.TrackFX_SetOffline(t, i, false)
  local ok = set(t, i, s)
  r.TrackFX_SetEnabled(t, i, true)
  return ok
end
K.surge = {
  anew = true,
  plug = function()
    return "Surge XT"
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    if
      s:sub(1, 4) ~= "CcnK"
      or s:sub(9, 12) ~= "FPCh"
      or s:sub(17, 20) ~= "cjs3"
      or s:sub(61, 64) ~= "sub3"
      or not meta(s:sub(61, 6060))
    then
      return nil, "This is no patch of Surge XT."
    end
    return s:sub(61)
  end,
  put = function(t, i, s)
    return set_anew(t, i, wrap(s))
  end,
  label = function(t, i)
    return meta(head(t, i, 1500) or "")
  end,
  want = function(s)
    return meta(s:sub(1, 6000))
  end,
}

-- DecentSampler keeps the whole preset in its state, with a few attributes of its own, among them
-- the folder of the samples
-- the first tag that is no comment: where it begins and ends
local function root(s)
  local p = 1
  while true do
    local a = s:find("<[!%a]", p)
    if not a then
      return nil
    end
    if s:sub(a, a + 3) == "<!--" then
      local _, z = s:find("-->", a, true)
      if not z then
        return nil
      end
      p = z + 1
    elseif s:sub(a + 1, a + 1) == "!" then
      p = a + 2
    else
      local z = s:find(">", a, true)
      if not z or not s:sub(a, z):match("^<DecentSampler[%s>]") or s:sub(z - 1, z - 1) == "/" then
        return nil
      end
      return a, z
    end
  end
end
-- Presets whose notes switch groups on and off (key switches) damage the memory of DecentSampler
-- 1.49 when another one follows: REAPER crashed within 15 changes.
-- They are not in the list.
local SWITCHES = "<note%s"
K.ds = {
  anew = true,
  plug = function()
    return "DecentSampler"
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    local a, z = root(s)
    if not a then
      return nil, "This is no preset of DecentSampler."
    end
    local n, there, first = 0, false, nil -- are its samples there? The first few tell
    for p in s:gmatch('<sample%s[^>]-path="([^"]*)"') do
      p = unxml(p):gsub("\\", "/")
      local f = p:match("^/") and p or dir(e.path) .. "/" .. p
      n = n + 1
      first = first or p
      if r.file_exists(f) then
        there = true
      end
      if there or n >= 5 then
        break
      end
    end
    if n > 0 and not there then
      return nil, "Its samples are missing: " .. first
    end
    return { before = s:sub(1, a - 1), own = s:sub(a, z), rest = s:sub(z + 1) }
  end,
  put = function(t, i, s, e, was)
    local b = inner(was or get(t, i))
    local x = b and b:sub(1, 4) == "VC2!" and b:match("^<%?xml.-<DecentSampler([^>]*)>", 9)
    if not x then
      return false
    end
    local new = {
      _presetName = stem(e.path),
      _samplePath = dir(e.path),
      _libraryUrl = "",
      _libraryCanonicalUrl = "",
      _libraryBookmark = "",
    }
    local o = {}
    for k, v in s.own:gmatch('([%w_:.-]+)%s*=%s*"([^"]*)"') do
      if k:sub(1, 1) ~= "_" then
        o[#o + 1] = k .. '="' .. v .. '"'
      end
    end
    -- volume, tuning, velocity curve of the user
    for k, v in x:gmatch('([%w_:.-]+)%s*=%s*"([^"]*)"') do
      if k:sub(1, 1) == "_" and not new[k] then
        o[#o + 1] = k .. '="' .. v .. '"'
      end
    end
    for k, v in pairs(new) do
      o[#o + 1] = k .. '="' .. xml(v) .. '"'
    end
    x = s.before .. "<DecentSampler " .. table.concat(o, " ") .. ">" .. s.rest
    return set_anew(t, i, wrap("VC2!" .. string.pack("<I4", #x) .. x .. "\0"))
  end,
  label = function(t, i)
    local n = (head(t, i, 4000) or ""):match('_presetName="([^"]*)"')
    return n and unxml(n)
  end,
  want = function(_, e)
    return stem(e.path)
  end,
}

-- sfizz: u64 5, length and path of the file, then settings: volume, voices, oversampling, preload,
-- tuning ... and at the end the values of the controllers
K.sfz = {
  plug = function()
    return "sfizz"
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    if not s:find("<region>", 1, true) and not s:find("#include", 1, true) then
      return nil, "There is no sound in this file."
    end
    return s
  end,
  put = function(t, i, _, e)
    local b = inner(get(t, i))
    if not b or #b < 20 then
      return false
    end
    local v, old, p = string.unpack("<I8s4", b)
    local rest = b:sub(p)
    -- controllers of the last instrument must not stay: the file brings its own
    if v == 5 and #rest > 60 then
      local ok, q = pcall(function()
        local _, _, _, _, _, _, _, n = string.unpack("<fi4i4i4s4i4f", rest)
        return n
      end)
      if ok and q and #rest >= q + 4 + 16 + 1 + 4 + 3 then
        -- stretch, four qualities, a switch, last key switch
        local c = q + 4 + 16 + 1 + 4
        local n = string.unpack("<I4", rest, c)
        if #rest == c + 3 + 6 * n then
          rest = rest:sub(1, c - 1) .. string.pack("<I4", 0)
        end
      end
    end
    return set(t, i, wrap(string.pack("<I8s4", v, e.path .. "\0") .. rest))
  end,
  label = function(t, i)
    local b = head(t, i, 4300)
    if not b or #b < 12 then
      return nil
    end
    local n = string.unpack("<I4", b, 9)
    return n > 1 and n < 4200 and stem(b:sub(13, 11 + n)) or nil
  end,
  want = function(_, e)
    return stem(e.path)
  end,
}

-- Dexed: a cartridge is 32 voices. The state takes the cartridge, the voice is then chosen like a
-- preset, which also sets all knobs
local function voices(s) -- names of the voices, nil when it is no cartridge
  if not s or #s < 4102 or s:sub(1, 2) ~= "\xF0\x43" or s:sub(4, 6) ~= "\x09\x20\x00" then
    return nil
  end
  local o = {}
  -- as Dexed shows them
  for n = 0, 31 do
    o[n + 1] = clean(
      (
        s:sub(6 + 128 * n + 119, 6 + 128 * n + 128)
          :gsub("\\", "Y")
          :gsub("~", ">")
          :gsub("\x7F", "<")
          :gsub("[^\x20-\x7E]", " ")
      )
    )
  end
  return o
end
S.voices = voices
K.dexed = {
  plug = function()
    return "Dexed"
  end,
  read = function(e)
    local s = read(e.path, 4200)
    if not s then
      return nil
    end
    if not voices(s) then
      return nil, "This is no cartridge with 32 voices."
    end
    return s
  end,
  put = function(t, i, s, e)
    local b = inner(get(t, i))
    if not b or b:sub(1, 4) ~= "VC2!" then
      return false
    end
    local n = string.unpack("<I4", b, 5)
    local x = b:sub(9, 8 + n)
    local a, z = x:find("<cartridge [^>]*/>")
    if not a then
      return false
    end
    s = s:sub(1, 4104)
    if #s < 4104 then
      s = s .. ("\0"):rep(4103 - #s) .. "\xF7"
    end
    x = x:sub(1, a - 1)
      .. ('<cartridge program="%d" voiceName="" sysex="%s"/>'):format((e.n + 1) % 32, S.encode(s))
      .. x:sub(z + 1)
    return set(t, i, wrap("VC2!" .. string.pack("<I4", #x) .. x .. b:sub(9 + n)))
      and r.TrackFX_SetPresetByIndex(t, i, e.n)
      and r.TrackFX_GetPresetIndex(t, i) == e.n
  end,
  label = function(t, i)
    local _, n = r.TrackFX_GetPreset(t, i, "")
    return n and clean((n:gsub("[^\x20-\x7E]", " ")))
  end,
  want = function(s, e)
    return voices(s)[e.n + 1]
  end,
}

-- Vital: the file is what the state contains, in a frame from VST2 times
K.vital = {
  plug = function()
    return "Vital"
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    if not s:match("^%s*{") or not s:find('"settings"', 1, true) then
      return nil, "This is no preset of Vital."
    end
    return s
  end,
  put = function(t, i, s, e)
    local name = stem(e.path):gsub('[%c"\\]', " ")
    local n
    s, n = s:gsub('("preset_name"%s*:%s*)"[^"]*"', function(a)
      return a .. '"' .. name .. '"'
    end, 1)
    if n == 0 then
      s = s:gsub("{", function()
        return '{"preset_name":"' .. name .. '",'
      end, 1)
    end
    s = s .. "\0"
    local bank = "FBCh"
      .. string.pack(">I4c4I4I4", 2, "Vita", 0x10604, 0)
      .. ("\0"):rep(128)
      .. string.pack(">I4", #s)
      .. s
    return set(
      t,
      i,
      wrap("VstW" .. string.pack(">I4I4I4", 8, 1, 0) .. "CcnK" .. string.pack(">I4", #bank) .. bank)
    )
  end,
  label = function(t, i)
    return (head(t, i, 9000) or ""):match('"preset_name"%s*:%s*"([^"]*)"')
  end,
  want = function(_, e)
    return (stem(e.path):gsub('[%c"\\]', " "))
  end,
}

-- u-he: the state is the name in a first line and then the file, once for the sound and once for
-- the window. They know their own presets and may
-- show another name than that of the file ("BT Drippings"), so the settings themselves are
-- compared: over 94 % of the lines are the same after loading (the rest are
-- numbers of windows and lists), at most 79 % between two presets
local function values(s)
  local o, part = {}, ""
  for l in s:gmatch("[^\r\n]+") do
    if l:sub(1, 4) == "#cm=" then
      part = l
    elseif l:match("^[%w_]+=") then
      o[part .. "\n" .. l] = true
    end
  end
  return o
end
K.uhe = {
  agrees = function(t, i, s)
    local a, b, n, same = values(s), values(inner(get(t, i)) or ""), 0, 0
    for l in pairs(a) do
      n = n + 1
      if b[l] then
        same = same + 1
      end
    end
    return n > 20 and same / n > 0.9
  end,
  plug = function(e)
    return e.product
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    if s:match("#AM=([^\r\n]*)") ~= e.product then
      return nil, "This is no preset of " .. e.product .. "."
    end
    return (s:gsub("%z+$", ""))
  end,
  put = function(t, i, s, e)
    s = "#pgm="
      .. base(e.path):gsub("%c", " ")
      .. "\n"
      .. s
      .. (s:sub(-1) == "\n" and "" or "\n")
      .. "\0\0"
    return set(t, i, wrap(s, s))
  end,
  label = function(t, i)
    local n = (head(t, i, 600) or ""):match("^#pgm=([^\r\n]*)")
    return n and stem(n)
  end,
  want = function(_, e)
    return stem(e.path:gsub("%c", " "))
  end,
}

-- Six Sines: the state is the file
K.six = {
  plug = function()
    return "Six Sines"
  end,
  read = function(e)
    local s = read(e.path)
    if not s then
      return nil
    end
    if not s:match("<patch%s[^>]*six%-sines") then
      return nil, "This is no patch of Six Sines."
    end
    return (s:gsub("%z+$", ""))
  end,
  put = function(t, i, s)
    return set(t, i, wrap(s .. "\0"))
  end,
  label = function(t, i)
    local n = (head(t, i, 1500) or ""):match('<patch [^>]-name="([^"]*)"')
    return n and unxml(n)
  end,
  want = function(s)
    local n = s:match('<patch [^>]-name="([^"]*)"')
    return n and unxml(n)
  end,
}

-- the instrument itself, or one of the presets that REAPER keeps for it (e.preset)
K.plugin = {
  read = function()
    return true
  end,
  put = function(t, i, _, e)
    return not e.preset or r.TrackFX_SetPreset(t, i, e.preset)
  end,
  label = function(t, i)
    local ok, n = r.TrackFX_GetPreset(t, i, "")
    return ok and n or nil
  end,
  want = function(_, e)
    return e.preset
  end,
}
local function kind_of(t, i) -- which of our kinds plug-in i belongs to
  local _, a = r.TrackFX_GetNamedConfigParm(t, i, "fx_ident")
  if not a or not a:find(".vst3", 1, true) then
    return nil
  end
  local f = ident(a)
  for k, n in pairs({
    surge = "Surge XT",
    ds = "DecentSampler",
    sfz = "sfizz",
    dexed = "Dexed",
    vital = "Vital",
    six = "Six Sines",
  }) do
    local p = instrument(n)
    if p and is_plugin(t, i, p.ident) then
      return k
    end
  end
  for _, q in ipairs(S.roots()) do
    if q[2] == "uhe" and r.EnumerateSubdirectories(q[1] .. "/" .. f:gsub("%.vst3$", ""), 0) then
      return "uhe"
    end
  end
end

-- finding the sounds
-- -----------------------------------------------------------------------------------------------------------
-- A sound: {kind, name, path, n (voice of a cartridge, from 0), cat, by (author or library), id,
-- low (text for the search)}
-- what tells sounds of the same name apart: {[id] = text}. The plug-in, when that is enough; else
-- who made it or its bank, else its folder, else both
function S.tell_apart(list)
  local by, o = {}, {}
  for _, e in ipairs(list) do
    if e.kind then
      local l = by[e.name]
      if l then
        l[#l + 1] = e
      else
        by[e.name] = { e }
      end
    end
  end
  local folder = function(e)
    return legal(clean(base(dir(e.path))))
  end
  local ways = {
    function(e)
      return S.plug_name(e)
    end,
    function(e)
      return e.by or ""
    end,
    folder,
    function(e)
      return (e.by or "") .. " / " .. folder(e)
    end,
  }
  for _, l in pairs(by) do
    if #l > 1 then
      local best, most
      for i, way in ipairs(ways) do
        local seen, n = {}, 0
        for _, e in ipairs(l) do
          local w = way(e)
          if w ~= "" and not seen[w] then
            seen[w] = true
            n = n + 1
          end
        end
        if not most or n > most then
          best, most = i, n
        end
      end
      if best > 1 then
        for _, e in ipairs(l) do
          local w = ways[best](e)
          if w ~= "" then
            o[e.id] = w
          end
        end
      end
    end
  end
  return o
end
local function plug_name(e)
  return e.kind == "plugin" and e.plug.short or K[e.kind].plug(e)
end
S.plug_name = plug_name
local function finish(e)
  e.id = e.kind
    .. "|"
    .. e.path
    .. (e.n and "#" .. e.n or "")
    .. (e.preset and "#" .. e.preset or "")
  if e.name == "" then
    e.name = "?"
  end
  local c = CAT[e.cat] or CAT.other
  e.low = fold(
    e.name
      .. " "
      .. c.title
      .. " "
      .. (c.parent and CAT[c.parent].title or "")
      .. " "
      .. plug_name(e)
      .. " "
      .. (e.by or "")
  )
  return e
end
-- the user's folder for documents may have another name
local function documents()
  if S.os ~= "linux" then
    return HOME .. "/Documents"
  end
  local d = (read(HOME .. "/.config/user-dirs.dirs", 5000) or ""):match(
    '\nXDG_DOCUMENTS_DIR="([^"\n]*)"'
  )
  d = d and d:gsub("^%$HOME", function()
    return HOME
  end)
  return d and d:sub(1, 1) == "/" and #d > 1 and d ~= HOME .. "/" and d or HOME .. "/Documents"
end
-- folders with sounds: {path, how it is arranged}. All of them may be missing
function S.roots()
  local data, doc = os.getenv("XDG_DATA_HOME") or "", documents()
  if data == "" then
    data = HOME .. "/.local/share"
  end
  local o = {}
  local function add(p, how)
    for _, q in ipairs(o) do
      if q[1] == p then
        return
      end
    end
    o[#o + 1] = { p, how }
  end
  -- from the manuals of the plug-ins, not tried with the real ones yet
  if S.os ~= "linux" then
    local mac = S.os == "mac"
    local app = mac and HOME .. "/Library/Application Support"
      or S.slash(os.getenv("APPDATA") or "")
    local all = mac and "/Library/Application Support" or S.slash(os.getenv("ProgramData") or "")
    for _, p in ipairs({ all, app, S.slash(os.getenv("LOCALAPPDATA") or "") }) do
      if p ~= "" then
        add(p .. "/Surge XT/patches_factory", "factory")
        add(p .. "/Surge XT/patches_3rdparty", "author")
      end
    end
    add(doc .. "/Surge XT/Patches", "user")
    add(app .. "/DigitalSuburban/Dexed/Cartridges")
    if mac then
      add(HOME .. "/Library/Audio/Presets/u-he", "uhe")
      add("/Library/Audio/Presets/u-he", "uhe")
    else
      add(doc .. "/u-he", "uhe")
    end
    add((mac and HOME .. "/Music" or doc) .. "/Vital")
    add(doc .. "/SixSines")
    add(HOME .. "/Samples")
    add(doc .. "/SFZ instruments")
    add(app .. "/DecentSampler/Sample Libraries")
    for _, p in ipairs(S.folders()) do
      add(p)
    end
    return o
  end
  for _, p in ipairs({ data, "/usr/share", "/usr/local/share" }) do
    add(p .. "/surge-xt/patches_factory", "factory")
    add(p .. "/surge-xt/patches_3rdparty", "author")
  end
  add(doc .. "/Surge XT/Patches", "user")
  add(data .. "/DigitalSuburban/Dexed/Cartridges")
  add(HOME .. "/.u-he", "uhe")
  add(HOME .. "/.vital")
  add(data .. "/vital")
  add(HOME .. "/Music/Vital")
  add(doc .. "/SixSines")
  add(HOME .. "/Samples")
  add(doc .. "/SFZ instruments")
  add(HOME .. "/.config/DecentSampler/Sample Libraries")
  for _, p in ipairs(S.folders()) do
    add(p)
  end
  return o
end
function S.folders()
  local o = {}
  for _, l in ipairs(lines("folders.txt")) do
    l = S.slash(l):gsub("/+$", "")
    if S.absolute(l) then
      o[#o + 1] = l
    end
  end
  return o
end
function S.set_folders(l)
  return safe("folders.txt")
    and write("folders.txt", table.concat(l, "\n") .. (#l > 0 and "\n" or ""))
end

-- by file type: (path, folders below the root as a list, how, root) -> sounds
local READERS = {}
local function first(l, a)
  return l[a] and legal(clean(l[a])) or nil
end
READERS.fxp = function(path, below, how, root, out)
  if how ~= "factory" and how ~= "author" then
    local s = read(path, 64)
    if not s or s:sub(17, 20) ~= "cjs3" then
      return
    end
  end
  local name, at = clean(legal(stem(path))), how == "author" and 2 or 1
  local hints = {}
  for i = #below, at, -1 do
    hints[#hints + 1] = below[i]
  end
  out({
    kind = "surge",
    name = name,
    path = path,
    by = how == "factory" and "Factory"
      or how == "author" and first(below, 1)
      or how == "user" and "User"
      or legal(base(root)),
    cat = S.sort_in(name, true, hints),
  })
end
local function library(path, below, root)
  return legal(clean(below[1] or base(root)))
end
READERS.dspreset = function(path, below, _, root, out)
  if path:lower():match("%.dspreset$") and (read(path) or ""):find(SWITCHES) then
    return
  end
  local name, lib = S.nice(stem(path)), library(path, below, root)
  local hints = {}
  for i = #below, 1, -1 do
    hints[#hints + 1] = below[i]
  end
  hints[#hints + 1] = base(root)
  out({ kind = "ds", name = name, path = path, by = lib, cat = S.sort_in(name, false, hints) })
  local e = out.last
  if e.cat == "other" then
    e.cat = S.sort_in(lib, false)
  end
end
READERS.sfz = function(path, below, how, root, out)
  -- parts of an instrument
  for _, d in ipairs(below) do
    d = d:lower()
    if d == "data" or d == "includes" or d == "include" or d == "modules" or d == "mappings" then
      return
    end
  end
  READERS.dspreset(path, below, how, root, out)
  out.last.kind = "sfz"
end
READERS.syx = function(path, _, _, _, out)
  local v = voices(read(path, 4200))
  if not v then
    return
  end
  for i, n in ipairs(v) do
    if n ~= "" and n:upper() ~= "INIT VOICE" then
      out({
        kind = "dexed",
        name = n,
        path = path,
        n = i - 1,
        by = clean(legal(stem(path):gsub("_", " "))),
        cat = S.sort_in(n, true),
      })
    end
  end
end
READERS.vital = function(path, below, _, _, out)
  local name = clean(legal(stem(path)))
  local style = (read(path, 6000) or ""):match('"preset_style"%s*:%s*"([^"]*)"')
  local hints = { style or "" }
  for i = #below, 1, -1 do
    hints[#hints + 1] = below[i]
  end
  out({
    kind = "vital",
    name = name,
    path = path,
    by = first(below, 1) or "",
    cat = S.sort_in(name, true, hints),
  })
end
READERS.h2p = function(path, below, how, _, out)
  -- .u-he/Diva/Presets/Diva/1 BASS; "Modules" of Hive are no sounds
  if how ~= "uhe" or below[2] ~= "Presets" and below[2] ~= "UserPresets" then
    return
  end
  local s = read(path, 1200) or ""
  local tags = s:match("[\r\n]Categories:%s*[\r\n]+'([^'\r\n]*)")
  local hints = {}
  for g in (tags or ""):gmatch("[^,]+") do
    hints[#hints + 1] = clean(g)
  end
  for i = #below, 3, -1 do
    hints[#hints + 1] = below[i]
  end
  local name = clean(legal(stem(path)))
  local author = s:match("[\r\n]Author:%s*[\r\n]+'([^'\r\n]*)")
  out({
    kind = "uhe",
    product = below[1],
    name = name,
    path = path,
    by = author and author ~= "" and clean(legal(author)) or "u-he",
    cat = S.sort_in(name, true, hints),
  })
end
READERS.sxsnp = function(path, below, _, _, out)
  local name = clean(legal(stem(path)))
  local hints = {}
  for i = #below, 1, -1 do
    hints[#hints + 1] = below[i]
  end
  out({
    kind = "six",
    name = name,
    path = path,
    by = first(below, 1) or "User",
    cat = S.sort_in(name, true, hints),
  })
end
-- the instruments themselves, and the presets that REAPER saved for them
local WORDS_IN = {
  { "sampl", "other" },
  { "sfizz", "other" },
  { "synth", "other" },
  { "reasyndr", "drums" },
  { "drum", "drums" },
  { "b_synth", "organ" },
  { "setbfree", "organ" },
}
-- a cello is a string instrument, a synthesizer can be anything
function S.instrument_kind(short)
  local s = short:lower()
  for _, w in ipairs(WORDS_IN) do
    if s:find(w[1], 1, true) then
      return w[2]
    end
  end
  local n = N.match(short)
  n = n and SYMBOL[n]
  return n == "bass" and s:find("double", 1, true) and "strings"
    or n and FAMILY[n] and n
    or n == "bass" and n
    or "other"
end
local function preset_file(id) -- where REAPER keeps the presets of a plug-in
  local f, n = ident(id)
  local kind = f:match("%.(vst3)$") or f:match("%.(vst)%.so$") or f:match("%.(clap)$")
  if not kind then
    return nil
  end
  return r.GetResourcePath()
    .. "/presets/"
    .. kind
    .. "-"
    .. f:gsub("%.vst3$", ""):gsub("%.vst%.so$", ""):gsub("%.clap$", "")
    .. (n and "-" .. n or "")
    .. ".ini"
end
local function add_plugins(out)
  for _, e in ipairs(P.all(true)) do
    if e.instrument then
      local cat = S.instrument_kind(e.short)
      out({
        kind = "plugin",
        name = e.short,
        path = e.ident,
        plug = { name = e.name, ident = e.ident, short = e.short },
        by = e.vendor,
        cat = cat,
      })
      local file = preset_file(e.ident)
      local text = file and read(file)
      if text then
        local n = 0
        for name in text:gmatch("\nName=([^\r\n]+)") do
          if #name < 200 then
            n = n + 1
            out({
              kind = "plugin",
              name = clean(legal(name)),
              preset = name,
              path = e.ident,
              plug = { name = e.name, ident = e.ident, short = e.short },
              by = "REAPER preset",
              cat = S.sort_in(name, cat == "other", {}),
            })
          end
          if n > 2000 then
            break
          end
        end
      end
    end
  end
end

local job -- the search that is going on: {co, list, files}
-- all sounds; the number goes up when the list has changed
S.list, S.version = {}, 0
local by_id = {}
local pause = coroutine.yield -- everything below runs in small steps, see S.step
local function before(a, b)
  if a.sort ~= b.sort then
    return a.sort < b.sort
  end
  return a.id < b.id
end
local function merge(a, b)
  local o, i, j, n = {}, 1, 1, #a + #b
  for k = 1, n do
    local x, y = a[i], b[j]
    if y == nil or x and before(x, y) then
      o[k] = x
      i = i + 1
    else
      o[k] = y
      j = j + 1
    end
    if k % 1000 == 0 then
      pause()
    end
  end
  return o
end
local function sorted(list)
  for i, e in ipairs(list) do
    e.sort = e.name:lower():gsub("%d+", function(d)
      return ("%06d"):format(math.min(999999, tonumber(d)))
    end)
    if i % 200 == 0 then
      pause()
    end
  end
  local runs = {}
  for i = 1, #list, 400 do
    local l = table.move(list, i, math.min(i + 399, #list), 1, {})
    table.sort(l, before)
    runs[#runs + 1] = l
    pause()
  end
  while #runs > 1 do
    local o = {}
    for i = 1, #runs, 2 do
      o[#o + 1] = runs[i + 1] and merge(runs[i], runs[i + 1]) or runs[i]
    end
    runs = o
  end
  return runs[1] or {}
end
local function use(list)
  local ids = {}
  for i, e in ipairs(list) do
    ids[e.id] = e
    if i % 1000 == 0 then
      pause()
    end
  end
  S.list, S.version, by_id = list, S.version + 1, ids
end
function S.find(id)
  return by_id[id]
end
-- the list of the last time, one line for each sound: ready at once, and the search in the
-- background finds out what has changed
local HEAD = "ReaPertinoSounds 1"
local function save(list)
  local o = { HEAD }
  for i, e in ipairs(list) do
    if e.kind ~= "plugin" then
      o[#o + 1] = table.concat(
        { e.kind, e.cat, e.name, e.by or "", e.n or "", e.product or "", e.path },
        "\t"
      )
    end
    if i % 300 == 0 then
      pause()
    end
  end
  write("sounds.txt", table.concat(o, "\n") .. "\n")
end
local function collector(list, done)
  return setmetatable({}, {
    __call = function(o, e)
      o.last = e
      list[#list + 1] = done and finish(e) or e
    end,
  })
end
local function cached()
  local s = read(DATA .. "sounds.txt")
  if not s or s:sub(1, #HEAD + 1) ~= HEAD .. "\n" then
    return
  end
  local list, i = {}, 0
  for l in s:gmatch("[^\n]+") do
    local kind, cat, name, by, n, product, path =
      l:match("^(%w+)\t([%w_]+)\t([^\t]+)\t([^\t]*)\t(%d*)\t([^\t]*)\t(/.+)$")
    if
      kind
      and K[kind]
      and kind ~= "plugin"
      and CAT[cat]
      and (kind ~= "uhe" or product ~= "")
      and (kind ~= "dexed" or n ~= "")
    then
      local e = {
        kind = kind,
        cat = cat,
        name = legal(name),
        by = legal(by),
        n = tonumber(n),
        product = product ~= "" and product or nil,
        path = path,
      }
      if instrument(K[kind].plug(e)) then
        list[#list + 1] = finish(e)
      end
    end
    i = i + 1
    if i % 50 == 0 then
      pause()
    end
  end
  local own = {}
  add_plugins(collector(own, true))
  pause()
  for _, e in ipairs(own) do
    list[#list + 1] = e
  end
  use(sorted(list))
end
-- starts to look for all sounds. S.step does the work, a few milliseconds at a time. quick: show
-- the list of the last time first
function S.scan(quick)
  vst3 = nil
  local list, seen = {}, {}
  local out = collector(list)
  local n = { files = 0 }
  local function walk(root, how, path, below, depth, above)
    if depth > 9 or n.files > 60000 then
      return
    end
    -- forget what REAPER remembers
    r.EnumerateFiles(path, -1)
    r.EnumerateSubdirectories(path, -1)
    local i, look =
      0,
      (r.EnumerateFiles(path, 0) or "")
        .. "\n"
        .. (r.EnumerateSubdirectories(path, 0) or "")
        .. "\n"
        .. (r.EnumerateSubdirectories(path, 1) or "")
    -- the same as a folder above it: a link that leads back
    if above[look] and (r.EnumerateFiles(path, 0) or r.EnumerateSubdirectories(path, 1)) then
      return
    end
    above = setmetatable({ [look] = true }, { __index = above })
    while true do
      local f = r.EnumerateFiles(path, i)
      if not f then
        break
      end
      i = i + 1
      n.files = n.files + 1
      local type = f:match("%.([%w]+)$")
      local g = type and READERS[type:lower()]
      local p = path .. "/" .. f
      if g and f:sub(1, 1) ~= "." and not f:find("%c") and not seen[p] then
        seen[p] = true
        local from = #list
        g(p, below, how, root, out)
        for q = from + 1, #list do
          finish(list[q])
        end
        pause()
      elseif i % 200 == 0 then
        pause()
      end
    end
    local dirs = {}
    i = 0
    while true do
      local d = r.EnumerateSubdirectories(path, i)
      if not d then
        break
      end
      i = i + 1
      if d:sub(1, 1) ~= "." and not d:find("%c") then
        dirs[#dirs + 1] = d
      end
    end
    pause()
    for _, d in ipairs(dirs) do
      if how ~= "uhe" or depth ~= 1 or d == "Presets" or d == "UserPresets" then
        local b = { table.unpack(below) }
        b[#b + 1] = d
        walk(root, how, path .. "/" .. d, b, depth + 1, above)
      end
    end
  end
  job = {
    files = n,
    co = coroutine.create(function()
      if quick then
        cached()
        pause()
      end
      add_plugins(out)
      for _, e in ipairs(list) do
        finish(e)
      end
      pause()
      for _, q in ipairs(S.roots()) do
        walk(q[1], q[2], q[1], {}, 0, {})
      end
      local have = {}
      local o = {}
      -- no plug-in, no sounds
      for _, e in ipairs(list) do
        if e.kind == "plugin" then
          o[#o + 1] = e
        else
          local p = plug_name(e)
          if have[p] == nil then
            have[p] = instrument(p) ~= nil
          end
          if have[p] then
            o[#o + 1] = e
          end
        end
      end
      pause()
      o = sorted(o)
      local same = #o == #S.list
      if same then
        for i, e in ipairs(o) do
          local q = S.list[i]
          if e.id ~= q.id or e.cat ~= q.cat or e.by ~= q.by then
            same = false
            break
          end
        end
      end
      if not same then
        use(o)
        pause()
        save(o)
      end
    end),
  }
end
function S.scanning()
  return job and job.files.files or nil
end
-- goes on for this long. false when there is nothing to do
function S.step(seconds)
  if not job then
    return false
  end
  local till = r.time_precise() + seconds
  repeat
    local ok, why = coroutine.resume(job.co)
    if not ok then
      job = nil
      S.fault = why
      return false
    end
    if coroutine.status(job.co) == "dead" then
      job = nil
      return false
    end
  until r.time_precise() >= till
  return true
end

-- search
-- ------------------------------------------------------------------------------------------------------------------
-- words in any order, each must be there. Sounds whose name begins with the first word come first,
-- then those with all words in the name
function S.search(list, text)
  local w = {}
  for x in fold(text):gmatch("%S+") do
    w[#w + 1] = x
  end
  if #w == 0 then
    return list
  end
  local a, b, c = {}, {}, {}
  for _, e in ipairs(list) do
    local all, low = true, e.low
    for i = 1, #w do
      if not low:find(w[i], 1, true) then
        all = false
        break
      end
    end
    if all then
      local n = fold(e.name)
      local named = true
      for i = 1, #w do
        if not n:find(w[i], 1, true) then
          named = false
          break
        end
      end
      local o = n:sub(1, #w[1]) == w[1] and named and a or named and b or c
      o[#o + 1] = e
    end
  end
  table.move(b, 1, #b, #a + 1, a)
  table.move(c, 1, #c, #a + 1, a)
  return a
end
function S.inside(cat, e)
  return e.cat == cat or CAT[e.cat] and CAT[e.cat].parent == cat
end

-- favourites: a list of ids
-- -------------------------------------------------------------------------------------------------
local fav
function S.favorites()
  if not fav then
    fav = {}
    for _, l in ipairs(lines("favorites.txt")) do
      fav[l] = true
    end
  end
  return fav
end
function S.set_favorite(id, on)
  if not safe("favorites.txt") then
    return false
  end
  -- read again: another REAPER may have changed it
  fav = nil
  S.favorites()[id] = on or nil
  local o = {}
  for k in pairs(fav) do
    o[#o + 1] = k
  end
  table.sort(o)
  return write("favorites.txt", table.concat(o, "\n") .. (#o > 0 and "\n" or ""))
end

-- the sound of a track
-- --------------------------------------------------------------------------------------------------------
-- What was chosen is kept with the track as "P_EXT:reapertino_sound": id, name and the name that
-- the plug-in showed then. It counts as long as the same plug-in is
-- there and shows the same name: another patch chosen in the plug-in's own window, or another
-- instrument, and it is forgotten.
local MARK = "P_EXT:reapertino_sound"
local function is_instrument(t, i)
  local ok, n = r.TrackFX_GetNamedConfigParm(t, i, "original_name")
  return ok and select(4, P.parse(n))
end
-- the instrument of a track, -1: none. REAPER does not count one that is offline
function S.place(t)
  local i = r.TrackFX_GetInstrument(t)
  if i >= 0 then
    return i
  end
  for n = 0, r.TrackFX_GetCount(t) - 1 do
    if is_instrument(t, n) then
      return n
    end
  end
  return -1
end
-- kind (may be nil) and name that the instrument of this track shows now
function S.playing(t)
  local i = S.place(t)
  if i < 0 then
    return nil
  end
  local k = kind_of(t, i)
  if k then
    return k, K[k].label(t, i), i
  end
  return "plugin", K.plugin.label(t, i), i
end
-- id, name of the sound; id is nil when it did not come from here
function S.current(t)
  local i = S.place(t)
  if i < 0 then
    return nil
  end
  local k, label = S.playing(t)
  local _, s = r.GetSetMediaTrackInfo_String(t, MARK, "", false)
  local id, name, shown, plug = s:match("^([^\n]*)\n([^\n]*)\n([^\n]*)\n([^\n]*)$")
  if id and is_plugin(t, i, plug) and (id:sub(1, 7) == "plugin|" or shown == (label or "")) then
    return id, name
  end
  -- a new Vital or Dexed shows no name
  if label and label ~= "" and k ~= "plugin" then
    return nil, label
  end
  return nil, P.slot_name(t, i)
end
function S.mark(t, e, label, ident_)
  r.GetSetMediaTrackInfo_String(
    t,
    MARK,
    e and table.concat({ e.id, e.name, (label or ""):gsub("\n", " "), ident_ }, "\n") or "",
    true
  )
end

local function window(t, i)
  return r.TrackFX_GetFloatingWindow(t, i) ~= nil
end
local function first_place(t) -- behind the MIDI effects at the top
  local n = 0
  while n < r.TrackFX_GetCount(t) do
    local _, name = r.TrackFX_GetFXName(t, n, "")
    if P.category((P.parse(name)), false) ~= "MIDI" then
      break
    end
    n = n + 1
  end
  return n
end
local function contained(t, i) -- is there an instrument in container i?
  local ok, n = r.TrackFX_GetNamedConfigParm(t, i, "container_count")
  if not ok then
    return false
  end
  for k = 0, (tonumber(n) or 0) - 1 do
    local _, q = r.TrackFX_GetNamedConfigParm(t, i, "container_item." .. k)
    q = tonumber(q)
    if q and (is_instrument(t, q) or contained(t, q)) then
      return true
    end
  end
  return false
end
-- why this track cannot take a sound now, or nil. setting: only what stops a channel strip setting too
function S.why_not(t, setting)
  local no = P.frozen(t)
  if no then
    return no
  end
  -- a new input would cut the recording
  local v = floor(r.GetMediaTrackInfo_Value(t, "I_RECINPUT"))
  if
    r.GetPlayState() & 4 ~= 0
    and r.GetMediaTrackInfo_Value(t, "I_RECARM") == 1
    and (v < 0 or v & 4096 == 0)
  then
    return "This track records audio. Stop the recording first."
  end
  if setting then
    return
  end
  if S.place(t) >= 0 then
    return
  end
  for i = 0, r.TrackFX_GetCount(t) - 1 do
    if contained(t, i) then
      return "The instrument of this track is in a container. Right-click the sound: New Track with Patch."
    end
  end
  -- some instruments let no audio through: the recording would be silent
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local k = r.GetActiveTake(r.GetTrackMediaItem(t, i))
    local s = k and r.GetMediaItemTake_Source(k)
    while s and r.GetMediaSourceParent(s) do
      s = r.GetMediaSourceParent(s)
    end
    local kind = s and r.GetMediaSourceType(s) or ""
    if kind ~= "" and kind ~= "EMPTY" and kind ~= "VIDEOEFFECT" and not kind:find("^MIDI") then
      return "This track has audio regions. Right-click the sound: New Track with Patch."
    end
  end
end
-- puts a sound on a track. true, or false and why; then the track is as it was. The caller makes the undo step
-- a track with an instrument gets all MIDI, unless it has a MIDI input already
function S.listen(t)
  local v = floor(r.GetMediaTrackInfo_Value(t, "I_RECINPUT"))
  if S.place(t) >= 0 and (v < 0 or v & 4096 == 0) then
    r.SetMediaTrackInfo_Value(t, "I_RECINPUT", 4096 | 63 << 5)
  end
end
local load
function S.load(t, e)
  if not t or not r.ValidatePtr2(0, t, "MediaTrack*") then
    return false, "Select a track first."
  end
  if t == r.GetMasterTrack(0) then
    return false, "The stereo output cannot play an instrument. Select a track."
  end
  local no = S.why_not(t)
  if no then
    return false, no
  end
  -- while automation is written, switching the plug-in off and on would write a Bypass curve into the song
  local mode, all = r.GetTrackAutomationMode(t), r.GetGlobalAutomationOverride()
  if mode > 1 then
    r.SetTrackAutomationMode(t, 0)
  end
  if all > 1 then
    r.SetGlobalAutomationOverride(-1)
  end
  local ran, ok, why = pcall(load, t, e)
  if all > 1 then
    r.SetGlobalAutomationOverride(all)
  end
  if mode > 1 then
    r.SetTrackAutomationMode(t, mode)
  end
  if not ran then
    error(ok, 0)
  end
  return ok, why
end
function load(t, e)
  local k = K[e.kind]
  local plug = e.kind == "plugin" and e.plug or instrument(k.plug(e))
  if not plug then
    return false, k.plug(e) .. " is not installed (as VST3)."
  end
  if e.kind ~= "plugin" and not r.file_exists(e.path) then
    return false, "The file is gone: " .. e.path
  end
  local data, why = k.read(e)
  if not data then
    return false, why or "The file cannot be read: " .. e.path
  end
  local want, shown = k.want(data, e), nil
  local i = S.place(t)
  local same = i >= 0 and (e.kind ~= "plugin" or e.preset) and is_plugin(t, i, plug.ident)
  local was = same and get(t, i) or nil
  -- loads and looks whether the plug-in agrees. Some take a moment
  local function put(i)
    if r.TrackFX_GetOffline(t, i) then
      r.TrackFX_SetOffline(t, i, false)
    end
    if not r.TrackFX_GetEnabled(t, i) then
      r.TrackFX_SetEnabled(t, i, true)
    end
    if not k.put(t, i, data, e, was) then
      return false
    end
    if not want then
      return true
    end
    for _, pause_ in ipairs({ 0.06, 0.1, 0.2, 0.4, 0 }) do
      shown = k.label(t, i)
      if shown == want or k.agrees and k.agrees(t, i, data) then
        return true
      end
      rest(pause_)
    end
    return false
  end
  local refused = plug.short .. " did not take this sound."
  if same then
    local on, off = r.TrackFX_GetEnabled(t, i), r.TrackFX_GetOffline(t, i)
    if not put(i) then
      if was then
        (k.anew and set_anew or set)(t, i, was)
      end
      r.TrackFX_SetEnabled(t, i, on)
      r.TrackFX_SetOffline(t, i, off)
      return false, refused
    end
  else
    local n = r.TrackFX_AddByName(t, plug.name, false, -1)
    if n < 0 then
      return false, "REAPER cannot start " .. plug.short .. "."
    end
    if not put(n) then
      r.TrackFX_Delete(t, n)
      return false, refused
    end
    local at, open = i >= 0 and i or first_place(t), i >= 0 and window(t, i)
    if at < n then
      r.TrackFX_CopyToTrack(t, n, t, at, true)
    end
    if i >= 0 then
      r.TrackFX_Delete(t, at + 1)
    end
    if open then
      r.TrackFX_Show(t, at, 3)
    end
    i = at
    S.listen(t)
  end
  S.mark(t, e, shown, plug.ident)
  return true
end
return S
