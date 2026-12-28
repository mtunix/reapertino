-- Kinds of sounds: sorts a sound by its name and its folders, as Logic does (not by plug-in).
-- Used by reapertino_sounds.lua and its parts.
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local TrackNames = dofile(HERE .. "reapertino_track_names.lua")

local Categories = { names = TrackNames }

-- ---------------- The kinds ----------------

-- key, title, symbol of the track list, key of the kind above it. The order is the order in the
-- library.
Categories.LIST = {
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

-- key -> {key, title, icon, parent, order}
Categories.by_key = {}
for i, category in ipairs(Categories.LIST) do
  local key, title, icon, parent = table.unpack(category, 1, 4)
  Categories.by_key[key] = { key = key, title = title, icon = icon, parent = parent, order = i }
end

-- ---------------- Words and what they mean ----------------

-- symbol of a name (reapertino_track_names.lua) -> kind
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
-- the same for a synthesizer, where it means something else
local SYNTH_KIND_OF_SYMBOL = {
  bass = "syn_bass",
  upright_bass = "syn_bass",
  loop = "syn_seq",
}

-- folders and tags of synthesizers in small letters
local KIND_OF_FOLDER = {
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

-- with these folders the name may say more: "Clav" in "Keys"
local VAGUE_KINDS = { syn_keys = true, syn_poly = true, syn_other = true }
-- the kinds that a name can say more exactly then
local ACOUSTIC_KINDS = {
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

-- words in the names of synthesizer sounds
local KIND_OF_WORD = {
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

-- parts of the names of instrument plug-ins; the first that fits counts
local KIND_OF_PLUGIN_WORD = {
  { "sampl", "other" },
  { "sfizz", "other" },
  { "synth", "other" },
  { "reasyndr", "drums" },
  { "drum", "drums" },
  { "b_synth", "organ" },
  { "setbfree", "organ" },
}

-- ---------------- Sorting ----------------

local function kind_of_folder(folder)
  folder = folder:lower():gsub("^[%d%s._-]+", ""):gsub("%s+$", "") -- "01 Basses"
  return KIND_OF_FOLDER[folder]
    -- "Bass (Analog)", "Bass - Analog", "Bass, Analog"
    or KIND_OF_FOLDER[folder:match("^(.-)%s*[(%-,]") or ""]
    -- "Keys:Unknown"
    or KIND_OF_FOLDER[folder:match("^([^:]+):") or ""]
end

-- The kind of the first folder that is known.
local function kind_of_folders(folders)
  for _, folder in ipairs(folders) do
    local kind = kind_of_folder(folder)
    if kind then
      return kind
    end
  end
end

-- The last word that is known counts: "Lead Bass" is a bass.
local function kind_of_words(name)
  local kind
  for word in name:lower():gmatch("%a+") do
    kind = KIND_OF_WORD[word] or kind
  end
  return kind
end

local function is_orchestral(folders)
  for _, folder in ipairs(folders) do
    if folder:lower():find("orchest", 1, true) then
      return true
    end
  end
  return false
end

-- The kind of a sound. is_synth: it comes from a synthesizer. folders: its folders or tags, the
-- first known one counts.
function Categories.sort_in(name, is_synth, folders)
  folders = folders or {}
  local folder_kind = kind_of_folders(folders)
  local symbol = TrackNames.match(name)
  local name_kind
  if symbol then
    name_kind = is_synth and SYNTH_KIND_OF_SYMBOL[symbol] or KIND_OF_SYMBOL[symbol]
  end
  -- "Kick" in "Percussion"
  if folder_kind == "perc" and name_kind == "drums" then
    return "drums"
  end
  if folder_kind then
    if VAGUE_KINDS[folder_kind] and ACOUSTIC_KINDS[name_kind] then
      return name_kind
    end
    return folder_kind
  end
  if symbol == "synth" or not name_kind and is_synth then
    name_kind = kind_of_words(name) or symbol and "syn_poly"
  end
  -- the bass of an orchestra is a string instrument
  if name_kind == "bass" and not is_synth and is_orchestral(folders) then
    return "strings"
  end
  return name_kind or is_synth and "syn_other" or "other"
end

-- The kinds for a track with this symbol, the best one first.
function Categories.for_symbol(symbol)
  if symbol == "synth" then
    return { "syn" }
  elseif symbol == "bass" then
    return { "bass", "syn_bass" }
  elseif symbol == "upright_bass" then
    return { "bass", "strings" }
  end
  return { KIND_OF_SYMBOL[symbol] }
end

-- The kind of an instrument plug-in by its name: a cello is a string instrument, a synthesizer can
-- be anything.
function Categories.instrument_kind(plugin_name)
  local lower_name = plugin_name:lower()
  for _, entry in ipairs(KIND_OF_PLUGIN_WORD) do
    local word, kind = entry[1], entry[2]
    if lower_name:find(word, 1, true) then
      return kind
    end
  end
  local symbol = TrackNames.match(plugin_name)
  local kind = symbol and KIND_OF_SYMBOL[symbol]
  if kind == "bass" then
    return lower_name:find("double", 1, true) and "strings" or "bass"
  end
  return ACOUSTIC_KINDS[kind] and kind or "other"
end

return Categories
