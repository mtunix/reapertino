-- Track names -> symbols. This is the table behind "track icons by name": change it freely, REAPER
-- reads it again at its next start. Used by reapertino_track_icons.lua, and by the sounds and the
-- step sequencer, which want to know what a track is. tests/test_track_icons.py checks it with a
-- list of real names.
--
-- How a name is read:
-- * whole words, upper and lower case are the same, numbers and signs only separate words: "01_Kick
--   In", "GTR-L". So do capitals: "LeadVox"
-- * umlauts may be written ö, oe or o. A plural s is understood by itself ("kicks")
-- * two known words written as one count as two ("Bassdrum" = bass drum), but only if both parts
--   are known: "Basstard" means nothing
-- * what stands in brackets only counts when the rest says nothing
-- * when several words are known: EFFECTS win ("Vocal Reverb"), then WORDS, then WEAK ("Drum Bus"
--   shows drums). Among equals the last word wins, as in the language: "Synth Bass" is a bass. An
--   entry of several words ("bass guitar") is read as one word
local M = {}

-- ---------------- Symbols ----------------

-- {symbol, title in the menu}. The place in this list is the number that the theme gets,
-- theme/parts/symbols.py reads it from here, so a change of this list needs a new build of the
-- theme. At most 63.
M.SYMBOLS = {
  { "kick", "Kick" },
  { "snare", "Snare" },
  { "clap", "Clap" },
  { "hihat", "Hi-Hat" },
  { "cymbal", "Cymbal" },
  { "tom", "Tom" },
  { "drums", "Drum Kit" },
  { "percussion", "Percussion" },
  { "shaker", "Shaker" },
  { "tambourine", "Tambourine" },
  { "loop", "Beat, Loop" },
  { "bass", "Bass" },
  { "upright_bass", "Upright Bass" },
  { "guitar", "Electric Guitar" },
  { "acoustic_guitar", "Acoustic Guitar" },
  { "piano", "Piano" },
  { "keys", "Electric Piano, Keyboard" },
  { "organ", "Organ" },
  { "bells", "Bells, Mallets" },
  { "synth", "Synthesizer" },
  { "pad", "Pad" },
  { "arp", "Arpeggio" },
  { "midi", "Notes" },
  { "strings", "Strings" },
  { "violin", "Violin" },
  { "cello", "Cello" },
  { "harp", "Harp" },
  { "brass", "Brass" },
  { "sax", "Saxophone" },
  { "flute", "Woodwind" },
  { "vocal", "Vocals" },
  { "choir", "Choir" },
  { "voice", "Speech" },
  { "fx", "Effect" },
  { "noise", "Noise, Riser" },
  { "reverb", "Reverb" },
  { "delay", "Delay" },
  { "bus", "Bus" },
  { "click", "Metronome" },
  { "reference", "Reference" },
  { "audio", "Audio" },
}

-- the submenus of "Choose icon"
M.GROUPS = {
  { "Drums", "kick snare clap hihat cymbal tom drums percussion shaker tambourine loop" },
  { "Bass and Guitar", "bass upright_bass guitar acoustic_guitar" },
  { "Keyboards", "piano keys organ bells synth pad arp midi" },
  { "Orchestra", "strings violin cello harp brass sax flute" },
  { "Voice", "vocal choir voice" },
  { "Other", "fx noise reverb delay bus click reference audio" },
}

-- ---------------- Words ----------------

-- {symbol, all names that show it}. What the three levels mean is said at the top
local EFFECTS = {
  { "reverb", "reverb, reverbs, verb, rvb, vrb, hall, plate, nachhall, faltungshall" },
  { "delay", "delay, dly, dela, echo, slapback, tape echo, ping pong" },
}

local WORDS = {
  { "kick", "kick, kik, kck, bd, kickdrum, kick drum, bass drum, sub kick, große trommel" },
  {
    "snare",
    "snare, sd, sn, snr, snare drum, rim, rimshot, rim shot, sidestick, side stick, cross stick, kleine trommel",
  },
  { "clap", "clap, clp, handclap, hand clap, snap, fingersnap, finger snap, klatschen, klatscher" },
  { "hihat", "hihat, hi hat, hh, hat, chh, ohh, hhc, hho" },
  { "cymbal", "cymbal, cym, crash, ride, china, splash, becken, overhead, oh, ohs, ovh" },
  { "tom", "tom, floor tom, rack tom, standtom, hängetom" },
  {
    "drums",
    "drum, drums, drm, drms, drum kit, drumkit, drum set, drumset, kit, drum machine, schlagzeug, trommel, trommeln, drum room",
  },
  {
    "percussion",
    "percussion, perc, percs, perkussion, conga, bongo, djembe, cajon, taiko, tabla, darbuka, timbales, timpani, pauke, pauken, cowbell, cow bell, triangle, triangel, woodblock, wood block, clave, guiro, frame drum, hand drum",
  },
  { "shaker", "shaker, shkr, cabasa, maraca, rassel, egg shaker" },
  { "tambourine", "tambourine, tamb, tambo, tamburin, tambourin, schellenkranz, schellenring" },
  { "loop", "drum loop, perc loop, percussion loop, beat loop, breakbeat, drum break" },
  {
    "bass",
    "bass, bas, basses, bässe, bassline, bass line, bass guitar, bass gtr, bass gitarre, e bass, sub bass, reese",
  },
  {
    "upright_bass",
    "upright bass, double bass, acoustic bass, stand up bass, contrabass, kontrabass, kontrabässe, standbass",
  },
  {
    "guitar",
    "guitar, gtr, gt, git, guit, gitarre, gitarren, egtr, e gtr, e git, e guitar, e gitarre, electric guitar, elektrische gitarre, power chord, powerchord, strat, telecaster, stratocaster, les paul",
  },
  {
    "acoustic_guitar",
    "acoustic guitar, acoustic gtr, ac guitar, ac gtr, acc gtr, acgtr, agtr, a gtr, a git, a guitar, akustik gitarre, akustische gitarre, akustik git, aku git, nylon guitar, nylon gtr, nylon, steel string, western gitarre, westerngitarre, konzertgitarre, klassische gitarre, classical guitar, spanish guitar, 12 string, 12 string guitar, ukulele, uke, mandolin, mandoline, banjo",
  },
  { "piano", "piano, pno, klavier, flügel, grand piano, upright piano, pianoforte" },
  {
    "keys",
    "keys, keyboard, keyb, kbd, tasten, rhodes, wurli, wurlitzer, electric piano, elec piano, e piano, e klavier, epiano, clavinet, clav, clavi, cembalo, harpsichord, accordion, akkordeon",
  },
  { "organ", "organ, org, orgel, kirchenorgel, hammond, harmonium" },
  {
    "pad",
    "pad, synth pad, fläche, flächen, drone, atmo, atmos, atmosphere, atmosphäre, soundscape",
  },
  { "arp", "arp, arpeggio, arpeggios, arpeggiator" },
  {
    "strings",
    "strings, string, str, strgs, streicher, streichquartett, string quartet, streichorchester, orchestra, orchester, orch, pizzicato, pizz",
  },
  {
    "violin",
    "violin, violine, violinen, vln, vl, vn, geige, geigen, fiddle, viola, vla, bratsche, bratschen",
  },
  { "cello", "cello, celli, celle, vc, vcl, violoncello" },
  { "harp", "harp, harfe, harfen" },
  {
    "brass",
    "brass, horn, french horn, hörner, trumpet, trompete, trompeten, trp, tpt, trombone, tbn, posaune, posaunen, tuba, flügelhorn, blech, bläser, blechbläser, bläsersatz",
  },
  {
    "sax",
    "sax, saxes, saxophone, saxophon, saxofon, saxophones, altsax, tenorsax, barisax, sopransax",
  },
  {
    "flute",
    "flute, flöte, flöten, querflöte, blockflöte, panflöte, pan flute, piccolo, clarinet, klarinette, oboe, bassoon, fagott, woodwind, holzbläser, tin whistle",
  },
  {
    "choir",
    "choir, chor, chöre, choral, voices, stimmen, kinderchor, frauenchor, männerchor, gospelchor, gang vocals, crowd, oohs, aahs, ooh, aah, chant",
  },
  {
    "vocal",
    "vocal, vox, voc, vocs, vx, voice, gesang, stimme, singer, sänger, sängerin, lyrics, words, sung, bv, bvs, bgv, bgvs, adlib, ad lib, rap, topline, vocoder, talkbox",
  },
  {
    "voice",
    "voice over, voiceover, vo, narrator, narration, erzähler, erzählerin, sprecher, sprecherin, speech, sprache, spoken word, spoken, dialog, dialogue, podcast, interview, moderation, moderator, talkback",
  },
  {
    "bells",
    "bell, glocke, glocken, glockenspiel, glock, mallet, marimba, vibraphone, vibraphon, vibes, xylophone, xylophon, celesta, chimes, kalimba, music box, spieluhr, steel drum, steel pan, gong",
  },
  { "fx", "fx, sfx, efx, effect, effekt, effekte, impact, foley, glitch, stinger" },
  {
    "noise",
    "noise, white noise, rauschen, riser, uplifter, downlifter, downer, sweep, whoosh, swoosh",
  },
  -- here and not above: "Vox Rev" is a reverb, "Rev Cymbal" is a reversed cymbal
  { "reverb", "rev" },
  { "click", "click, click track, klick, metronome, metronom" },
  { "reference", "reference, referenz, ref, rough mix" },
}

local WEAK = {
  { "synth", "synth, syn, synthesizer, saw, supersaw, square, moog, juno, stab, pluck, wavetable" },
  { "keys", "inst, instrument" }, -- the names of new tracks: "Inst 1"
  { "loop", "loop, beat, groove" },
  { "bass", "808, sub" },
  { "drums", "909" },
  { "upright_bass", "upright" },
  { "acoustic_guitar", "acoustic, akustik" },
  { "piano", "grand" },
  { "strings", "ensemble, legato" },
  { "choir", "soprano, sopran, alto, tenor, harmony, harmonies" },
  { "vocal", "mic, mikro, backing, backings" },
  { "bus", "bus, buss, group, gruppe, subgroup, submix, aux, stem" },
  { "audio", "audio, sample, recording, aufnahme" },
  { "midi", "midi" },
}

-- Each of the next two lists stays on one line: site/make.py reads them from here, too.
-- words that say nothing themselves but may be glued to a known one: "Kickin", "Snaretop",
-- "Gitarrensolo", "Gesangsspur"
-- stylua: ignore
local GLUE = "in, out, top, bottom, bot, sub, lead, main, back, backing, solo, track, spur, room, amp, left, right, mic, take, dub, dbl"

-- German words with any beginning: "Hintergrundgesang", "Barockorgel"
-- stylua: ignore
local ENDINGS = "gesang, stimme, stimmen, gitarre, gitarren, orgel, klavier, flöte, flöten, trompete, trompeten, geige, geigen, glocken, streicher"

-- ---------------- From a name to words ----------------

local LONGEST_NAME = 200 -- letters that are read

-- how letters with accents are read; all others that are not here count as "?"
local LETTERS = {
  ["ä"] = "ae",
  ["ö"] = "oe",
  ["ü"] = "ue",
  ["Ä"] = "ae",
  ["Ö"] = "oe",
  ["Ü"] = "ue",
  ["ß"] = "ss",
  ["ẞ"] = "ss",
  ["æ"] = "ae",
  ["Æ"] = "ae",
  ["ø"] = "oe",
  ["Ø"] = "oe",
  ["é"] = "e",
  ["è"] = "e",
  ["ê"] = "e",
  ["ë"] = "e",
  ["É"] = "e",
  ["È"] = "e",
  ["Ê"] = "e",
  ["á"] = "a",
  ["à"] = "a",
  ["â"] = "a",
  ["ã"] = "a",
  ["å"] = "a",
  ["Á"] = "a",
  ["À"] = "a",
  ["Â"] = "a",
  ["Å"] = "a",
  ["í"] = "i",
  ["ì"] = "i",
  ["î"] = "i",
  ["ï"] = "i",
  ["ó"] = "o",
  ["ò"] = "o",
  ["ô"] = "o",
  ["õ"] = "o",
  ["ú"] = "u",
  ["ù"] = "u",
  ["û"] = "u",
  ["ñ"] = "n",
  ["ç"] = "c",
  ["Ç"] = "c",
  ["Ñ"] = "n",
}

-- one letter that is not plain ASCII
local UTF8_LETTER = "[\xC2-\xF4][\x80-\xBF]*"

-- small letters without accents. "?" is a letter of another script: it is part of a word, so that
-- no half of a foreign word is taken for a known one
local function plain(text)
  -- letters with separate accents, as macOS writes them in file names
  text = text:gsub("([aouAOU])\xCC\x88", "%1e"):gsub("[\xCC\xCD][\x80-\xBF]", "")
  -- "LeadVox" -> "Lead Vox"
  text = text:gsub("(%l)(%u)", "%1 %2")
  text = text:gsub(UTF8_LETTER, function(letter)
    local first_byte = letter:byte()
    local is_letter = first_byte > 0xC2 and first_byte < 0xE2
    return LETTERS[letter] or (is_letter and "?" or " ")
  end)
  return text:lower()
end

-- numbers are words of their own
local function words_of(text)
  local words = {}
  for word in plain(text):gsub("%d+", " %0 "):gmatch("[%l%d?]+") do
    words[#words + 1] = word
  end
  return words
end

-- ---------------- The tables above, ready for the search ----------------

local entries = {} -- [words of the entry] = {symbol, level}
local longest_entry = 1 -- in words
local glue = {} -- [word] = true
local endings = {}

-- "kick, kik" -> run(entry) for each entry of the list
local function for_each_entry(list, run)
  for entry in list:gmatch("[^,]+") do
    run(entry:match("^%s*(.-)%s*$"))
  end
end

for level, rules in ipairs({ EFFECTS, WORDS, WEAK }) do
  for _, rule in ipairs(rules) do
    local symbol, names = rule[1], rule[2]
    for_each_entry(names, function(entry)
      local without_dots = entry:gsub("ä", "a"):gsub("ö", "o"):gsub("ü", "u")
      for _, spelling in ipairs({ entry, without_dots }) do
        local words = words_of(spelling)
        local key = table.concat(words, " ")
        longest_entry = math.max(longest_entry, #words)
        if entries[key] and entries[key][1] ~= symbol then
          error('reapertino_track_names.lua: "' .. entry .. '" stands for two symbols')
        end
        entries[key] = { symbol, level }
      end
    end)
  end
end
for_each_entry(GLUE, function(entry)
  glue[entry] = true
end)
for_each_entry(ENDINGS, function(entry)
  endings[#endings + 1] = words_of(entry)[1]
  endings[#endings + 1] = words_of((entry:gsub("ö", "o")))[1]
end)

-- ---------------- The search ----------------

-- the entry's own spelling of a word, also for its plural
local function known(word)
  if entries[word] then
    return word
  end
  local singular = #word > 3 and word:match("^(.*%l)s$")
  return singular and entries[singular] and singular or nil
end

-- "bassdrum" -> bass, drum. Each part has three letters or more, or is "in"
local function split(word)
  -- no word: a pasted text or a file name
  if #word > 40 then
    return
  end
  for i = 3, #word - 2 do
    local first, second = word:sub(1, i), word:sub(i + 1)
    local known_first = known(first)
    local known_second = #second > 2 and known(second) or nil
    if
      (known_first or glue[first])
      and (known_second or glue[second])
      and (known_first or known_second)
    then
      return known_first or first, known_second or second
    end
  end
  for _, ending in ipairs(endings) do
    if #word > #ending + 2 and word:sub(-#ending) == ending then
      return ending
    end
  end
end

-- the words of a text, those that are glued together separated
local function separate_words(text)
  local words = {}
  for _, word in ipairs(words_of(text)) do
    if known(word) or glue[word] then
      words[#words + 1] = word
    else
      local first, second = split(word)
      words[#words + 1] = first or word
      words[#words + 1] = second
    end
  end
  return words
end

local function find_symbol(text)
  local words = separate_words(text)
  local best_symbol, best_level = nil, math.huge
  local i = 1
  while i <= #words do
    local words_read = 1
    -- the longest entry that begins with this word
    for count = math.min(longest_entry, #words - i + 1), 1, -1 do
      local entry = entries[known(table.concat(words, " ", i, i + count - 1)) or ""]
      if entry then
        words_read = count
        local symbol, level = entry[1], entry[2]
        if level <= best_level then
          best_symbol, best_level = symbol, level
        end
        break
      end
    end
    i = i + words_read
  end
  return best_symbol
end

-- the panels ask for the same names again and again
local found, found_count = {}, 0 -- [name] = symbol or false

-- name of a track -> symbol or nil
function M.match(name)
  -- up to the last whole word
  if #name > LONGEST_NAME then
    name = name:sub(1, LONGEST_NAME):gsub("%S*$", "")
  end
  if found[name] == nil then
    local without_brackets = name:gsub("%b()", " "):gsub("%b[]", " ")
    if found_count > 5000 then
      found, found_count = {}, 0
    end
    found[name] = find_symbol(without_brackets) or find_symbol(name) or false
    found_count = found_count + 1
  end
  return found[name] or nil
end

-- [symbol] = its number in the theme
M.number = {}
for i, entry in ipairs(M.SYMBOLS) do
  M.number[entry[1]] = i
end
return M
