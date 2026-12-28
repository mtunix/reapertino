-- What an audio or MIDI file is, for the loop browser: a loop or a one-shot, its tempo, beats, key
-- and instrument. Files are only read.
--
-- A file says it itself (ACID and Apple Loops chunks, text tags), or its name and folders say it
-- ("Funk 124bpm Am.wav" in "Drums"), or the length gives it away: cut to whole bars at a whole
-- tempo. LoopFiles.examine puts all of it together. Used by reapertino_loop_browser.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local Keys = dofile(HERE .. "reapertino_loop_keys.lua")
local Midi = dofile(HERE .. "reapertino_loop_midi.lua")
local TrackNames = dofile(HERE .. "reapertino_track_names.lua")
local base_name, folder_of = Helpers.base_name, Helpers.folder_of
local valid_utf8, tidy, round = Helpers.valid_utf8, Helpers.tidy, Helpers.round
local valid_tempo = Midi.valid_tempo
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local LoopFiles = { valid_tempo = valid_tempo }

-- ---------------- File types and instruments ----------------

-- File ending -> the reader below; "": there is none, REAPER says how long it is.
-- RX2 is missing: REAPER for Linux has nothing that plays it.
LoopFiles.TYPES = {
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

-- key, title. The order is the order of the filters
LoopFiles.KINDS = {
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

-- the symbol that reapertino_track_names.lua finds for a name -> kind
local KIND_OF_SYMBOL = {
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

-- The kind of a loop from its name and its folders, the innermost folder last.
function LoopFiles.kind_of(name, folders)
  local function kind_in(text)
    local symbol = TrackNames.match(text)
    if symbol and symbol ~= "loop" then
      return KIND_OF_SYMBOL[symbol]
    end
  end
  -- "OH" is a hi-hat, but not in "Vocals/Oh Yeah": short words count last
  local long_words = (" " .. name .. " "):gsub("%f[%w]%w%w?%f[%W]", " ")
  local kind = kind_in(long_words)
  if kind then
    return kind
  end
  for i = #folders, 1, -1 do
    kind = kind_in(folders[i])
    if kind then
      return kind
    end
  end
  return KIND_OF_SYMBOL[TrackNames.match(name) or ""]
end

-- ---------------- Limits ----------------

-- numbers from here on are nonsense
local BEATS_LIMIT, BEATS_PER_BAR_LIMIT = 4096, 33
-- bytes; a tag that is larger holds pictures
local MAX_TAG_SIZE = 1 << 20
-- how many parts of a file are looked at
local MAX_CHUNKS, MAX_BLOCKS = 64, 32
-- seconds; longer files without a tempo of their own are recordings, no loops
local MAX_GUESSED_LENGTH = 60

local OPUS_SAMPLE_RATE = 48000

-- ---------------- Text tags inside a file ----------------
-- The readers fill a table "facts":
--   length           in seconds
--   sample_rate
--   tempo, beats, beats_per_bar
--   key              see reapertino_loop_keys.lua
--   root, unity      the note that it is played with, 0 to 11
--   one_shot         true: a one-shot, false: a loop, nil: the file does not say it
--   is_drums, is_c_major   MIDI, see reapertino_loop_midi.lua

local function read_at(file, position, size)
  if not file:seek("set", position) then
    return ""
  end
  return file:read(size) or ""
end

local function first_number(text)
  return tonumber((text:gsub(",", "."):match("%d+%.?%d*")))
end

local TEMPO_TAGS = { TBPM = true, BPM = true, TEMPO = true }
local KEY_TAGS = { TKEY = true, KEY = true, INITIALKEY = true }

-- a text tag, however it is called in this kind of file
local function read_tag(facts, name, value)
  name = name:upper()
  if TEMPO_TAGS[name] then
    facts.tempo = facts.tempo or valid_tempo(first_number(value))
  elseif KEY_TAGS[name] then
    facts.key = facts.key or Keys.parse(value, true)
  end
end

-- four bytes with seven bits each
local function seven_bit_number(byte1, byte2, byte3, byte4)
  return byte1 << 21 | byte2 << 14 | byte3 << 7 | byte4
end

local function read_id3(facts, text)
  if text:sub(1, 3) ~= "ID3" or #text < 10 then
    return
  end
  local version = text:byte(4)
  local position = 11
  while position + 10 <= #text do
    local id = text:sub(position, position + 3)
    if not id:match("^[A-Z0-9]+$") then
      break
    end
    local size
    if version >= 4 then
      size = seven_bit_number(text:byte(position + 4, position + 7))
    else
      size = string.unpack(">I4", text, position + 4)
    end
    if (id == "TBPM" or id == "TKEY") and size > 1 and size < 200 then
      -- behind the head and the byte for the encoding
      local value = text:sub(position + 11, position + 9 + size):gsub("[%z\xFF\xFE]", "")
      read_tag(facts, id, value)
    end
    position = position + 10 + size
  end
end

-- the comments of FLAC and OGG; they begin at this position of the text
local function read_vorbis_comments(facts, text, position)
  -- a broken file says nothing, that is no fault
  pcall(function()
    local _, comment_count, comment
    _, position = string.unpack("<s4", text, position)
    comment_count, position = string.unpack("<I4", text, position)
    for _ = 1, min(comment_count, 200) do
      comment, position = string.unpack("<s4", text, position)
      local name, value = comment:match("^([^=]+)=(.*)$")
      if name then
        read_tag(facts, name, value)
      end
    end
  end)
end

-- ---------------- Readers, one for each kind of file ----------------
-- They get the open file, its size and the facts to fill.
local READERS = { mid = Midi.read }

local function valid_beats(beats)
  return beats > 0 and beats < BEATS_LIMIT
end

local function valid_beats_per_bar(numerator)
  if numerator > 0 and numerator < BEATS_PER_BAR_LIMIT then
    return numerator
  end
  return nil
end

-- Calls read_chunk(id, size, position of the content) for the chunks of a WAV or AIFF file. It may
-- return another size. head_format: how id and size are stored.
local function each_chunk(file, file_size, head_format, read_chunk)
  local position = 12
  for _ = 1, MAX_CHUNKS do
    if position + 8 > file_size then
      break
    end
    local head = read_at(file, position, 8)
    if #head < 8 then
      break
    end
    local id, size = string.unpack(head_format, head)
    size = read_chunk(id, size, position + 8) or size
    -- they begin at even places
    position = position + 8 + size + (size & 1)
  end
end

-- "acid": what ACID writes into its loops
local function read_acid_chunk(content, facts)
  local IS_ONE_SHOT, HAS_ROOT = 1, 2
  local flags, root, _, _, beats, _, numerator, tempo = string.unpack("<I4I2I2fI4I2I2f", content)
  facts.one_shot = flags & IS_ONE_SHOT ~= 0
  if flags & HAS_ROOT ~= 0 and root < 128 then
    facts.root = root % 12
  end
  if not facts.one_shot and valid_beats(beats) then
    facts.beats = beats
    facts.beats_per_bar = valid_beats_per_bar(numerator)
    local is_number = tempo == tempo
    if is_number then
      facts.tempo = valid_tempo(tempo)
    end
  end
end

function READERS.wav(file, file_size, facts)
  if read_at(file, 0, 12):sub(9, 12) ~= "WAVE" then
    return
  end
  local PCM, FLOAT, EXTENSIBLE = 1, 3, 0xFFFE
  local bytes_per_second, data_size
  each_chunk(file, file_size, "<c4I4", function(id, size, position)
    if id == "fmt " and size >= 16 then
      local format, _, sample_rate, rate = string.unpack("<I2I2I4I4", read_at(file, position, 12))
      if format == PCM or format == FLOAT or format == EXTENSIBLE then
        bytes_per_second = rate > 0 and rate or nil
      end
      facts.sample_rate = sample_rate
    elseif id == "data" then
      local rest_of_file = file_size - position
      data_size = min(size, rest_of_file)
      -- a file whose size was never filled in
      if size == 0xFFFFFFFF then
        data_size = rest_of_file
        return rest_of_file
      end
    elseif id == "acid" and size >= 24 then
      read_acid_chunk(read_at(file, position, 24), facts)
    elseif id == "smpl" and size >= 36 then
      -- 60 stands there when nobody chose a note
      local unity = string.unpack("<I4", read_at(file, position + 12, 4))
      if unity > 0 and unity < 128 and unity ~= 60 then
        facts.unity = unity % 12
      end
    elseif (id == "id3 " or id == "ID3 ") and size < MAX_TAG_SIZE then
      read_id3(facts, read_at(file, position, size))
    end
  end)
  if bytes_per_second and data_size then
    facts.length = data_size / bytes_per_second
  end
end

-- "basc": what Apple Loops hold. The tempo follows from the length.
local function read_apple_loop_chunk(content, facts)
  local SCALE_MINOR, SCALE_MAJOR, SCALE_NEITHER = 1, 2, 3
  local _, beats, root, scale, numerator, denominator, one_shot =
    string.unpack(">I4I4I2I2I2I2I2", content)
  facts.one_shot = one_shot == 1
  if valid_beats(beats) and not facts.one_shot then
    facts.beats = beats
    facts.beats_per_bar = denominator > 0 and valid_beats_per_bar(numerator) or nil
  end
  if root == 0 or root >= 128 then
    return
  end
  if scale == SCALE_MINOR then
    facts.key = root % 12 + 12
  elseif scale == SCALE_MAJOR then
    facts.key = root % 12
  elseif scale ~= SCALE_NEITHER then
    facts.root = root % 12
  end
end

function READERS.aif(file, file_size, facts)
  local form = read_at(file, 0, 12):sub(9, 12)
  if form ~= "AIFF" and form ~= "AIFC" then
    return
  end
  each_chunk(file, file_size, ">c4I4", function(id, size, position)
    if id == "COMM" and size >= 18 then
      -- the sample rate is a floating point number of 80 bits
      local _, frames, _, exponent, mantissa =
        string.unpack(">I2I4I2I2I8", read_at(file, position, 18))
      local sample_rate = (mantissa >> 11) * 2.0 ^ ((exponent & 0x7FFF) - 16383 - 52)
      if sample_rate > 0 then
        facts.length = frames / sample_rate
        facts.sample_rate = sample_rate
      end
    elseif id == "basc" and size >= 18 then
      read_apple_loop_chunk(read_at(file, position, 18), facts)
    elseif id == "ID3 " and size < MAX_TAG_SIZE then
      read_id3(facts, read_at(file, position, size))
    end
  end)
end

function READERS.flac(file, file_size, facts)
  local STREAM_INFO, VORBIS_COMMENT = 0, 4
  if read_at(file, 0, 4) ~= "fLaC" then
    return
  end
  local position = 4
  for _ = 1, MAX_BLOCKS do
    local head = read_at(file, position, 4)
    if #head < 4 then
      break
    end
    local bits = string.unpack(">I4", head)
    local is_last, kind, size = bits >> 31 == 1, bits >> 24 & 127, bits & 0xFFFFFF
    if kind == STREAM_INFO and size >= 18 then
      -- 20 bits sample rate, 8 bits format, 36 bits number of samples
      local info = string.unpack(">I8", read_at(file, position + 14, 8))
      local sample_rate, sample_count = info >> 44, info & 0xFFFFFFFFF
      if sample_rate > 0 and sample_count > 0 then
        facts.length = sample_count / sample_rate
        facts.sample_rate = sample_rate
      end
    elseif kind == VORBIS_COMMENT and size < MAX_TAG_SIZE then
      read_vorbis_comments(facts, read_at(file, position + 4, size), 1)
    end
    position = position + 4 + size
    if is_last or position > file_size then
      break
    end
  end
end

-- the place of the last page of an OGG file in this text
local function last_ogg_page(text)
  local position, last = 1, nil
  while true do
    position = text:find("OggS", position, true)
    if not position or #text < position + 13 then
      return last
    end
    last = position
    position = position + 4
  end
end

function READERS.ogg(file, file_size, facts)
  local HEAD_SIZE, TAIL_SIZE = 16384, 66000
  local head = read_at(file, 0, HEAD_SIZE)
  if head:sub(1, 4) ~= "OggS" then
    return
  end
  -- samples at the beginning that are not played
  local sample_rate, skipped = 0, 0
  local vorbis_info = head:find("\1vorbis", 1, true)
  local opus_info = head:find("OpusHead", 1, true)
  if vorbis_info then
    sample_rate = string.unpack("<I4", head, vorbis_info + 12)
  elseif opus_info then
    sample_rate = OPUS_SAMPLE_RATE
    skipped = string.unpack("<I2", head, opus_info + 10)
  end

  local vorbis_tags = head:find("\3vorbis", 1, true)
  local opus_tags = head:find("OpusTags", 1, true)
  if vorbis_tags then
    read_vorbis_comments(facts, head, vorbis_tags + 7)
  elseif opus_tags then
    read_vorbis_comments(facts, head, opus_tags + 8)
  end

  -- the last page says how many samples there are
  local tail = read_at(file, max(0, file_size - TAIL_SIZE), TAIL_SIZE)
  local page = last_ogg_page(tail)
  if page and sample_rate > 0 then
    local sample_count = string.unpack("<i8", tail, page + 6)
    if sample_count > skipped then
      facts.length = (sample_count - skipped) / sample_rate
      facts.sample_rate = sample_rate
    end
  end
end

function READERS.mp3(file, _, facts)
  local head = read_at(file, 0, 10)
  if head:sub(1, 3) ~= "ID3" or #head < 10 then
    return
  end
  local tag_size = 10 + seven_bit_number(head:byte(7, 10))
  read_id3(facts, read_at(file, 0, min(MAX_TAG_SIZE, tag_size)))
end

function READERS.caf(file, file_size, facts)
  if read_at(file, 0, 4) ~= "caff" then
    return
  end
  local position = 8
  for _ = 1, MAX_BLOCKS do
    local head = read_at(file, position, 12)
    if #head < 12 then
      break
    end
    local id, size = string.unpack(">c4i8", head)
    if size < 0 then
      break
    end
    if id == "info" and size < 1 << 16 then
      local info = read_at(file, position + 16, size - 4)
      for name, value in info:gmatch("([^%z]+)%z([^%z]*)%z") do
        name = name:lower()
        if name == "tempo" then
          read_tag(facts, "BPM", value)
        elseif name == "key signature" then
          read_tag(facts, "KEY", value)
        elseif name == "beat count" then
          local beats = tonumber(value)
          if beats and valid_beats(beats) then
            facts.beats = floor(beats)
          end
        end
      end
    end
    position = position + 12 + size
    if position >= file_size then
      break
    end
  end
end

-- What the file says about itself. nil when it cannot be opened.
local function read_facts(path, type, size)
  local facts = {}
  local reader = READERS[type]
  if not reader then
    return facts
  end
  local file = io.open(path, "rb")
  if not file then
    return nil
  end
  -- a broken file says nothing, that is no fault
  pcall(reader, file, size, facts)
  file:close()
  return facts
end

-- REAPER knows the length of everything that it can play.
local function length_from_reaper(path)
  local source = r.PCM_Source_CreateFromFileEx(path, true)
  if not source then
    return nil
  end
  local length, is_in_beats = r.GetMediaSourceLength(source)
  r.PCM_Source_Destroy(source)
  if length and length > 0 and not is_in_beats then
    return length
  end
  return nil
end

-- ---------------- What names say ----------------

-- "124bpm" or "bpm 124" in a text in small letters. Returns the tempo and where it stands.
local function find_tempo(text)
  local first, last, tempo = text:find("%f[%d](%d+%.?%d*)%s*bpm")
  if not tempo then
    first, last, tempo = text:find("bpm%s*(%d+%.?%d*)")
  end
  tempo = valid_tempo(tonumber(tempo))
  if tempo then
    return tempo, first, last
  end
end

-- A number alone, when the length of the file agrees with this tempo.
local function find_fitting_number(text, fits_length)
  local position = 1
  while true do
    local first, last, number = text:find("%s(%d%d%d?%.?%d*)%f[%s]", position)
    if not first then
      return nil
    end
    number = tonumber(number)
    if number and number >= 60 and number <= 200 and fits_length(number) then
      return number, first, last
    end
    position = last
  end
end

local MODE_WORDS = { minor = true, major = true, min = true, maj = true }

-- "Am", "F# minor"
local function find_key(text)
  local words = {}
  for word in text:gmatch("%S+") do
    words[#words + 1] = word
  end
  for i, word in ipairs(words) do
    local next_word = (words[i + 1] or ""):lower()
    local key
    if MODE_WORDS[next_word] and word:match("^[A-Ga-g][#b]?$") then
      key = Keys.parse(word .. next_word, true)
    else
      key = Keys.parse(word)
    end
    if key then
      return key
    end
  end
end

-- Tempo and key in the name of a file or folder. fits_length(tempo): does the length of the file
-- agree with this tempo? Returns the tempo, whether that is sure ("124bpm", not only a number) and
-- the key.
local function read_name(name, fits_length)
  local text = name:gsub("♯", "#"):gsub("♭", "b"):gsub("[_%-%(%)%[%],;+]", " ")
  text = " " .. text .. " "
  local lower_text = text:lower()
  local tempo, first, last = find_tempo(lower_text)
  local is_sure = tempo ~= nil
  if not tempo and fits_length then
    tempo, first, last = find_fitting_number(lower_text, fits_length)
  end
  local key = find_key(text)
  -- a single letter means a key only beside the tempo: "124 A"; elsewhere it is "Take A"
  if not key and tempo then
    local letter = text:sub(last + 1):match("^%s+([A-G])%s")
      or text:sub(1, first):match("%s([A-G])%s*$")
    if letter then
      key = Keys.parse(letter, true)
    end
  end
  return tempo, is_sure, key
end

-- "one-shot", "loop" or nil. Both words, as in "Loops and One-Shots", say nothing.
local function loop_word_in(name)
  local text = " " .. name:lower():gsub("[_%-%.%d]", " ") .. " "
  local says_one_shot = text:find("%sone%s?shots?%s") or text:find("%soneshots?%s")
  local says_loop = text:find("%f[%a]loops?%f[%A]") or text:find("loops?%s")
  if says_one_shot and not says_loop then
    return "one-shot"
  elseif says_loop and not says_one_shot then
    return "loop"
  end
end

local function find_loop_word(name, folders)
  local word = loop_word_in(name)
  for i = #folders, 1, -1 do
    word = word or loop_word_in(folders[i])
  end
  return word
end

-- ---------------- Tempo and beats of an audio file ----------------

-- How many beats this length holds at this tempo, nil when they are not whole ones.
local function whole_beats(length, tempo, tolerance)
  local beats = length * tempo / 60
  local whole = round(beats)
  if whole >= 1 and abs(beats - whole) <= max(tolerance, beats * 0.004) then
    return whole
  end
  return nil
end

-- one of the three innermost folders may say the tempo of all files in it
local function tempo_from_folders(folders, length, tolerance)
  for i = #folders, max(1, #folders - 2), -1 do
    local tempo, is_sure = read_name(folders[i])
    if tempo and is_sure and whole_beats(length, tempo, tolerance) then
      return tempo
    end
  end
end

-- Four beats in a bar first. 12 and 24 beats also stand for bars with three.
local GUESSED_BEATS = { 4, 8, 16, 32, 64, 12, 24 }

-- No word about the tempo: a file that is cut to whole bars at a whole tempo, to a few samples, is
-- a loop. Else only when its name says so. Returns tempo and beats, or nil.
local function guess_tempo(length, facts, type, says_loop)
  local tempo, beats
  local is_exact = false
  -- MP3 and OGG files are not cut to the sample
  local can_be_exact = type ~= "mp3" and type ~= "ogg"
  local three_samples = 3 / (facts.sample_rate or 44100)
  for _, tried_beats in ipairs(GUESSED_BEATS) do
    local tried = tried_beats * 60 / length
    if tried >= 70 and tried < 180 then
      local error_in_seconds = abs(length - tried_beats * 60 / round(tried))
      -- three beats in a bar: too many tempos would fit
      local in_three = tried_beats % 12 == 0
      if can_be_exact and error_in_seconds <= three_samples and tried_beats ~= 12 then
        if not is_exact or abs(tried - 120) < abs(tempo - 120) then
          tempo, beats, is_exact = round(tried), tried_beats, true
        end
      elseif says_loop and not is_exact and not in_three then
        -- the one nearest to 115
        if not tempo or abs(math.log(tried / 115)) < abs(math.log(tempo / 115)) then
          tempo, beats = tried, tried_beats
        end
      end
    end
  end
  if tempo and length >= 1 and length <= MAX_GUESSED_LENGTH then
    return tempo, beats
  end
end

-- How many beats an audio loop has whose tempo is known. nil: it is too short, a one-shot.
local function count_beats(length, tempo, facts, says_loop, tolerance)
  local beats = length * tempo / 60
  if facts.beats and abs(beats - facts.beats) < 1 then
    return facts.beats
  end
  local whole = whole_beats(length, tempo, tolerance)
  if whole then
    return whole
  end
  if beats < 2 then
    return nil
  end
  -- a loop with a tail: only its whole bars; a phrase: up to the next beat
  if says_loop and beats >= 4 then
    return floor(beats / 4 + 0.02) * 4
  end
  return floor(beats) + 1
end

-- ---------------- Everything together ----------------

local function complete_midi(entry, facts)
  local bar = entry.num or 4
  entry.beats = max(1, floor((facts.beats - 0.05) / bar) + 1) * bar
  entry.tempo = facts.tempo or 120
  local _, _, key_in_name = read_name(entry.name)
  entry.key = key_in_name
  -- C major is also what stands there when nobody chose a key
  if not key_in_name and not facts.is_c_major then
    entry.key = facts.key
  end
end

local function audio_key(entry, facts, key_in_name)
  if key_in_name or facts.key then
    return key_in_name or facts.key
  end
  local root = facts.root or facts.unity
  if root and entry.kind ~= "drums" and entry.kind ~= "perc" then
    return root + 24
  end
  return nil
end

local function complete_audio(entry, facts, type, folders)
  local length = facts.length
  -- an MP3 begins and ends with silence
  local tolerance = type == "mp3" and 0.15 or 0.03
  local named_tempo, is_sure, key_in_name = read_name(entry.name, function(tempo)
    local beats = whole_beats(length, tempo, tolerance)
    return beats and beats % 4 == 0
  end)
  named_tempo = named_tempo or tempo_from_folders(folders, length, tolerance)
  local loop_word = find_loop_word(entry.name, folders)
  entry.key = audio_key(entry, facts, key_in_name)

  -- Apple Loops
  if facts.beats and not facts.tempo then
    facts.tempo = valid_tempo(facts.beats * 60 / length)
  end
  -- numbers that were never filled in
  if facts.tempo and facts.beats and not named_tempo then
    local error_in_beats = abs(length * facts.tempo / 60 - facts.beats)
    if error_in_beats > max(1, facts.beats * 0.1) then
      facts.tempo, facts.beats = nil, nil
    end
  end

  if facts.one_shot or loop_word == "one-shot" and not facts.beats then
    entry.loop = false
    return
  end
  local tempo = facts.tempo or named_tempo
  if is_sure then
    tempo = named_tempo
  end
  if tempo then
    entry.beats = count_beats(length, tempo, facts, loop_word == "loop", tolerance)
    entry.tempo = entry.beats and tempo
  else
    entry.tempo, entry.beats = guess_tempo(length, facts, type, loop_word == "loop")
    entry.guess = entry.tempo and true
  end
  entry.loop = entry.tempo ~= nil
end

-- Everything about one file. root: the folder with loops that it was found in. Returns its entry
-- for the list (the fields are explained in reapertino_loop_browser.lua), or nil when it is
-- nothing that can be played.
function LoopFiles.examine(path, size, root)
  local extension = path:match("%.(%w+)$")
  local type = extension and LoopFiles.TYPES[extension:lower()]
  if not type then
    return nil
  end
  local name = tidy(valid_utf8((base_name(path):gsub("%.%w+$", ""))))
  if name == "" then
    return nil
  end
  local folders = { valid_utf8(base_name(root)) }
  for folder in folder_of(path):sub(#root + 2):gmatch("[^/]+") do
    folders[#folders + 1] = valid_utf8(folder)
  end

  local facts = read_facts(path, type, size)
  if not facts then
    return nil
  end
  -- a damaged head
  if facts.length and not (facts.length > 0 and facts.length < 1e6) then
    facts.length = nil
  end
  local is_midi = type == "mid"
  if is_midi then
    if not facts.beats then
      return nil
    end
  else
    facts.length = facts.length or length_from_reaper(path)
    if not facts.length then
      return nil
    end
  end

  local entry = {
    id = path,
    path = path,
    name = name,
    au = true,
    midi = is_midi or nil,
    kind = facts.is_drums and "drums" or LoopFiles.kind_of(name, folders),
    by = folders[#folders],
    len = facts.length,
    num = facts.beats_per_bar,
    loop = true,
  }
  if is_midi then
    complete_midi(entry, facts)
  else
    complete_audio(entry, facts, type, folders)
  end
  return entry
end

return LoopFiles
