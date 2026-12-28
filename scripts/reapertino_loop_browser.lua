-- The loops of this computer for the library: finds audio and MIDI files, reads or guesses tempo,
-- key and beats, sorts and filters them, plays them and puts them into
-- the project. Without a window, so that it can be tested alone (tests/test_loops.py); the window
-- is reapertino_panel_library.lua.
--
-- The user's files are only read. The list, the favourites and everything else lie in the data
-- folder of the library. REAPER keeps its waveforms beside an audio file,
-- so the panel reads them through a link in our own folder. A loop that is placed is REAPER's own
-- import: whether the file is copied into the project and where its
-- waveform goes, say REAPER's settings.
--
-- The search itself is one "find" in a process of its own: 50,000 files, folders on a sleeping
-- disk, links in circles and folders without rights never stop REAPER.
-- What is new or changed (size, date) is read afterwards in small steps, the rest comes from the list of the last time.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local S = ... or dofile(HERE .. "reapertino_sounds.lua")
local N = S.names
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local EXT = "ReaPertino"
local HOME = S.home
local DATA = S.data
-- list: all loops, sorted by name; version goes up with every new list
local B = { list = {}, version = 0 }

-- kinds: key, title. The order is the order of the filters
B.KINDS = {
  { "piano", "Piano" },
  { "guitar", "Guitar" },
  { "bass", "Bass" },
  { "drums", "Drums" },
  { "perc", "Percussion" },
  { "synth", "Synth" },
  { "keys", "Keyboard" },
  { "mallet", "Mallets" },
  { "strings", "Strings" },
  { "brass", "Brass" },
  { "winds", "Woodwinds" },
  { "voice", "Voice" },
  { "fx", "Sound Effects" },
}
B.kind = {}
for _, k in ipairs(B.KINDS) do
  B.kind[k[1]] = k[2]
end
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
  organ = "keys",
  bells = "mallet",
  synth = "synth",
  pad = "synth",
  arp = "synth",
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
  fx = "fx",
  noise = "fx",
}
-- keys: 0 to 11 major, 12 to 23 minor (the numbers of the display in the control bar), 24 to 35 only the root is known
local MAJOR, MINOR =
  { "C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B" },
  { "C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B" }
function B.key_name(k)
  return k and (k < 12 and MAJOR[k + 1] or k < 24 and MINOR[k - 11] .. "m" or MAJOR[k - 23]) or ""
end
function B.project_key()
  local _, s = r.GetProjExtState(0, EXT, "key")
  return tonumber(s) or 0
end
-- the major scale with the same notes
local function scale(k)
  return k < 12 and k or k < 24 and (k - 9) % 12 or nil
end
-- semitones from key a to key b, the shorter way: A minor in a project in C major stays as it is
function B.shift(a, b)
  if not a or not b then
    return 0
  end
  local x, y = scale(a), scale(b)
  if not x then
    x, y = a - 24, b % 12
  end
  local d = (y - x) % 12
  return d > 6 and d - 12 or d
end
-- the same key, or (near) one that goes with it: the relative key, and those a fifth up and down
function B.fits(k, want, near)
  if not k then
    return false
  end
  if k == want or k >= 24 and k - 24 == want % 12 then
    return true
  end
  if not near then
    return false
  end
  local a, b = scale(k), scale(want)
  if not a or not b then
    return false
  end
  local d = (a - b) % 12
  return d == 0 or d == 5 or d == 7
end

-- small helpers
-- ---------------------------------------------------------------------------------------------------------------
local base = function(p)
  return p:match("[^/]+$") or p
end
local folder = function(p)
  return p:match("^(.*)/") or ""
end
local legal = function(s)
  return utf8.len(s) and s or (s:gsub("[\x80-\xFF]", "?"))
end
local clean = function(s)
  return (s:gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", ""))
end
local function read(path)
  local f = io.open(path, "rb")
  if not f then
    return
  end
  local s = f:read("a")
  f:close()
  return s
end
local function write(path, s)
  local f = io.open(path, "wb")
  if not f then
    return false
  end
  local ok = f:write(s) and f:close()
  return ok and true or false
end
local function quote(s)
  return "'" .. s:gsub("'", "'\\''") .. "'"
end
local function pause()
  coroutine.yield()
end
local function round(x)
  return floor(x + 0.5)
end

-- what a file says about itself
-- ---------------------------------------------------------------------------------------------------
-- each reader gets the open file and its size and fills t: len (seconds), tempo, beats, num (beats
-- in a bar), key, once (true: a one-shot, false: a loop), notes (MIDI)
-- RX2: REAPER for Linux has nothing that plays it
local TYPES = {
  wav = "wav",
  wave = "wav",
  bwf = "wav",
  aif = "aif",
  aiff = "aif",
  aifc = "aif",
  flac = "flac",
  ogg = "ogg",
  oga = "ogg",
  opus = "ogg",
  mp3 = "mp3",
  wv = "",
  caf = "caf",
  mid = "mid",
  midi = "mid",
}
B.TYPES = TYPES
local function at(f, pos, n)
  if not f:seek("set", pos) then
    return ""
  end
  return f:read(n) or ""
end
local PC = { C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11, H = 11 }
-- "Am", "F# minor", "Bbmaj", "c#min" -> number; bare: a single letter counts too
local function key_of(s, bare)
  local l, a, m = s:match("^%s*([A-Ha-h])([#b]?)%s*(%a*)%s*$")
  if not l then
    return
  end
  local low = m:lower()
  local minor = m == "m" or low == "min" or low == "minor" or low == "mi"
  local major = m == "M" or low == "maj" or low == "major" or low == "ma"
  if m ~= "" and not minor and not major then
    return
  end
  if l:match("%l") and (m == "" or a == "b" and m == "m") and not bare then
    return
  end
  if m == "" and a == "" and not bare then
    return
  end
  local k = (PC[l:upper()] + (a == "#" and 1 or a == "b" and -1 or 0)) % 12
  return minor and k + 12 or major and k or k + 24
end
B.key_of = key_of
local function number(s)
  return tonumber((tostring(s):gsub(",", "."):match("%d+%.?%d*")))
end
local function tempo_ok(v)
  return v and v >= 30 and v <= 400 and v or nil
end
-- a text tag, however it is called in this kind of file
local function tag(t, k, v)
  k = k:upper()
  if k == "TBPM" or k == "BPM" or k == "TEMPO" then
    t.tempo = t.tempo or tempo_ok(number(v))
  elseif k == "TKEY" or k == "KEY" or k == "INITIALKEY" then
    t.key = t.key or key_of(v, true)
  end
end
local function id3(t, s)
  if s:sub(1, 3) ~= "ID3" or #s < 10 then
    return
  end
  local v = s:byte(4)
  local p = 11
  while p + 10 <= #s do
    local id = s:sub(p, p + 3)
    if not id:match("^[A-Z0-9]+$") then
      break
    end
    local a, b, c, d = s:byte(p + 4, p + 7)
    local n = v >= 4 and (a << 21 | b << 14 | c << 7 | d) or (a << 24 | b << 16 | c << 8 | d)
    if (id == "TBPM" or id == "TKEY") and n > 1 and n < 200 then
      tag(t, id, (s:sub(p + 11, p + 9 + n):gsub("[%z\xFF\xFE]", "")))
    end
    p = p + 10 + n
  end
end
local function vorbis(t, s, p) -- comments of FLAC and OGG, p: where they begin
  local ok = pcall(function()
    local _, q = string.unpack("<s4", s, p)
    local n
    n, q = string.unpack("<I4", s, q)
    for _ = 1, min(n, 200) do
      local c
      c, q = string.unpack("<s4", s, q)
      local k, v = c:match("^([^=]+)=(.*)$")
      if k then
        tag(t, k, v)
      end
    end
  end)
  return ok
end
local READ = {}
function READ.wav(f, size, t)
  local h = at(f, 0, 12)
  if h:sub(9, 12) ~= "WAVE" then
    return
  end
  local p, rate, data = 12, nil, nil
  for _ = 1, 64 do
    if p + 8 > size then
      break
    end
    local c = at(f, p, 8)
    if #c < 8 then
      break
    end
    local id, n = string.unpack("<c4I4", c)
    if id == "fmt " and n >= 16 then
      local kind, _, sr, per = string.unpack("<I2I2I4I4", at(f, p + 8, 12))
      if kind == 1 or kind == 3 or kind == 0xFFFE then
        rate = per > 0 and per or nil
      end
      t.rate = sr
    elseif id == "data" then
      data = min(n, size - p - 8)
      if n == 0xFFFFFFFF then
        n = size - p - 8
        data = n
      end
    elseif id == "acid" and n >= 24 then
      local flags, root, _, _, beats, _, num, tempo =
        string.unpack("<I4I2I2fI4I2I2f", at(f, p + 8, 24))
      t.acid = true
      t.once = flags & 1 == 1
      if flags & 2 == 2 and root < 128 then
        t.root = root % 12
      end
      if not t.once and beats > 0 and beats < 4096 then
        t.beats = beats
        t.num = num > 0 and num < 33 and num or nil
        if tempo == tempo then
          t.tempo = tempo_ok(tempo)
        end
      end
    elseif id == "smpl" and n >= 36 then
      local u = string.unpack("<I4", at(f, p + 20, 4))
      if u > 0 and u < 128 and u ~= 60 then
        t.unity = u % 12
      end
    elseif (id == "id3 " or id == "ID3 ") and n < 1 << 20 then
      id3(t, at(f, p + 8, n))
    end
    p = p + 8 + n + (n & 1)
  end
  if rate and data then
    t.len = data / rate
  end
end
function READ.aif(f, size, t)
  local h = at(f, 0, 12)
  local form = h:sub(9, 12)
  if form ~= "AIFF" and form ~= "AIFC" then
    return
  end
  local p = 12
  for _ = 1, 64 do
    if p + 8 > size then
      break
    end
    local c = at(f, p, 8)
    if #c < 8 then
      break
    end
    local id, n = string.unpack(">c4I4", c)
    if id == "COMM" and n >= 18 then
      local _, frames, _, ex, m = string.unpack(">I2I4I2I2I8", at(f, p + 8, 18))
      local sr = (m >> 11) * 2.0 ^ ((ex & 0x7FFF) - 16383 - 52)
      if sr > 0 then
        t.len = frames / sr
        t.rate = sr
      end
    -- Apple Loop: beats, root, scale (1 minor, 2 major), time signature, 1 = one-shot. The tempo
    -- follows from the length
    elseif id == "basc" and n >= 18 then
      local _, beats, root, scale_, num, den, once =
        string.unpack(">I4I4I2I2I2I2I2", at(f, p + 8, 18))
      t.acid = true
      t.once = once == 1
      if beats > 0 and beats < 4096 and not t.once then
        t.beats = beats
        t.num = num > 0 and num < 33 and den > 0 and num or nil
      end
      if root > 0 and root < 128 and (scale_ == 1 or scale_ == 2) then
        t.key = root % 12 + (scale_ == 1 and 12 or 0)
      elseif root > 0 and root < 128 and scale_ ~= 3 then
        t.root = root % 12
      end
    elseif id == "ID3 " and n < 1 << 20 then
      id3(t, at(f, p + 8, n))
    end
    p = p + 8 + n + (n & 1)
  end
end
function READ.flac(f, size, t)
  if at(f, 0, 4) ~= "fLaC" then
    return
  end
  local p = 4
  for _ = 1, 32 do
    local c = at(f, p, 4)
    if #c < 4 then
      break
    end
    local h = string.unpack(">I4", c)
    local kind, n = h >> 24 & 127, h & 0xFFFFFF
    if kind == 0 and n >= 18 then
      local v = string.unpack(">I8", at(f, p + 14, 8))
      local sr, all = v >> 44, v & 0xFFFFFFFFF
      if sr > 0 and all > 0 then
        t.len = all / sr
        t.rate = sr
      end
    elseif kind == 4 and n < 1 << 20 then
      vorbis(t, at(f, p + 4, n), 1)
    end
    p = p + 4 + n
    if h >> 31 == 1 or p > size then
      break
    end
  end
end
function READ.ogg(f, size, t)
  local s = at(f, 0, 16384)
  if s:sub(1, 4) ~= "OggS" then
    return
  end
  local sr, skip = 0, 0
  local a = s:find("\1vorbis", 1, true)
  local o = s:find("OpusHead", 1, true)
  if a then
    sr = string.unpack("<I4", s, a + 12)
  elseif o then
    sr = 48000
    skip = string.unpack("<I2", s, o + 10)
  end
  local c = s:find("\3vorbis", 1, true)
  if c then
    vorbis(t, s, c + 7)
  else
    c = s:find("OpusTags", 1, true)
    if c then
      vorbis(t, s, c + 8)
    end
  end
  local e, last = at(f, max(0, size - 66000), 66000), nil
  local p = 1
  while true do
    p = e:find("OggS", p, true)
    if not p or #e < p + 13 then
      break
    end
    last = p
    p = p + 4
  end
  if last and sr > 0 then
    local g = string.unpack("<i8", e, last + 6)
    if g > skip then
      t.len = (g - skip) / sr
      t.rate = sr
    end
  end
end
function READ.mp3(f, _, t)
  local h = at(f, 0, 10)
  if h:sub(1, 3) ~= "ID3" or #h < 10 then
    return
  end
  local a, b, c, d = h:byte(7, 10)
  id3(t, at(f, 0, min(1 << 20, 10 + (a << 21 | b << 14 | c << 7 | d))))
end
function READ.caf(f, size, t)
  if at(f, 0, 4) ~= "caff" then
    return
  end
  local p = 8
  for _ = 1, 32 do
    local c = at(f, p, 12)
    if #c < 12 then
      break
    end
    local id, n = string.unpack(">c4i8", c)
    if n < 0 then
      break
    end
    if id == "info" and n < 1 << 16 then
      for k, v in at(f, p + 16, n - 4):gmatch("([^%z]+)%z([^%z]*)%z") do
        k = k:lower()
        if k == "tempo" then
          tag(t, "BPM", v)
        elseif k == "key signature" then
          t.key = t.key or key_of(v, true)
        elseif k == "beat count" then
          local q = tonumber(v)
          if q and q > 0 and q < 4096 then
            t.beats = floor(q)
          end
        end
      end
    end
    p = p + 12 + n
    if p >= size then
      break
    end
  end
end
local function var(s, p)
  local v = 0
  for _ = 1, 4 do
    local b = s:byte(p)
    if not b then
      return nil
    end
    p = p + 1
    v = v << 7 | b & 127
    if b < 128 then
      return v, p
    end
  end
  return nil
end
local DATA_BYTES = { [8] = 2, [9] = 2, [10] = 2, [11] = 2, [12] = 1, [13] = 1, [14] = 2 }
-- t.notes = {} asks for the notes as well: {start, length (both in quarter notes), pitch}
function READ.mid(f, size, t)
  if size > 1 << 20 then
    return
  end
  local s = at(f, 0, size)
  if s:sub(1, 4) ~= "MThd" or #s < 14 then
    return
  end
  -- time code instead of beats
  local tracks, div = string.unpack(">I2I2", s, 11)
  if div == 0 or div >= 0x8000 then
    return
  end
  local p, last, drums, other, first, any = 9 + string.unpack(">I4", s, 5), 0, 0, 0, nil, false
  if p < 15 then
    return
  end
  for _ = 1, min(tracks, 256) do
    if p + 8 > #s + 1 then
      break
    end
    local id, n = string.unpack(">c4I4", s, p)
    local q, stop, now, run = p + 8, min(#s, p + 7 + n), 0, nil
    local open = {}
    while id == "MTrk" and q <= stop do
      local d
      d, q = var(s, q)
      if not d then
        break
      end
      now = now + d
      local b = s:byte(q)
      if not b then
        break
      end
      if b == 255 then
        local kind = s:byte(q + 1)
        local l
        l, q = var(s, q + 2)
        if not l then
          break
        end
        if kind == 0x51 and l == 3 and not t.tempo and q + 2 <= #s then
          t.tempo = tempo_ok(6e7 / string.unpack(">I3", s, q))
        elseif kind == 0x58 and l >= 2 and not t.num and q + 1 <= #s then
          local num, den = s:byte(q, q + 1)
          if num > 0 and num < 33 and den == 2 then
            t.num = num
          end
        elseif kind == 0x59 and l >= 2 and not t.key and q + 1 <= #s then
          local sf, mi = string.unpack("bB", s, q)
          if abs(sf) < 8 then
            t.key = mi == 1 and (sf * 7 + 9) % 12 + 12 or sf * 7 % 12
            t.plain = t.key == 0
          end
        end
        q = q + l
        if kind == 0x2F then
          break
        end
      elseif b == 0xF0 or b == 0xF7 then
        local l
        l, q = var(s, q + 1)
        if not l then
          break
        end
        q = q + l
      else
        if b >= 128 then
          run = b
          q = q + 1
        end
        local size_ = run and DATA_BYTES[run >> 4]
        if not size_ then
          break
        end
        local a, v = s:byte(q, q + 1)
        q = q + size_
        if not a then
          break
        end
        local on, id2 = run >> 4 == 9 and (v or 0) > 0, (run & 15) << 7 | a
        if t.events then
          t.events[#t.events + 1] = { now / div, string.char(run, s:byte(q - size_, q - 1)) }
        end
        if on then
          any = true
          if run & 15 == 9 then
            drums = drums + 1
          else
            other = other + 1
          end
          first = first and min(first, now) or now
        end
        if run >> 4 == 9 or run >> 4 == 8 then
          if open[id2] then
            last = max(last, now)
            if t.notes then
              t.notes[#t.notes + 1] = { open[id2] / div, (now - open[id2]) / div, a }
            end
            open[id2] = nil
          end
          if on then
            open[id2] = now
          end
        end
      end
    end
    if id == "MTrk" then
      last = max(last, now)
    end
    p = p + 8 + n
  end
  if any then
    t.beats = last / div
    t.drums = drums > other
  end
end

-- names
-- -----------------------------------------------------------------------------------------------------------------------------
-- tempo and key in a name; sure: "124bpm", not only a number. fits(v): does the length of the file
-- agree with this tempo?
local function from_name(s, fits)
  s = " " .. s:gsub("♯", "#"):gsub("♭", "b"):gsub("[_%-%(%)%[%],;+]", " ") .. " "
  local low = s:lower()
  local v, sure, a, b = nil, false, nil, nil
  a, b, v = low:find("%f[%d](%d+%.?%d*)%s*bpm")
  if not v then
    a, b, v = low:find("bpm%s*(%d+%.?%d*)")
  end
  v = tempo_ok(tonumber(v))
  sure = v ~= nil
  if not v and fits then
    local p = 1
    while true do
      local x, y, q = low:find("%s(%d%d%d?%.?%d*)%f[%s]", p)
      if not x then
        break
      end
      q = tonumber(q)
      if q and q >= 60 and q <= 200 and fits(q) then
        v, a, b = q, x, y
        break
      end
      p = y
    end
  end
  local key
  local w = {}
  for x in s:gmatch("%S+") do
    w[#w + 1] = x
  end
  for i, x in ipairs(w) do
    local next_ = w[i + 1] and w[i + 1]:lower() or ""
    if
      (next_ == "minor" or next_ == "major" or next_ == "min" or next_ == "maj")
      and x:match("^[A-Ga-g][#b]?$")
    then
      key = key_of(x .. next_, true)
    else
      key = key_of(x)
    end
    if key then
      break
    end
  end
  -- a single letter means a key only beside the tempo: "124 A"; elsewhere it is "Take A"
  if not key and v then
    local l = s:sub(b + 1):match("^%s+([A-G])%s") or s:sub(1, a):match("%s([A-G])%s*$")
    key = l and key_of(l, true)
  end
  return v, sure, key
end
B.from_name = from_name
-- "one-shot", "loop" or nil. Both words, as in "Loops and One-Shots", say nothing
local function says(s)
  s = " " .. s:lower():gsub("[_%-%.%d]", " ") .. " "
  local one, loop =
    s:find("%sone%s?shots?%s") or s:find("%soneshots?%s"),
    s:find("%f[%a]loops?%f[%A]") or s:find("loops?%s")
  if one and not loop then
    return "one-shot"
  elseif loop and not one then
    return "loop"
  end
end
local function kind_of(name, dirs)
  local function sure(x)
    local s = N.match(x)
    return s ~= "loop" and SYMBOL[s or ""] or nil
  end
  -- "OH" is a hi-hat, but not in "Vocals/Oh Yeah": short words count last
  local k = sure((" " .. name .. " "):gsub("%f[%w]%w%w?%f[%W]", " "))
  if k then
    return k
  end
  for i = #dirs, 1, -1 do
    k = sure(dirs[i])
    if k then
      return k
    end
  end
  return SYMBOL[N.match(name) or ""]
end
-- longer files without a tempo of their own are recordings, no loops
local CD = 60
-- everything together. path and size of a file, root: the place it was found in -> the entry
function B.examine(path, size, root)
  local type = path:match("%.(%w+)$")
  type = type and TYPES[type:lower()]
  if not type then
    return
  end
  local name = clean(legal((base(path):gsub("%.%w+$", ""))))
  if name == "" then
    return
  end
  local below = folder(path):sub(#root + 2)
  local dirs = { legal(base(root)) }
  for d in below:gmatch("[^/]+") do
    dirs[#dirs + 1] = legal(d)
  end
  local t = {}
  local g = READ[type]
  -- a broken file says nothing, that is no fault
  if g then
    local f = io.open(path, "rb")
    if not f then
      return
    end
    pcall(g, f, size, t)
    f:close()
  end
  local midi = type == "mid"
  -- a damaged head
  if t.len and not (t.len > 0 and t.len < 1e6) then
    t.len = nil
  end
  if midi then
    if not t.beats then
      return
    end
  -- REAPER knows the length of everything that it can play
  elseif not t.len then
    local s = r.PCM_Source_CreateFromFileEx(path, true)
    if s then
      local l, quarters = r.GetMediaSourceLength(s)
      if l and l > 0 and not quarters then
        t.len = l
      end
      r.PCM_Source_Destroy(s)
    end
    if not t.len then
      return
    end
  end
  local e = {
    id = path,
    path = path,
    name = name,
    au = true,
    midi = midi or nil,
    kind = kind_of(name, dirs),
    by = dirs[#dirs],
    len = t.len,
    num = t.num,
    loop = true,
  }
  if t.drums then
    e.kind = "drums"
  end
  if midi then
    -- C major is also what stands there when nobody chose a key
    local bar = e.num or 4
    e.beats = max(1, floor((t.beats - 0.05) / bar) + 1) * bar
    e.tempo = t.tempo or 120
    e.key = t.key
    if t.plain then
      e.key = nil
    end
    local _, _, key = from_name(name)
    e.key = key or e.key
  else
    local L = t.len
    local slack = type == "mp3" and 0.15 or 0.03
    local function whole(v)
      local n = L * v / 60
      local q = round(n)
      return q >= 1 and abs(n - q) <= max(slack, n * 0.004) and q or nil
    end
    local v, sure, key = from_name(name, function(q)
      local n = whole(q)
      return n and n % 4 == 0
    end)
    if not v then
      for i = #dirs, max(1, #dirs - 2), -1 do
        local q, s = from_name(dirs[i])
        if q and s and whole(q) then
          v = q
          break
        end
      end
    end
    local word = says(name)
    if not word then
      for i = #dirs, 1, -1 do
        word = says(dirs[i])
        if word then
          break
        end
      end
    end
    e.key = key
      or t.key
      or not (e.kind == "drums" or e.kind == "perc") and (t.root or t.unity) and (t.root or t.unity) + 24
      or nil
    -- Apple Loops
    if t.beats and not t.tempo then
      t.tempo = tempo_ok(t.beats * 60 / L)
    end
    -- numbers that were never filled in
    if
      t.tempo
      and t.beats
      and abs(L * t.tempo / 60 - t.beats) > max(1, t.beats * 0.1)
      and not v
    then
      t.tempo = nil
      t.beats = nil
    end
    local tempo = sure and v or t.tempo or v
    if t.once or word == "one-shot" and not t.beats then
      e.loop = false
    elseif tempo then
      local n = L * tempo / 60
      e.tempo = tempo
      if t.beats and abs(n - t.beats) < 1 then
        e.beats = t.beats
      elseif whole(tempo) then
        e.beats = whole(tempo)
      elseif n < 2 then
        e.loop, e.tempo = false, nil
      -- a loop with a tail: only its whole bars; a phrase: up to the next beat
      else
        e.beats = word == "loop" and n >= 4 and floor(n / 4 + 0.02) * 4 or floor(n) + 1
      end
    else
      -- no word about the tempo: a file that is cut to whole bars at a whole tempo, to a few
      -- samples, is a loop. Else only when its name says so
      local best, off
      for _, q in ipairs({ 4, 8, 16, 32, 64, 12, 24 }) do
        local b = q * 60 / L
        if b >= 70 and b < 180 then
          local d = abs(L - q * 60 / round(b))
          local good = d <= 3 / (t.rate or 44100) and type ~= "mp3" and type ~= "ogg"
          -- three beats in a bar: too many tempos would fit
          if q % 8 ~= 0 and q % 12 == 0 then
            good = false
          end
          if good then
            if not off or abs(b - 120) < abs(best[1] - 120) then
              best, off = { round(b), q }, d
            end
          elseif
            word == "loop"
            and not off
            and q % 12 ~= 0
            and (not best or abs(math.log(b / 115)) < abs(math.log(best[1] / 115)))
          then
            best = { b, q }
          end
        end
      end
      if best and L >= 1 and L <= CD then
        e.tempo, e.beats, e.guess = best[1], best[2], true
      else
        e.loop = false
      end
    end
  end
  return e
end

-- places
-- -----------------------------------------------------------------------------------------------------------------------------
-- the folders and databases of REAPER's Media Explorer
function B.explorer()
  local o, seen = {}, {}
  local function add(p)
    p = S.slash(p):gsub("/+$", "")
    if S.absolute(p) and #p > 1 and p ~= HOME and not seen[p] then
      seen[p] = true
      o[#o + 1] = p
    end
  end
  local ini = (read(r.get_ini_file()) or ""):gsub("\r", "")
  local part = ("\n" .. ini):match("\n%[reaper_sexplorer%]\n(.-)\n%[")
    or ("\n" .. ini):match("\n%[reaper_sexplorer%]\n(.*)$")
    or ""
  for v in part:gmatch("Shortcut%d+=([^\n]*)") do
    if v:match("%.ReaperFileList$") then
      local s = read(S.absolute(S.slash(v)) and v or r.GetResourcePath() .. "/MediaDB/" .. v) or ""
      for p in s:gmatch('PATH "([^"\r\n]*)"') do
        add(p)
      end
    else
      add(v)
    end
  end
  return o
end
local function documents()
  for _, q in ipairs(S.roots()) do
    local d = q[1]:match("^(.*)/SFZ instruments$")
    if d then
      return d
    end
  end
  return HOME .. "/Documents"
end
B.mine = documents() .. "/My Loops" -- what the user exports
-- not a project that lies in the home folder itself: everything would be looked through
function B.project_folder()
  local _, p = r.EnumProjects(-1)
  local d = folder(S.slash(p))
  return d ~= "" and (HOME .. "/"):sub(1, #d + 1) ~= d .. "/" and d or nil
end
function B.places() -- folders to look into, none inside another one
  local l, o = { HOME .. "/Samples", HOME .. "/Loops", B.mine }, {}
  for _, d in ipairs(S.folders()) do
    l[#l + 1] = d
  end
  for _, d in ipairs(B.explorer()) do
    l[#l + 1] = d
  end
  table.sort(l, function(a, b)
    return #a < #b
  end)
  for _, d in ipairs(l) do
    local new = true
    for _, q in ipairs(o) do
      if d == q or d:sub(1, #q + 1) == q .. "/" then
        new = false
      end
    end
    if new then
      o[#o + 1] = d
    end
  end
  return o
end

-- the search
-- -------------------------------------------------------------------------------------------------------------------------
local HEAD = "ReaPertinoLoops 2"
-- stamp: path -> "size date" of the files in the list
local job, stamp = nil, {}
local count = 0
local function finish(e)
  -- the same kind among the sounds of the library
  e.cat = e.kind == "synth" and "syn" or e.kind == "fx" and "syn_fx" or e.kind
  e.low =
    S.fold(e.name .. " " .. (B.kind[e.kind] or "") .. " " .. e.by .. (e.midi and " midi" or ""))
  e.sort = e.name:lower():gsub("%d+", function(d)
    return ("%06d"):format(min(999999, tonumber(d)))
  end)
  return e
end
local function before(a, b)
  if a.sort ~= b.sort then
    return a.sort < b.sort
  end
  return a.path < b.path
end
local function sorted(list) -- in small steps
  local runs = {}
  for i = 1, #list, 400 do
    local l = table.move(list, i, min(i + 399, #list), 1, {})
    table.sort(l, before)
    runs[#runs + 1] = l
    pause()
  end
  while #runs > 1 do
    local o = {}
    for n = 1, #runs, 2 do
      local a, b = runs[n], runs[n + 1]
      if not b then
        o[#o + 1] = a
      else
        local m, i, j = {}, 1, 1
        for k = 1, #a + #b do
          local x, y = a[i], b[j]
          if y == nil or x and before(x, y) then
            m[k] = x
            i = i + 1
          else
            m[k] = y
            j = j + 1
          end
          if k % 1000 == 0 then
            pause()
          end
        end
        o[#o + 1] = m
      end
    end
    runs = o
  end
  return runs[1] or {}
end
-- path -> entry; false: looked at, nothing that can be played
local place
local function use(list, stamps)
  local p, n = {}, 0
  for path in pairs(stamps) do
    p[path] = false
    n = n + 1
    if n % 2000 == 0 then
      pause()
    end
  end
  for i, e in ipairs(list) do
    p[e.path] = e
    if i % 2000 == 0 then
      pause()
    end
  end
  B.list, place, stamp, B.version = list, p, stamps, B.version + 1
  B.orders = {}
end
function B.find(id)
  return place and place[id] or nil
end
local function v2s(v)
  return v and (v % 1 == 0 and ("%d"):format(v) or ("%.9g"):format(v)) or ""
end
local function save()
  r.RecursiveCreateDirectory(DATA:sub(1, -2), 0)
  local f = io.open(DATA .. "loops.txt.tmp", "wb")
  if not f then
    return
  end
  local o, n, ok = { HEAD }, 0, true
  local function flush()
    if #o > 0 then
      ok = ok and f:write(table.concat(o, "\n"), "\n")
      o = {}
    end
    pause()
  end
  for _, e in ipairs(B.list) do
    if not e.side then
      o[#o + 1] = table.concat(
        {
          stamp[e.path] or "0 0",
          (e.loop and "l" or "o") .. (e.midi and "m" or "a") .. (e.guess and "g" or "s"),
          e.kind or "",
          v2s(e.tempo),
          v2s(e.beats),
          v2s(e.num),
          v2s(e.key),
          v2s(e.len),
          e.name,
          e.by,
          e.path,
        },
        "\t"
      )
      if #o == 200 then
        flush()
      end
    end
  end
  for path, st in pairs(stamp) do
    if place[path] == false then
      o[#o + 1] = st .. "\t-\t" .. path
    end
    n = n + 1
    if n % 1000 == 0 then
      flush()
    end
  end
  flush()
  if f:close() and ok then
    os.rename(DATA .. "loops.txt.tmp", DATA .. "loops.txt")
  end
end
local function cached()
  local s = read(DATA .. "loops.txt")
  if not s or s:sub(1, #HEAD + 1) ~= HEAD .. "\n" then
    return
  end
  local list, stamps, i = {}, {}, 0
  for l in s:gmatch("[^\n]+") do
    local st, how, kind, tempo, beats, num, key, len, name, by, path = l:match(
      "^(%d+ %d+)\t(%l%l%l)\t(%l*)\t([%d%.]*)\t(%d*)\t(%d*)\t(%d*)\t([%d%.e%-]*)\t([^\t]+)\t([^\t]*)\t(.+)$"
    )
    if st and S.absolute(path) then
      local e = {
        id = path,
        path = path,
        name = legal(name),
        by = legal(by),
        au = true,
        loop = how:sub(1, 1) == "l",
        midi = how:sub(2, 2) == "m" or nil,
        guess = how:sub(3, 3) == "g" or nil,
        kind = B.kind[kind] and kind or nil,
        tempo = tempo_ok(tonumber(tempo)),
        beats = tonumber(beats),
        num = tonumber(num),
        key = tonumber(key),
        len = tonumber(len),
      }
      if e.key and e.key > 35 then
        e.key = nil
      end
      if
        (e.midi or e.len and e.len > 0) and (not e.loop or e.tempo and e.beats and e.beats > 0)
      then
        list[#list + 1] = finish(e)
        stamps[path] = st
      end
    end
    if not st then
      st, path = l:match("^(%d+ %d+)\t%-\t(.+)$")
      if st and S.absolute(path) then
        stamps[path] = st
      end
    end
    i = i + 1
    if i % 40 == 0 then
      pause()
    end
  end
  use(list, stamps)
end
-- an instrument: the samples beside and below it are its parts, no one-shots
local INSTRUMENT = { sfz = true, dspreset = true, nki = true, exs = true, xml = true }
B.scans = 0
-- the search on Windows, where there is no find: in small steps. REAPER gives no dates, so a sum
-- over the beginning and the end of the file stands for it
local function walk(roots)
  local files, todo = {}, {}
  for i, d in ipairs(roots) do
    todo[i] = { d, 1 }
  end
  local function sum(f, size)
    f:seek("set", 0)
    local a = f:read(256) or ""
    f:seek("set", max(0, size - 256))
    a = a .. (f:read(256) or "")
    local n = 0
    for i = 1, #a - 3, 4 do
      n = (n * 31 + ("<I4"):unpack(a, i)) % 2147483647
    end
    return n
  end
  while #todo > 0 do
    local q = table.remove(todo)
    local d, depth, above = q[1], q[2], q[3]
    r.EnumerateFiles(d, -1)
    r.EnumerateSubdirectories(d, -1)
    local fs, ds = {}, {}
    while true do
      local n = r.EnumerateFiles(d, #fs)
      if not n then
        break
      end
      fs[#fs + 1] = n
      if #fs % 500 == 0 then
        pause()
      end
    end
    while true do
      local n = r.EnumerateSubdirectories(d, #ds)
      if not n then
        break
      end
      ds[#ds + 1] = n
    end
    local me = { names = table.concat(fs, "\0") .. "\1" .. table.concat(ds, "\0"), above = above }
    local a = above
    -- the same content as a folder above it: a link that leads back
    while a and a.names ~= me.names do
      a = a.above
    end
    if not a or #fs == 0 then
      for _, n in ipairs(fs) do
        local k = (n:match("%.(%w+)$") or ""):lower()
        if
          n:sub(1, 1) ~= "."
          and (TYPES[k] or INSTRUMENT[k] and (k ~= "xml" or n:lower():find("kit.*%.xml$")))
        then
          local f = io.open(d .. "/" .. n, "rb")
          local size = f and f:seek("end") or 0
          if size > 0 then
            files[#files + 1] = ("%d %d\t%s/%s\0"):format(size, sum(f, size), d, n)
            count = #files
            if #files % 20 == 0 then
              pause()
            end
          end
          if f then
            f:close()
          end
        end
      end
      if depth < 16 then
        for _, n in ipairs(ds) do
          if n:sub(1, 1) ~= "." then
            todo[#todo + 1] = { d .. "/" .. n, depth + 1, me }
          end
        end
      end
    end
    pause()
  end
  count = 0
  return table.concat(files)
end
-- quick: show the list of the last time first. side: also look into this folder (the project), its
-- files are only shown in its own view
function B.scan(quick, side)
  B.scans = B.scans + 1
  local id = ("%d-%d"):format(floor(r.time_precise() * 1000) % 1000000000, B.scans)
  local out = DATA .. "find-" .. id
  if job then
    os.remove(job.out)
    os.remove(job.out .. ".sh")
    job = nil
  end
  count = 0
  job = {
    out = out,
    co = coroutine.create(function()
      if quick and B.version == 0 then
        cached()
        pause()
      end
      local roots = B.places()
      local own = #roots
      if side then
        local inside = false
        for _, d in ipairs(roots) do
          if side == d or side:sub(1, #d + 1) == d .. "/" then
            inside = true
          end
        end
        if not inside then
          roots[#roots + 1] = side
        end
      end
      B.roots = roots
      r.RecursiveCreateDirectory(DATA:sub(1, -2), 0)
      local s
      if S.os == "win" then
        s = walk(roots)
      else
        local l, n = {}, {}
        for i, d in ipairs(roots) do
          l[i] = quote(d)
        end
        for k in pairs(TYPES) do
          n[#n + 1] = "-iname '*." .. k .. "'"
        end
        for k in pairs(INSTRUMENT) do
          n[#n + 1] = "-iname '" .. (k == "xml" and "*kit*." or "*.") .. k .. "'"
        end
        -- the last line says that all went well; files older than a day are left from a REAPER that was ended in between
        local sh = "LC_ALL=C; export LC_ALL\nfind "
          .. quote(DATA:sub(1, -2))
          .. " -maxdepth 1 -name 'find-*' -mmin +1440 -exec rm -f {} + 2>/dev/null\nnice -n 10 find -L "
          .. table.concat(l, " ")
          .. " -mindepth 1 -maxdepth 16 -name '.*' -prune -o -type f -size +0 \\( "
          .. table.concat(n, " -o ")
          .. " \\) "
          .. (S.os == "mac" and "-exec stat -L -f '%z %m%t%N' {} + 2>/dev/null | tr '\\n' '\\0'" or "-printf '%s %T@\\t%p\\0'")
          .. " > "
          .. quote(out .. ".part")
          .. " 2>/dev/null\nmv "
          .. quote(out .. ".part")
          .. " "
          .. quote(out)
          .. "\nrm -f "
          .. quote(out .. ".sh")
          .. "\n"
        if not write(out .. ".sh", sh) then
          error("the folder " .. DATA .. " cannot be written", 0)
        end
        r.ExecProcess('/bin/sh "' .. out .. '.sh"', -2)
        local t0, next_ = r.time_precise(), 0
        while true do
          local now = r.time_precise()
          if now > next_ then
            next_ = now + 0.1
            if r.file_exists(out) then
              break
            end
            if now - t0 > 900 then
              error("the search took too long", 0)
            end
          end
          coroutine.yield(true) -- nothing to do now
        end
        s = read(out) or ""
        os.remove(out)
        pause()
      end
      local files, parts, top = {}, {}, {}
      for _, d in ipairs(roots) do
        top[d] = true
      end
      for st, date, path in s:gmatch("(%d+) (%d+)[%d%.]*\t([^%z]+)%z") do
        local k = path:match("%.(%w+)$"):lower()
        -- a name over two lines or with other signs that no list can hold
        if path:find("%c") then
        elseif INSTRUMENT[k] then
          local d = folder(path)
          if not top[d] then
            parts[d] = true
          end
        else
          files[#files + 1] = { path, st .. " " .. date }
        end
        count = count + 1
        if count % 300 == 0 then
          pause()
        end
      end
      s = nil
      local part = {} -- folder -> is it inside an instrument?
      local function inside(d)
        local v = part[d]
        if v == nil then
          v = parts[d] or #d > 1 and not top[d] and inside(folder(d)) or false
          part[d] = v
        end
        return v
      end
      local list, stamps, same, seen = {}, {}, true, {}
      for i, q in ipairs(files) do
        local path, st = q[1], q[2]
        local d = folder(path)
        if not inside(d) and not seen[path] then
          seen[path] = true
          stamps[path] = st
          local old = nil
          if stamp[path] == st and place then
            old = place[path]
          end
          local root = d
          while not top[root] and #root > 1 do
            root = folder(root)
          end
          local e = old
          if old == nil then
            B.reading = (B.reading or 0) + 1
            e = B.examine(path, tonumber((st:match("^%d+"))), top[root] and root or d)
            if e then
              finish(e)
            end
            same = false
            pause()
          elseif i % 200 == 0 then
            pause()
          end
          if e then
            list[#list + 1] = e
            e.side = side and root == side and own < #roots or nil
          end
        end
      end
      B.reading = nil
      if not same or #list ~= #B.list or B.version == 0 then
        use(sorted(list), stamps)
        pause()
        save()
      end
    end),
  }
end
function B.scanning()
  return job and count or nil
end
-- goes on for this long. false when there is nothing to do
function B.step(seconds)
  if not job then
    return false
  end
  -- quicker as long as there is nothing to see
  local till = r.time_precise() + seconds * (B.version == 0 and 2.5 or 1)
  repeat
    local ok, why = coroutine.resume(job.co)
    if not ok then
      os.remove(job.out .. ".sh")
      job = nil
      B.fault = why
      return false
    end
    if coroutine.status(job.co) == "dead" then
      job = nil
      return false
    end
  until why == true or r.time_precise() >= till
  return true
end
r.atexit(function()
  if job then
    os.remove(job.out)
    os.remove(job.out .. ".sh")
  end
end)

-- the list that is shown
-- ----------------------------------------------------------------------------------------------------------------
function B.type_of(e)
  return e.midi and "MIDI Loop" or e.loop and "Audio Loop" or "One-Shot"
end
local ORDER = { ["Audio Loop"] = 1, ["MIDI Loop"] = 2, ["One-Shot"] = 3 }
local VALUE = {
  tempo = function(e)
    return e.tempo
  end,
  beats = function(e)
    return e.loop and e.beats or nil
  end,
  key = function(e)
    return e.key and e.key % 12 * 3 + e.key // 12 or nil
  end,
  type = function(e)
    return ORDER[B.type_of(e)]
  end,
  kind = function(e)
    return e.kind and B.kind[e.kind]
  end,
  bars = nil,
}
VALUE.bars = function(e)
  return e.loop and e.beats and e.beats / (e.num or 4) or nil
end
-- all loops in one order; those without this value come last, both ways up. By name within each value
function B.order(how, down)
  if how ~= "name" and not VALUE[how] then
    return B.list
  end
  local id = how .. tostring(down)
  local o = B.orders and B.orders[id]
  if o then
    return o
  end
  o = {}
  if how == "name" then
    if not down then
      return B.list
    end
    for i = #B.list, 1, -1 do
      o[#o + 1] = B.list[i]
    end
  else
    local sets, keys, rest, f = {}, {}, {}, VALUE[how]
    for _, e in ipairs(B.list) do
      local v = f(e)
      if v == nil then
        rest[#rest + 1] = e
      else
        local s = sets[v]
        if not s then
          s = {}
          sets[v] = s
          keys[#keys + 1] = v
        end
        s[#s + 1] = e
      end
    end
    table.sort(keys, function(a, b)
      if down then
        return a > b
      end
      return a < b
    end)
    for _, v in ipairs(keys) do
      table.move(sets[v], 1, #sets[v], #o + 1, o)
    end
    table.move(rest, 1, #rest, #o + 1, o)
  end
  B.orders = B.orders or {}
  B.orders[id] = o
  return o
end
-- F: {what = "loops" or "one-shots", type = "Audio Loop" ..., kind =, key =, near = true (related
-- keys), low =, high = (tempo), fav =, dir = only below this folder}
-- returns the entries, and which kinds and types there are when only the other filters count
function B.select(text, F, sort, down)
  local l = sort and sort ~= "relevance" and sort ~= "fav" and B.order(sort, down) or B.list
  local fav, found, o = S.favorites(), {}, {}
  local d = F.dir and F.dir .. "/"
  local dn = d and #d
  local low, high = F.low, F.high
  for _, e in ipairs(l) do
    if
      (d and e.path:sub(1, dn) == d or not d and not e.side)
      and (not F.what or (F.what == "loops") == e.loop)
      and (not F.fav or fav[e.id])
      and (not F.key or B.fits(e.key, F.key, F.near))
      and (not low or e.tempo and e.tempo >= low - 0.5 and e.tempo < high + 0.5)
    then
      local kind, type = not F.kind or e.kind == F.kind, not F.type or B.type_of(e) == F.type
      if type and e.kind then
        found[e.kind] = true
      end
      if kind then
        found[B.type_of(e)] = true
      end
      if kind and type then
        o[#o + 1] = e
      end
    end
  end
  if text:find("%S") then
    o = S.search(o, text)
    if sort and sort ~= "relevance" and sort ~= "fav" then
      local keep, w = {}, {}
      for _, e in ipairs(o) do
        keep[e] = true
      end
      for _, e in ipairs(l) do
        if keep[e] then
          w[#w + 1] = e
        end
      end
      o = w
    end
  end
  if sort == "fav" then
    local a, b = {}, {}
    for _, e in ipairs(o) do
      local q = fav[e.id] and a or b
      q[#q + 1] = e
    end
    if down then
      a, b = b, a
    end
    table.move(b, 1, #b, #a + 1, a)
    o = a
  end
  return o, found
end
-- loops of the same name: entry id -> the folder that tells them apart
function B.tell_apart(list)
  local by, o = {}, {}
  for _, e in ipairs(list) do
    if e.au then
      local l = by[e.name]
      if l then
        l[#l + 1] = e
      else
        by[e.name] = { e }
      end
    end
  end
  for _, l in pairs(by) do
    if #l > 1 then
      for _, e in ipairs(l) do
        if e.by ~= "" then
          o[e.id] = e.by
        end
      end
    end
  end
  return o
end
-- "124 bpm", "~124 bpm" when it is a guess
function B.tempo_text(e)
  if not e.tempo then
    return ""
  end
  local v = round(e.tempo * 10) / 10
  return (e.guess and "~" or "") .. (v % 1 == 0 and ("%d"):format(v) or ("%.1f"):format(v))
end
function B.bars_text(e)
  if not e.loop or not e.beats then
    return ""
  end
  local v = e.beats / (e.num or 4)
  return v % 1 == 0 and ("%d"):format(v) or ("%.2f"):format(v):gsub("0$", "")
end

-- how it fits into the project
-- ---------------------------------------------------------------------------------------------------------------
-- Use Project Tempo, Use Project Key, Preview Volume
B.opt = { tempo = true, key = false, volume = 1 }
local function qn(t)
  return r.TimeMap2_timeToQN(0, t)
end
local function at_qn(q)
  return r.TimeMap2_QNToTime(0, q)
end
local function on(id)
  return r.GetToggleCommandState(id) == 1
end
function B.playhead()
  return r.GetPlayState() & 1 == 1 and r.GetPlayPosition() or r.GetCursorPosition()
end
-- where a loop goes: on the grid while the project plays with Snap on
function B.here()
  local p = B.playhead()
  return r.GetPlayState() & 1 == 1 and on(1157) and max(0, r.SnapToGrid(0, p)) or p
end
function B.project_tempo(t)
  return 60 * (qn(t + 0.001) - qn(t)) / 0.001
end
-- the seconds of the file that the beats fill. Cut to whole bars: the file itself says it best, its
-- tempo is often a rounded number
local function filled(e, len)
  local l = e.beats * 60 / e.tempo
  local d = len - l
  -- MP3 adds silence
  if e.path:lower():match("%.mp3$") and d > 0 and d < 0.12 then
    return l
  end
  return abs(d) <= max(0.002, l * 0.006) and len or l
end
-- speed, length in seconds of the project, semitones, for the time t
function B.fit(e, t, len)
  len = len or e.len
  local semi = B.opt.key
      and e.kind ~= "drums"
      and e.kind ~= "perc"
      and B.shift(e.key, B.project_key())
    or 0
  -- notes follow the project by themselves
  if e.midi then
    local q = qn(t)
    return 1, at_qn(q + e.beats) - t, semi
  end
  if not e.loop then
    return 1, len, semi
  end
  local l = filled(e, len)
  if not B.opt.tempo then
    return 1, l, semi
  end
  local want = at_qn(qn(t) + e.beats) - t
  return l / want, want, semi
end

-- writing MIDI: events in quarters, only notes and what is played with them; ends notes that are held too long
local function vary(v)
  local s = string.char(v & 127)
  v = v >> 7
  while v > 0 do
    s = string.char(v & 127 | 128) .. s
    v = v >> 7
  end
  return s
end
local function song(beats)
  local TPQ, out, open, n = 960, {}, {}, 0
  local last = round(beats * TPQ)
  local o = {}
  local function put(t, s, rank)
    n = n + 1
    out[n] = { t, rank, n, s }
  end
  function o.add(q, msg)
    local t, st = round(q * TPQ), #msg > 1 and msg:byte(1) >> 4 or 0
    if st < 8 or st > 14 then
      return
    end
    local id = (msg:byte(1) & 15) << 7 | msg:byte(2)
    if st == 9 and #msg > 2 and msg:byte(3) > 0 then
      if t >= -1 and t < last then
        put(max(0, t), msg, 2)
        open[id] = true
      end
    elseif st < 10 then
      if open[id] then
        put(max(0, min(last, t)), string.char(0x80 | msg:byte(1) & 15, msg:byte(2), 0), 0)
        open[id] = nil
      end
    elseif t >= 0 and t < last then
      put(t, msg, 1)
    end
  end
  function o.close(q)
    local t = max(0, min(last, round(q * TPQ)))
    for id in pairs(open) do
      put(t, string.char(0x80 | id >> 7, id & 127, 0), 0)
    end
    open = {}
  end
  function o.text(head)
    o.close(beats)
    table.sort(out, function(a, b)
      if a[1] ~= b[1] then
        return a[1] < b[1]
      end
      if a[2] ~= b[2] then
        return a[2] < b[2]
      end
      return a[3] < b[3]
    end)
    local s, was = { head }, 0
    for _, e in ipairs(out) do
      s[#s + 1] = vary(e[1] - was) .. e[4]
      was = e[1]
    end
    s[#s + 1] = vary(max(0, last - was)) .. "\xFF\x2F\0"
    s = table.concat(s)
    return "MThd" .. string.pack(">I4I2I2I2", 6, 0, 1, TPQ) .. "MTrk" .. string.pack(">I4", #s) .. s
  end
  return o
end

-- preview
-- ----------------------------------------------------------------------------------------------------------------------------------------
-- With the playing project a loop begins on the next bar, and each round is a preview of its own
-- that REAPER starts on a bar line: exact to the sample. A single preview that
-- repeats would be up to 10 ms late after each round and then wait for a whole bar. A round that
-- begins inside a bar (2 beats, or 4 beats in 3/4) starts on the line before
-- it with a pause in front. Without the project a single preview repeats.
-- MIDI: one that starts on a bar line cuts its held notes, one that repeats cuts the first note or
-- plays it too early. But a start in the middle is exact. So a file of our own
-- holds the rounds of some minutes and is started in phase, silent until its bar.
-- what is played: {e, v (the sound), rate, keep, semi, long, part, state, proj, track}, with the
-- project also plan (rounds: sounds with the place they begin at), start (of the next one)
local now
B.can_play = r.CF_CreatePreview ~= nil
-- speed, semitones, "keep the pitch". The play rate of the project counts as well, as it does for a
-- placed region: what is played through a track REAPER slows down by itself
local function speed(e, len)
  local t = B.playhead()
  local semi = select(3, B.fit(e, t, len))
  -- MIDI is played at 120 whatever its tempo is
  if e.midi then
    return (B.opt.tempo and B.project_tempo(t) or e.tempo) / 120, semi, 1
  end
  local v, all = 1, r.Master_GetPlayRate(0)
  if e.loop and B.opt.tempo then
    v = filled(e, len) / (e.beats * 60 / B.project_tempo(t))
  end
  -- "preserve pitch when changing the play rate"
  if all == 1 or on(40671) then
    return v * all, semi, 1
  end
  if v == 1 then
    return all, semi, 0
  end
  return v * all, semi + 12 * math.log(all, 2), 1
end
local function set(v, k, x)
  r.CF_Preview_SetValue(v.pv, k, x)
end
-- 0 to 1; nil: it is over
local function at(v)
  local ok, p = r.CF_Preview_GetValue(v.pv, "D_POSITION")
  local _, l = r.CF_Preview_GetValue(v.pv, "D_LENGTH")
  if ok and l > 0 then
    return v.rounds and p / l * v.rounds % 1 or p / l, l
  end
end
local function drop(v)
  if v then
    pcall(r.CF_Preview_Stop, v.pv)
    if v.heard ~= v.src then
      r.PCM_Source_Destroy(v.heard)
    end
    r.PCM_Source_Destroy(v.src)
    if v.file then
      os.remove(v.file)
    end
  end
end
-- a loop is as long as its beats, as in the project: without the tail behind them, with the pause
-- that is missing in the file. lead: a pause in front, in seconds of the project
local function voice(n, o)
  if n.e.midi then
    return n.midi(n, o)
  end
  local src = r.PCM_Source_CreateFromFileEx(n.e.path, true)
  if not src then
    return
  end
  local v, lead = { src = src, heard = src }, (o.lead or 0) * n.rate / r.Master_GetPlayRate(0)
  if n.part ~= 1 or lead > 0 then
    local s = r.CF_PCM_Source_SetSectionInfo and r.PCM_Source_CreateFromType("SECTION")
    if s and r.CF_PCM_Source_SetSectionInfo(s, src, -lead, n.long + lead, false, 0) then
      v.heard = s
    elseif s then
      r.PCM_Source_Destroy(s)
    end
  end
  v.pv = r.CF_CreatePreview(v.heard)
  set(v, "D_PLAYRATE", o.rate or n.rate)
  set(v, "B_PPITCH", n.keep)
  if n.semi ~= 0 then
    set(v, "D_PITCH", n.semi)
  end
  set(v, "D_VOLUME", B.opt.volume)
  set(v, "B_LOOP", o.loop and 1 or 0)
  -- it ends there: a stretched round runs on for the rest of a block
  if o.bar then
    set(v, "D_MEASUREALIGN", 1)
    if n.rate ~= 1 or n.semi ~= 0 then
      set(v, "D_FADEOUTLEN", 0.001)
    end
  end
  if o.from then
    set(v, "D_POSITION", o.from * n.long / (o.rate or n.rate))
  end
  if not r.CF_Preview_Play(v.pv) then
    drop(v)
    return
  end
  return v
end
local files = 0
-- the file with the rounds, and how many. nil: it cannot be read or written, the loop itself is
-- played then
local function rounds_of(e)
  local t = { events = {} }
  local f = io.open(e.path, "rb")
  if f then
    pcall(READ.mid, f, f:seek("end"), t)
    f:close()
  end
  if #t.events == 0 or #t.events > 60000 then
    return
  end
  local n = max(1, min(math.ceil(600 / e.beats), 30000 // #t.events))
  local s = song(n * e.beats)
  for k = 0, n - 1 do
    for _, x in ipairs(t.events) do
      local on_ = x[2]:byte(1) >> 4 ~= 8
      if x[1] < e.beats or not on_ then
        s.add(k * e.beats + min(x[1], e.beats), x[2])
      end
    end
    s.close((k + 1) * e.beats)
  end
  -- of a REAPER that ended while it played
  if files == 0 then
    local old, i = {}, 0
    while true do
      local f = r.EnumerateFiles(DATA, i)
      if not f then
        break
      end
      i = i + 1
      if f:match("^listen%-%d+%-%d+%.mid$") then
        old[#old + 1] = f
      end
    end
    for _, f in ipairs(old) do
      os.remove(DATA .. f)
    end
  end
  files = files + 1
  r.RecursiveCreateDirectory(DATA, 0)
  local path = ("%slisten-%d-%d.mid"):format(
    DATA,
    floor(r.time_precise() * 1000) % 1000000000,
    files
  )
  if write(path, s.text("")) then
    return path, n
  end
end
-- MIDI, from: 0 to 1, or due: its first round begins there, in seconds of the project
local function midi_voice(n, o)
  local long = n.long / n.rate
  local file, rounds = rounds_of(n.e)
  for try = 1, 4 do
    local src = r.PCM_Source_CreateFromFileEx(file or n.e.path, true)
    if not src then
      if file then
        os.remove(file)
      end
      return
    end
    local v = { src = src, heard = src, rounds = rounds or 1, file = try == 4 and file or nil }
    v.pv = r.CF_CreatePreview(src)
    set(v, "D_PLAYRATE", n.rate)
    if n.semi ~= 0 then
      set(v, "D_PITCH", n.semi)
    end
    v.mute = o.due and o.due - r.GetPlayPosition2() > 0.07 * r.Master_GetPlayRate(0) or nil
    set(v, "D_VOLUME", v.mute and 0 or B.opt.volume)
    set(v, "B_LOOP", 1)
    r.CF_Preview_SetOutputTrack(v.pv, 0, n.track)
    local t = r.GetPlayPosition2()
    local at_ = o.due and (t - o.due) / long or o.from or 0
    set(v, "D_POSITION", at_ % (v.rounds > 1 and at_ < 0 and 1 or v.rounds) * long)
    if not r.CF_Preview_Play(v.pv) then
      v.file = file
      drop(v)
      return
    end
    -- the next block had begun meanwhile
    if not o.due or try == 4 or r.GetPlayPosition2() == t then
      v.file = file
      return v
    end
    drop(v)
  end
end
function B.stop()
  local n = now
  now = nil
  if n then
    if n.v then
      drop(n.v)
    end
    for _, v in ipairs(n.plan or {}) do
      drop(v)
    end
  end
end
r.atexit(B.stop) -- its file as well
r.atexit(B.stop)
-- MIDI is heard through the instrument of the selected track
function B.track_for_midi()
  for i = 0, r.CountSelectedTracks(0) - 1 do
    local t = r.GetSelectedTrack(0, i)
    if S.place(t) >= 0 then
      return t
    end
  end
end
-- a stretched round of a repeating preview ends with a block of the audio device, up to 10 ms too
-- late, and this adds up. So each round gets the speed that ends with the
-- block nearest to its end
local function tune(n)
  if n.e.midi or n.rate == 1 and n.semi == 0 then
    return n.rate
  end
  local ok, size = r.GetAudioDeviceInfo("BSIZE")
  local ok2, sr = r.GetAudioDeviceInfo("SRATE")
  size, sr = tonumber(ok and size), tonumber(ok2 and sr)
  if not size or not sr or size < 1 or sr < 8000 then
    return n.rate
  end
  size = size / sr
  local long = n.long / n.rate
  if long < 8 * size then
    return n.rate
  end
  local late = n.late or 0
  local k = max(1, floor((long - late) / size + 0.5))
  n.after = late + k * size - long
  return n.long / ((k - 0.25) * size)
end
-- the clock of a loop: quarters of the project, seconds for one in its own tempo. Returns it, the
-- seconds of the project and how long a round is
local function clock(n)
  local t = r.GetPlayPosition2()
  if n.quarters then
    return qn(t), t, n.e.beats
  end
  return t, t, n.long / n.rate * (n.e.midi and 1 or r.Master_GetPlayRate(0))
end
local function seconds(n, c)
  return n.quarters and at_qn(c) or c
end
-- gets the rounds that begin within the next bar ready, half a second before it. false: there is no sound
local function chain(n)
  local c, t, round_ = clock(n)
  local all = r.Master_GetPlayRate(0)
  -- the project jumped (cycle, a click into the ruler): the rounds go on from there when it was by
  -- whole beats, else anew
  if n.last then
    local d = c
      - (
        n.quarters and qn(n.last + (r.time_precise() - n.clock) * all)
        or n.last + (r.time_precise() - n.clock) * all
      )
    if abs(d) > 0.2 then
      local w = floor(d * 4 + 0.5) / 4
      if not n.quarters or abs(d - w) > 0.1 then
        return nil
      end
      n.start = n.start + w
      n.line = n.line and n.line + w
      for _, v in ipairs(n.plan) do
        v.from = v.from + w
      end
    end
  end
  n.last, n.clock = t, r.time_precise()
  if n.e.midi then
    local v = n.plan[1]
    if not n.start then
      local _, _, line = r.TimeMap_QNToMeasures(0, qn(t) + 0.02)
      n.start = n.quarters and line or at_qn(line)
    end
    -- it jumped into the middle of a round
    if v and abs((n.start - v.from) / round_ - round((n.start - v.from) / round_)) > 0.001 then
      drop(v)
      v = nil
    end
    if not v then
      v = n.midi(n, { due = seconds(n, n.start) })
      n.plan[1] = v
      if not v then
        return false
      end
    end
    v.from, v.on = n.start, true
    if v.mute and seconds(n, n.start) - t < 0.07 * all then
      v.mute = nil
      set(v, "D_VOLUME", B.opt.volume)
    end
    return true
  end
  for i = #n.plan, 1, -1 do
    local v = n.plan[i]
    if c > v.from + round_ and seconds(n, v.from + round_) < t - 0.1 * all then
      drop(v)
      table.remove(n.plan, i)
    end
  end
  local _, _, line = r.TimeMap_QNToMeasures(0, qn(t) + 0.001)
  local wait = (at_qn(line) - t) / all
  if n.line and line < n.line + 0.01 or wait < 0.06 or n.line and wait > 0.5 then
    return true
  end
  n.line = line
  local function after(q)
    return select(3, r.TimeMap_QNToMeasures(0, q + 0.001))
  end
  local stop = after(line)
  local function own(q)
    return n.quarters and q or at_qn(q)
  end
  -- the first one, or REAPER stood still: on the line
  if not n.start or n.start < own(line) - 0.02 then
    n.start = own(line)
  end
  if n.start >= own(stop) - 0.02 then
    return true
  end
  while n.start < own(stop) - 0.02 and #n.plan < 64 do
    local lead = seconds(n, n.start) - at_qn(line)
    local v = voice(n, { bar = true, lead = lead > 0.002 and lead or nil })
    if not v then
      return false
    end
    v.from = n.start
    n.plan[#n.plan + 1] = v
    n.start = n.start + round_
  end
  return true
end
-- plays e, from: 0 to 1, where to begin. true, or false and why
function B.play(e, from)
  B.stop()
  if not B.can_play then
    return false, "Listening needs the SWS extension."
  end
  if r.GetPlayState() & 4 ~= 0 then
    return false, "Not while recording."
  end
  local t
  if e.midi then
    t = B.track_for_midi()
    if not t then
      return false, "This is a MIDI loop. Select an instrument track to hear it."
    end
  end
  local src = r.file_exists(e.path) and r.PCM_Source_CreateFromFileEx(e.path, true)
  local len = src and r.GetMediaSourceLength(src) or 0
  if src then
    r.PCM_Source_Destroy(src)
  end
  if len <= 0 then
    return false,
      (r.file_exists(e.path) and "REAPER cannot play this file: " or "This file is gone: ") .. base(
        e.path
      )
  end
  -- quarters, played at 120
  if e.midi then
    len = len / 2
  end
  local n = {
    e = e,
    len = len,
    long = not e.loop and len or e.midi and e.beats / 2 or filled(e, len),
    part = 1,
    midi = midi_voice,
    proj = r.EnumProjects(-1),
    track = t,
    state = r.GetPlayState() & 1,
  }
  if abs(n.long - len) > 1e-5 and r.CF_PCM_Source_SetSectionInfo then
    n.part = n.long / len
  else
    n.long = len
  end
  n.rate, n.semi, n.keep = speed(e, len)
  if from and (from <= 0 or from >= n.part) then
    from = nil
  end
  if e.loop and n.state == 1 and not from then
    n.plan, n.quarters = {}, e.midi or B.opt.tempo
    if not chain(n) then
      for _, v in ipairs(n.plan) do
        drop(v)
      end
      return false, "REAPER's audio is off."
    end
  else
    n.v = voice(n, { loop = e.loop, rate = e.loop and tune(n), from = from and from / n.part })
    if not n.v then
      return false, "REAPER's audio is off."
    end
  end
  now = n
  return true
end
function B.playing()
  return now and now.e
end
function B.position() -- 0 to 1, of the file
  local n = now
  if not n then
    return 0
  end
  local a
  if n.plan then
    local c, _, round_ = clock(n)
    for _, v in ipairs(n.plan) do
      if c >= v.from and (v.on or c < v.from + round_) then
        a = (c - v.from) / round_ % 1
      end
    end
  else
    a = at(n.v)
  end
  return a and max(0, min(1, a * n.part)) or 0
end
local function voices(n)
  return n.plan or { n.v }
end
function B.set_volume(v)
  B.opt.volume = max(0, min(2, v))
  if now then
    for _, x in ipairs(voices(now)) do
      if not x.mute then
        set(x, "D_VOLUME", B.opt.volume)
      end
    end
  end
end
-- called all the time: ends a preview that is over or in the way, follows the tempo of the project.
-- true when something changed
function B.watch()
  local n = now
  if not n then
    return false
  end
  local state = r.GetPlayState()
  if
    state & 4 ~= 0
    or r.EnumProjects(-1) ~= n.proj
    or n.track and not (r.ValidatePtr2(0, n.track, "MediaTrack*") and S.place(n.track) >= 0)
  then
    B.stop()
    return true
  end
  local a, l
  if n.v then
    a, l = at(n.v)
    if not a or not n.e.loop and (1 - a) * l < 0.001 then
      B.stop()
      return true
    end
  end
  -- the project was started or stopped: again in time with it; when it stops the loop goes on from
  -- where it is
  if state & 1 ~= n.state then
    local begins = state & 1 == 1
    n.state = state & 1
    if n.e.loop then
      local p = B.position()
      return B.play(n.e, not begins and p > 0 and p or nil) or true
    end
  end
  local v, semi, keep = speed(n.e, n.len)
  local new = abs(v / n.rate - 1) > 1e-6
  -- Use Project Tempo was switched
  if n.plan and n.quarters ~= (n.e.midi or B.opt.tempo) then
    return B.play(n.e) or true
  end
  if new or semi ~= n.semi or keep ~= n.keep then
    n.rate, n.semi, n.keep = v, semi, keep
    for _, x in ipairs(voices(n)) do
      set(x, "D_PITCH", semi)
      set(x, "B_PPITCH", keep)
      set(x, "D_PLAYRATE", v)
    end
  end
  if n.plan then
    if not chain(n) then
      return B.play(n.e) or true
    end
    return false
  end
  if n.e.loop then
    local again = n.p and a < n.p - 0.5
    n.p = a
    if again then
      n.late = n.after
    end
    if again or new then
      set(n.v, "D_PLAYRATE", tune(n))
    end
  end
  return false
end

-- the picture of the sound: for each column its highest and lowest value (0 to 1), or the notes of
-- a MIDI loop --------------------------------------------
local waves, wave_order, building = {}, {}, nil
local COLUMNS = 400
function B.wave(e) -- nil: not there yet, B.build makes it
  local w = waves[e.path]
  if w then
    return w
  end
  if e.midi then
    w = { notes = {}, beats = e.beats }
    local f = io.open(e.path, "rb")
    if f then
      pcall(READ.mid, f, f:seek("end"), w)
      f:close()
    end
    w.beats = e.beats
    waves[e.path] = w
    wave_order[#wave_order + 1] = e.path
  elseif not building or building.path ~= e.path then
    B.drop_wave()
    building = { path = e.path }
  end
  if #wave_order > 40 then
    waves[table.remove(wave_order, 1)] = nil
  end
  return w
end
-- takes the link and what REAPER wrote beside it away
function B.drop_wave()
  local b = building
  building = nil
  if not b or not b.link then
    return
  end
  if b.src then
    r.PCM_Source_Destroy(b.src)
  end
  os.remove(r.GetPeakFileName(b.link))
  os.remove(b.link .. ".reapeaks")
  os.remove(folder(b.link) .. "/peaks/" .. base(b.link) .. ".reapeaks")
  os.remove(b.link)
end
r.atexit(B.drop_wave)
local links = 0
function B.build(seconds) -- true when a picture was finished
  local b = building
  if not b then
    return false
  end
  if not b.src then
    links = links + 1
    r.RecursiveCreateDirectory(DATA .. "wave", 0)
    -- a link needs special rights on Windows
    b.link = ("%swave/%d-%d.%s"):format(
      DATA,
      floor(r.time_precise() * 1000) % 1000000000,
      links,
      b.path:match("%w+$")
    )
    if S.os ~= "win" then
      os.execute("ln -s " .. quote(b.path) .. " " .. quote(b.link) .. " 2>/dev/null")
    else
      local t = read(b.path)
      if t and #t < 60000000 then
        write(b.link, t)
      end
    end
    b.src = r.PCM_Source_CreateFromFileEx(b.link, true)
    b.len = b.src and r.GetMediaSourceLength(b.src) or 0
    b.more = b.len > 0 and r.PCM_Source_BuildPeaks(b.src, 0) ~= 0
    if b.more then
      return false
    end
  end
  local till = r.time_precise() + seconds
  while b.more do
    if r.PCM_Source_BuildPeaks(b.src, 1) <= 0 then
      r.PCM_Source_BuildPeaks(b.src, 2)
      b.more = false
    elseif r.time_precise() > till then
      return false
    end
  end
  local w = { hi = {}, lo = {} }
  if b.len > 0 then
    local ch = min(2, r.GetMediaSourceNumChannels(b.src))
    local buf = r.new_array(ch * COLUMNS * 2)
    buf.clear()
    local got = r.PCM_Source_GetPeaks(b.src, COLUMNS / b.len, 0, ch, COLUMNS, 0, buf) & 0xFFFFF
    local v = buf.table()
    for i = 0, COLUMNS - 1 do
      local hi, lo = 0, 0
      if i < got then
        for c = 1, ch do
          hi = max(hi, v[i * ch + c])
          lo = min(lo, v[COLUMNS * ch + i * ch + c])
        end
      end
      w.hi[i + 1], w.lo[i + 1] = min(1, hi), max(-1, lo)
    end
  end
  waves[b.path] = w
  wave_order[#wave_order + 1] = b.path
  B.drop_wave()
  return true
end

-- into the project
-- -----------------------------------------------------------------------------------------------------------------------------------
-- its own lock: a line in front of everything that belongs to its regions and plug-ins
local function locked(t)
  local _, s = r.GetTrackStateChunk(t, "", false)
  return (s:match("^(.-)\n<") or s):find("\nLOCK 1") ~= nil
end
local function audio_on(t)
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local k = r.GetActiveTake(r.GetTrackMediaItem(t, i))
    if k then
      return not r.TakeIsMIDI(k)
    end
  end
end
-- why e cannot go onto track t, or nil
function B.why_not(t, e)
  if t == r.GetMasterTrack(0) then
    return "The stereo output holds no regions."
  end
  if r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  if
    on(1135) and (r.SNM_GetIntConfigVar and r.SNM_GetIntConfigVar("projsellock", 0) or 0) & 2 ~= 0
  then
    return "Regions are locked in REAPER. Unlock them first."
  end
  local ok, l = pcall(locked, t)
  if ok and l then
    return "This track is locked. Unlock it first."
  end
  local inst = S.place(t) >= 0
  if
    e.midi
    and not inst
    and r.GetMediaTrackInfo_Value(t, "I_MIDIHWOUT") < 0
    and audio_on(t) ~= false
  then
    return "This is a MIDI loop. It needs a track with an instrument."
  end
  if not e.midi and (inst or audio_on(t) == false) then
    return "This is an audio loop. It needs an audio track."
  end
end
-- a double click takes the selected track when it is right for e: not the head of a stack, nothing that says no
function B.track_for(e)
  local t = r.GetLastTouchedTrack()
  if not (t and r.IsTrackSelected(t)) then
    t = r.GetSelectedTrack(0, 0)
  end
  if
    t
    and t ~= r.GetMasterTrack(0)
    and r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH") ~= 1
    and not B.why_not(t, e)
  then
    return t
  end
end
-- does e lie on track t at pos already?
function B.is_there(t, e, pos)
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local it = r.GetTrackMediaItem(t, i)
    local k = r.GetActiveTake(it)
    if
      k
      and abs(r.GetMediaItemInfo_Value(it, "D_POSITION") - pos) < 1e-4
      and r.GetTakeName(k) == e.name
    then
      return true
    end
  end
  return false
end
-- where a new track goes, by the rule of all new tracks (L.add_track in reapertino_core.lua): below
-- the selected one, below all of a closed stack; below the last track of an
-- open stack it is the last one now. Returns the place and the track that hands the end of the stack on
function B.behind()
  local t = r.GetSelectedTrack(0, r.CountSelectedTracks(0) - 1)
  if not t then
    return r.CountTracks(0)
  end
  local n, d =
    floor(r.GetMediaTrackInfo_Value(t, "IP_TRACKNUMBER")),
    r.GetMediaTrackInfo_Value(t, "I_FOLDERDEPTH")
  if d == 1 and r.GetMediaTrackInfo_Value(t, "I_FOLDERCOMPACT") == 2 then
    while d > 0 and n < r.CountTracks(0) do
      d = d + r.GetMediaTrackInfo_Value(r.GetTrack(0, n), "I_FOLDERDEPTH")
      n = n + 1
    end
    return n
  end
  return n, d < 0 and t or nil
end
-- the file for the project: a copy beside it when REAPER is set so ("copy imported media to project
-- media directory") and the project has a folder
local function same_file(a, b)
  local f, g = io.open(a, "rb"), io.open(b, "rb")
  local same = f and g and f:seek("end") == g:seek("end") or false
  if same then
    f:seek("set")
    g:seek("set")
    while true do
      local x, y = f:read(1 << 20), g:read(1 << 20)
      if x ~= y then
        same = false
        break
      end
      if not x then
        break
      end
    end
  end
  if f then
    f:close()
  end
  if g then
    g:close()
  end
  return same
end
local function for_project(path)
  local dir = S.slash(r.GetProjectPath())
  if not on(40263) or not B.project_folder() or path:sub(1, #dir + 1) == dir .. "/" then
    return path
  end
  local name, ext = base(path):match("^(.*)(%.%w+)$")
  r.RecursiveCreateDirectory(dir, 0)
  for i = 1, 999 do
    local to = dir .. "/" .. name .. (i > 1 and " " .. i or "") .. ext
    if same_file(path, to) then
      return to
    end
    if not r.file_exists(to) then
      local f, g = io.open(path, "rb"), io.open(to, "wb")
      local ok = f and g
      while ok do
        local s = f:read(1 << 20)
        if not s then
          break
        end
        ok = g:write(s)
      end
      if f then
        f:close()
      end
      if g then
        ok = g:close() and ok
      end
      if not ok then
        os.remove(to)
        return nil, "The loop cannot be copied into the folder of the project: " .. dir
      end
      return to
    end
  end
  return path
end
local function lane_of(t) -- fixed lanes: the one that plays
  if r.GetMediaTrackInfo_Value(t, "I_FREEMODE") ~= 2 then
    return
  end
  for i = 0, floor(r.GetMediaTrackInfo_Value(t, "I_NUMFIXEDLANES")) - 1 do
    if r.GetMediaTrackInfo_Value(t, "C_LANEPLAYS:" .. i) > 0 then
      return i
    end
  end
end
-- REAPER's "trim content behind media items": what lies under the new region goes away
local function make_room(t, new, a, b)
  local l = {}
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local it = r.GetTrackMediaItem(t, i)
    if
      it ~= new
      and floor(r.GetMediaItemInfo_Value(it, "C_LOCK")) & 1 == 0
      and r.GetMediaItemInfo_Value(it, "I_FIXEDLANE")
        == r.GetMediaItemInfo_Value(new, "I_FIXEDLANE")
    then
      l[#l + 1] = it
    end
  end
  for _, it in ipairs(l) do
    local p = r.GetMediaItemInfo_Value(it, "D_POSITION")
    local q = p + r.GetMediaItemInfo_Value(it, "D_LENGTH")
    if q > a + 1e-9 and p < b - 1e-9 then
      if q > b + 1e-6 then
        r.SplitMediaItem(it, b)
      end
      if p < a - 1e-6 then
        it = r.SplitMediaItem(it, a)
      end
      if it then
        r.DeleteTrackMediaItem(t, it)
      end
    end
  end
end
-- e as a region at time pos on track t; t nil: on a new track at place n (nil: at the end), last:
-- see B.behind. The caller makes the undo step. Returns the region and the
-- track, or nil and why
function B.place(e, t, pos, n, last)
  local why = t and B.why_not(t, e)
  if why then
    return nil, why
  end
  if not r.file_exists(e.path) then
    return nil, "This file is gone: " .. base(e.path)
  end
  local path = e.path
  if not e.midi then
    path, why = for_project(path)
    if not path then
      return nil, why
    end
  end
  -- MIDI: the notes themselves come into the project. A region that points to the file would change
  -- the user's file when it is edited
  local src = r.PCM_Source_CreateFromFileEx(path, false)
  local len = src and r.GetMediaSourceLength(src) or 0
  if len <= 0 then
    if src then
      r.PCM_Source_Destroy(src)
    end
    return nil, "REAPER cannot read this file: " .. base(e.path)
  end
  pos = max(0, pos)
  local new = not t
  if new then
    n = n or r.CountTracks(0)
    r.InsertTrackAtIndex(n, true)
    t = r.GetTrack(0, n)
    r.GetSetMediaTrackInfo_String(t, "P_NAME", e.name, true)
    if last then
      r.SetMediaTrackInfo_Value(
        t,
        "I_FOLDERDEPTH",
        r.GetMediaTrackInfo_Value(last, "I_FOLDERDEPTH")
      )
      r.SetMediaTrackInfo_Value(last, "I_FOLDERDEPTH", 0)
    end
    -- as the new tracks of the control bar
    r.SetTrackColor(t, e.midi and r.ColorToNative(58, 166, 85) or r.ColorToNative(52, 120, 212))
    r.SetMediaTrackInfo_Value(t, "I_RECMON", e.midi and 1 or 0)
    if e.midi then
      r.SetMediaTrackInfo_Value(t, "I_RECINPUT", 4096 | 63 << 5)
    end
    r.SetOnlyTrackSelected(t)
  end
  local rate, long, semi = B.fit(e, pos, len)
  local it = r.AddMediaItemToTrack(t)
  local tk = r.AddTakeToMediaItem(it)
  r.SetMediaItemTake_Source(tk, src)
  local lane = lane_of(t)
  if lane then
    r.SetMediaItemInfo_Value(it, "I_FIXEDLANE", lane)
  end
  -- a loop follows the tempo of the project from now on, a one-shot and a loop in its own tempo
  -- only keep their place in the bar
  r.SetMediaItemInfo_Value(it, "C_BEATATTACHMODE", (e.midi or e.loop and B.opt.tempo) and 1 or 2)
  r.SetMediaItemInfo_Value(it, "D_FADEINLEN", 0)
  r.SetMediaItemInfo_Value(it, "D_FADEOUTLEN", 0)
  r.SetMediaItemInfo_Value(it, "B_LOOPSRC", 0)
  r.SetMediaItemInfo_Value(it, "D_POSITION", pos)
  r.SetMediaItemInfo_Value(it, "D_LENGTH", long)
  r.GetSetMediaItemTakeInfo_String(tk, "P_NAME", e.name, true)
  r.SetMediaItemTakeInfo_Value(tk, "B_PPITCH", 1)
  r.SetMediaItemTakeInfo_Value(tk, "D_PLAYRATE", rate)
  if semi ~= 0 then
    r.SetMediaItemTakeInfo_Value(tk, "D_PITCH", semi)
  end
  -- ... inside as well: REAPER stretches it anew between the changes of the tempo. 5, "no pre-echo
  -- reduction", is the only way that is not up to 20 ms late then
  if e.loop and not e.midi and B.opt.tempo then
    r.SetMediaItemInfo_Value(it, "C_AUTOSTRETCH", 1)
    r.SetMediaItemTakeInfo_Value(tk, "I_STRETCHFLAGS", 5)
  end
  if on(41117) then
    make_room(t, it, pos, pos + long)
  end
  r.SelectAllMediaItems(0, false)
  r.SetMediaItemSelected(it, true)
  r.UpdateItemInProject(it)
  if not e.midi then
    B.peaks = { src = src, item = it, more = r.PCM_Source_BuildPeaks(src, 0) ~= 0 }
  end
  return it, t, new
end
-- the waveform of the region that was placed last. true when it is ready
function B.finish_peaks(seconds)
  local p = B.peaks
  if not p then
    return false
  end
  if not r.ValidatePtr2(0, p.item, "MediaItem*") then
    B.peaks = nil
    return false
  end
  local till = r.time_precise() + seconds
  while p.more do
    if r.PCM_Source_BuildPeaks(p.src, 1) <= 0 then
      r.PCM_Source_BuildPeaks(p.src, 2)
      p.more = false
    elseif r.time_precise() > till then
      return false
    end
  end
  B.peaks = nil
  r.UpdateArrange()
  return true
end

-- a region becomes a loop of the user, a file in "My Loops"
-- ------------------------------------------------------------------------------------------------
-- Audio: the region as it sounds without its track (speed, pitch, fades, volume, its curves and its
-- own plug-ins), as WAV with 24 bit; tempo and beats stand in an ACID
-- chunk, the key in a tag. MIDI: its notes with tempo and key. Runs in a coroutine, the result in
-- B.exported = {path} or {why = text}
-- a name that every disk takes: no signs that mean something, not longer than 200 bytes, never half
-- a letter
function B.file_name(s)
  s = clean(s):gsub('[/\\:*?"<>|%c]', " "):gsub("^%s+", ""):gsub("%s+$", "")
  if #s > 200 then
    s = s:sub(1, (utf8.offset(s, 0, 201) or 201) - 1):gsub("%s+$", "")
  end
  return s
end
local function free_name(kind, name, ext)
  local d = B.mine .. (kind and "/" .. B.kind[kind] or "")
  r.RecursiveCreateDirectory(d, 0)
  for i = 1, 9999 do
    local p = d .. "/" .. name .. (i > 1 and " " .. i or "") .. ext
    if not r.file_exists(p) then
      return p
    end
  end
end
local function chunk(id, s)
  return id .. string.pack("<I4", #s) .. s .. (#s % 2 == 1 and "\0" or "")
end
local function text_frame(id, s)
  return id .. string.pack(">I4I2", #s + 1, 0) .. "\0" .. s
end
-- what the region is: {name, beats, tempo, loop, midi, key}, or nil and why
function B.describe(it)
  local tk = r.GetActiveTake(it)
  if not tk then
    return nil, "This region is empty."
  end
  local a = r.GetMediaItemInfo_Value(it, "D_POSITION")
  local len = r.GetMediaItemInfo_Value(it, "D_LENGTH")
  local beats = qn(a + len) - qn(a)
  local q = round(beats)
  local midi = r.TakeIsMIDI(tk)
  if len > 600 then
    return nil, "This region is longer than ten minutes."
  end
  if r.GetMediaItemInfo_Value(it, "B_MUTE") == 1 then
    return nil, "This region is muted. Unmute it first."
  end
  if
    r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(it), "I_FREEMODE") == 2
    and r.GetMediaItemInfo_Value(it, "C_LANEPLAYS") == 0
  then
    return nil, "This region lies in a lane that is not heard."
  end
  local name = B.file_name((legal(r.GetTakeName(tk)):gsub("%.%w%w%w%w?$", "")))
  if not name:find("%w") and not name:find("[\x80-\xFF]") then
    name = "Loop"
  end
  local e = {
    name = name,
    midi = midi,
    a = a,
    len = len,
    tempo = beats * 60 / len,
    beats = q,
    loop = midi or q >= 1 and abs(beats - q) < 0.01,
    take = tk,
    item = it,
  }
  e.kind = kind_of(name, { select(2, r.GetTrackName(r.GetMediaItem_Track(it))) })
  return e
end
local function write_midi(d, path, key)
  local ok, all = r.MIDI_GetAllEvts(d.take, "")
  if not ok then
    return false
  end
  -- a repeated region holds its notes once: the last event is the end of a round
  local list, p, ppq, q0 = {}, 1, 0, qn(d.a)
  while p <= #all do
    local off, flags, msg
    off, flags, msg, p = string.unpack("i4Bs4", all, p)
    ppq = ppq + off
    list[#list + 1] = { ppq, flags & 2 == 0 and msg or "" }
  end
  local long = #list > 0 and list[#list][1] or 0
  list[#list] = nil
  local first, till = 0, 0
  if r.GetMediaItemInfo_Value(d.item, "B_LOOPSRC") == 1 and long > 0 then
    first = floor(r.MIDI_GetPPQPosFromProjTime(d.take, d.a + 1e-6) / long)
    till =
      max(first, math.ceil(r.MIDI_GetPPQPosFromProjTime(d.take, d.a + d.len - 1e-6) / long) - 1)
  end
  local s = song(d.beats > 0 and d.beats or 1)
  local function at_(x)
    return r.MIDI_GetProjQNFromPPQPos(d.take, x) - q0
  end
  for k = first, till do
    for _, e in ipairs(list) do
      s.add(at_(e[1] + k * long), e[2])
    end
    if k < till then
      s.close(at_((k + 1) * long))
    end
  end
  local head = {
    "\0\xFF\x51\3" .. string.pack(">I3", round(6e7 / d.tempo)),
    "\0\xFF\x03" .. vary(#d.name) .. d.name,
  }
  if key and key < 24 then
    local m = scale(key)
    local sf = m * 7 % 12
    if sf > 6 then
      sf = sf - 12
    end
    head[3] = "\0\xFF\x59\2" .. string.pack("bB", sf, key >= 12 and 1 or 0)
  end
  return write(path, s.text(table.concat(head)))
end
-- the sound of the track as it is now, but of this region only: what else lies there is silent for
-- this moment. It stays as it is even when the project goes on changing
local function sound_of(d)
  local t, l = r.GetMediaItem_Track(d.item), {}
  for i = 0, r.CountTrackMediaItems(t) - 1 do
    local it = r.GetTrackMediaItem(t, i)
    local a = r.GetMediaItemInfo_Value(it, "D_POSITION")
    if
      it ~= d.item
      and a < d.a + d.len
      and a + r.GetMediaItemInfo_Value(it, "D_LENGTH") > d.a
      and r.GetMediaItemInfo_Value(it, "B_MUTE") == 0
    then
      l[#l + 1] = it
      r.SetMediaItemInfo_Value(it, "B_MUTE", 1)
    end
  end
  local ok, acc = pcall(r.CreateTrackAudioAccessor, t)
  for _, it in ipairs(l) do
    r.SetMediaItemInfo_Value(it, "B_MUTE", 0)
  end
  return ok and acc or nil
end
local function write_audio(d, path, key)
  local src = r.GetMediaItemTake_Source(d.take)
  while r.GetMediaSourceParent(src) do
    src = r.GetMediaSourceParent(src)
  end
  local sr, ch = r.GetMediaSourceSampleRate(src), min(2, max(1, r.GetMediaSourceNumChannels(src)))
  if
    r.GetMediaItemTakeInfo_Value(d.take, "D_PAN") ~= 0
    or r.GetTakeEnvelopeByName(d.take, "Pan")
    or r.TakeFX_GetCount(d.take) > 0
  then
    ch = 2
  end
  if sr < 8000 then
    sr = 44100
  end
  local all = round(d.len * sr)
  local f = io.open(path .. ".part", "wb")
  if not f then
    return false
  end
  local fail = function()
    f:close()
    os.remove(path .. ".part")
    return false
  end
  local root = key and key % 12 + 60 or 60
  local more = chunk("fmt ", string.pack("<I2I2I4I4I2I2", 1, ch, sr, sr * ch * 3, ch * 3, 24))
  local size = all * ch * 3
  local tail = d.loop
      and chunk(
        "acid",
        string.pack(
          "<I4I2I2fI4I2I2f",
          (key and 2 or 0) | 4,
          root,
          0x8000,
          0,
          d.beats,
          4,
          4,
          d.tempo
        )
      )
    or ""
  if key then
    local t = text_frame("TKEY", B.key_name(key))
      .. text_frame("TBPM", ("%d"):format(round(d.tempo)))
    local n = #t
    tail = tail
      .. chunk(
        "id3 ",
        "ID3\3\0\0" .. string.char(n >> 21 & 127, n >> 14 & 127, n >> 7 & 127, n & 127) .. t
      )
  end
  if
    not f:write(
      "RIFF",
      string.pack("<I4", 4 + #more + 8 + size + size % 2 + #tail),
      "WAVE",
      more,
      "data",
      string.pack("<I4", size)
    )
  then
    return fail()
  end
  local acc = d.sound
  if not acc then
    return fail()
  end
  local BLOCK = 512
  local buf
  local at_ = 0
  local done
  local ok, why = pcall(function()
    while at_ < all do
      if not r.ValidatePtr2(d.proj, d.item, "MediaItem*") then
        done = false
        return
      end
      local n = min(BLOCK, all - at_)
      local got, o = nil, {}
      -- in a coroutine REAPER reads nothing and says nothing: B.export_step does this for us
      local v = coroutine.yield(function()
        buf = buf or r.new_array(BLOCK * ch)
        buf.clear()
        got = r.GetAudioAccessorSamples(acc, sr, ch, d.a + at_ / sr, BLOCK, buf)
        return buf.table(1, n * ch)
      end)
      if not got or got < 0 then
        done = false
        return
      end
      for i = 0, n - 1 do
        for c = 1, ch do
          local x = floor(v[i * ch + c] * 8388607 + 0.5)
          o[#o + 1] = string.pack("<i3", x > 8388607 and 8388607 or x < -8388608 and -8388608 or x)
        end
      end
      if not f:write(table.concat(o)) then
        done = false
        return
      end
      at_ = at_ + n
    end
    done = true
  end)
  if not ok or not done then
    return fail()
  end
  if not (f:write(size % 2 == 1 and "\0" or "", tail) and f:close()) then
    os.remove(path .. ".part")
    return false
  end
  return os.rename(path .. ".part", path) and true or false
end
local export, answer
function B.export(d, name, kind, key) -- d: from B.describe
  if d.sound then
    r.DestroyAudioAccessor(d.sound)
  end
  name = B.file_name(name)
  d.name, d.proj = name, r.EnumProjects(-1)
  B.exported, answer = nil, nil
  d.sound = not d.midi and sound_of(d) or nil
  export = coroutine.create(function()
    local path = free_name(kind, name, d.midi and ".mid" or ".wav")
    local ok = path and (d.midi and write_midi or write_audio)(d, path, key)
    if d.sound then
      local a = d.sound
      d.sound = nil
      coroutine.yield(function()
        r.DestroyAudioAccessor(a)
      end)
    end
    B.exported = ok and { path = path } or { why = "The loop cannot be written into " .. B.mine }
  end)
end
function B.export_step(seconds) -- true when it has just ended
  if not export then
    return false
  end
  local till = r.time_precise() + seconds
  repeat
    local ok, why = coroutine.resume(export, answer)
    answer = ok and type(why) == "function" and why() or nil
    if not ok then
      B.exported = { why = tostring(why):match("^[^\n]*") }
    end
    if coroutine.status(export) == "dead" then
      export = nil
      return true
    end
  until r.time_precise() >= till
  return false
end
return B
