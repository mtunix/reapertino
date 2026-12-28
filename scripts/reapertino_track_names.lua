-- Track names -> symbols. This is the table behind "track icons by name": change it freely, REAPER
-- reads it again at its next start.
-- tests/test_track_icons.py checks it with a list of real names.
--
-- How a name is read:
-- * whole words, upper and lower case are the same, numbers and signs only separate words: "01_Kick
-- In", "GTR-L". So are capitals: "LeadVox"
--   * umlauts may be written ö, oe or o. A plural s is understood by itself ("kicks")
-- * two known words written as one count as two ("Bassdrum" = bass drum), but only if both parts
-- are known: "Basstard" means nothing
--   * what stands in brackets only counts when the rest says nothing
-- * when several words are known: EFFECTS win ("Vocal Reverb"), then WORDS, then WEAK ("Drum Bus"
-- shows drums). Among equals the last word wins,
--     as in the language: "Synth Bass" is a bass. An entry of several words ("bass guitar") is read as one word
local M = {}

-- symbol, title in the menu. The place in this list is the number that the theme gets,
-- theme/parts/symbols.py reads it from here,
-- so a change of this list needs a new build of the theme. At most 63.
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
-- words that say nothing themselves but may be glued to a known one: "Kickin", "Snaretop",
-- "Gitarrensolo", "Gesangsspur"
local GLUE =
  "in, out, top, bottom, bot, sub, lead, main, back, backing, solo, track, spur, room, amp, left, right, mic, take, dub, dbl"
-- German words with any beginning: "Hintergrundgesang", "Barockorgel"
local ENDINGS =
  "gesang, stimme, stimmen, gitarre, gitarren, orgel, klavier, flöte, flöten, trompete, trompeten, geige, geigen, glocken, streicher"

-- ---------------------------------------------------------------------------------------------------------------------------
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
local UTF8 = "[\xC2-\xF4][\x80-\xBF]*"
local function plain(s)
  -- letters with separate accents, as macOS writes them in file names
  s = s:gsub("([aouAOU])\xCC\x88", "%1e"):gsub("[\xCC\xCD][\x80-\xBF]", "")
  -- "?": a letter of another script
  return (
    s:gsub("(%l)(%u)", "%1 %2")
      :gsub(UTF8, function(c)
        return LETTERS[c] or (c:byte() > 0xC2 and c:byte() < 0xE2 and "?" or " ")
      end)
      :lower()
  )
end
-- words, numbers as words of their own; "?" is part of a word, so that no half of a foreign word is
-- taken for a known one
local function words(s)
  local o = {}
  for w in plain(s):gsub("%d+", " %0 "):gmatch("[%l%d?]+") do
    o[#o + 1] = w
  end
  return o
end
local ENTRY, LONGEST, glue, endings = {}, 1, {}, {}
local function each(list, fn)
  for e in list:gmatch("[^,]+") do
    fn(e:match("^%s*(.-)%s*$"))
  end
end
for level, rules in ipairs({ EFFECTS, WORDS, WEAK }) do
  for _, rule in ipairs(rules) do
    each(rule[2], function(e)
      local bare = e:gsub("ä", "a"):gsub("ö", "o"):gsub("ü", "u")
      for _, v in ipairs({ e, bare }) do
        local w = words(v)
        LONGEST = math.max(LONGEST, #w)
        w = table.concat(w, " ")
        if ENTRY[w] and ENTRY[w][1] ~= rule[1] then
          error('reapertino_track_names.lua: "' .. e .. '" stands for two symbols')
        end
        ENTRY[w] = { rule[1], level }
      end
    end)
  end
end
each(GLUE, function(e)
  glue[e] = true
end)
each(ENDINGS, function(e)
  endings[#endings + 1] = words(e)[1]
  endings[#endings + 1] = words((e:gsub("ö", "o")))[1]
end)

-- the entry's own spelling of a word, also for its plural
local function known(w)
  if ENTRY[w] then
    return w
  end
  local s = #w > 3 and w:match("^(.*%l)s$")
  return s and ENTRY[s] and s or nil
end
-- "bassdrum" -> bass, drum; each part has three letters or more, or is "in"
local function split(w)
  -- no word: a pasted text or a file name
  if #w > 40 then
    return
  end
  for i = 3, #w - 2 do
    local a, b = w:sub(1, i), w:sub(i + 1)
    local ka, kb = known(a), #b > 2 and known(b) or nil
    if (ka or glue[a]) and (kb or glue[b]) and (ka or kb) then
      return ka or a, kb or b
    end
  end
  for _, e in ipairs(endings) do
    if #w > #e + 2 and w:sub(-#e) == e then
      return e
    end
  end
end
local function read(s)
  local w = {}
  for _, x in ipairs(words(s)) do
    if known(x) or glue[x] then
      w[#w + 1] = x
    else
      local a, b = split(x)
      w[#w + 1] = a or x
      if b then
        w[#w + 1] = b
      end
    end
  end
  local best, level, i = nil, 9, 1
  while i <= #w do
    local n = 1
    for k = math.min(LONGEST, #w - i + 1), 1, -1 do
      local e = ENTRY[known(table.concat(w, " ", i, i + k - 1)) or ""]
      if e then
        n = k
        if e[2] <= level then
          best, level = e[1], e[2]
        end
        break
      end
    end
    i = i + n
  end
  return best
end
local memo, size = {}, 0
-- name of a track -> symbol or nil
function M.match(name)
  -- the first 200 letters, up to the last whole word
  if #name > 200 then
    name = name:sub(1, 200):gsub("%S*$", "")
  end
  local k = memo[name]
  if k == nil then
    k = read((name:gsub("%b()", " "):gsub("%b[]", " "))) or read(name) or false
    if size > 5000 then
      memo, size = {}, 0
    end
    memo[name] = k
    size = size + 1
  end
  return k or nil
end
M.number = {}
for i, s in ipairs(M.SYMBOLS) do
  M.number[s[1]] = i
end
return M
