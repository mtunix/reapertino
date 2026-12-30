-- How a patch gets into its plug-in, for the sounds of the library. Used by reapertino_sounds.lua.
--
-- REAPER hands out the state of a VST3 as text ("vst_chunk", base64) and takes it back. Inside is
-- what the plug-in itself writes:
--   u32 length, u32 1, state, u32 length of the window's state, u32 0, that state
-- For each of these plug-ins that state is close to its own patch file. All of it was found by
-- experiment with these versions: Surge XT 1.3.4, DecentSampler 1.49, sfizz 1.2.3, Dexed 0.9.8,
-- 1.0.1 and 1.1.1, Vital 1.6, Diva and Hive 2, Six Sines 1.2. After loading, the name is read back from the plug-in:
-- only when it agrees does the sound count as loaded.
--
-- This file is called with the helpers and the plug-in list:
--   loadfile("reapertino_sounds_plugins.lua")(Helpers, Plugins)
local Helpers, Plugins = ...
local r = reaper
local clean, stem, base_name, folder_of =
  Helpers.clean, Helpers.stem, Helpers.base_name, Helpers.folder_of
local read_file = Helpers.read_file

local SoundPlugins = {}

-- ---------------- Installed instruments ----------------

-- short name -> {name = as REAPER adds it, ident, short}; nil: not read yet
local installed

local function read_installed()
  installed = {}
  local i = 0
  while true do
    local ok, name, ident = r.EnumInstalledFX(i)
    if not ok then
      return
    end
    i = i + 1
    local short, _, format, is_instrument = Plugins.parse(name)
    if format == "VST3" and is_instrument and not installed[short] then
      installed[short] = { name = name, ident = ident, short = short }
    end
  end
end

-- The installed VST3 instrument with this short name, or nil.
function SoundPlugins.instrument(short)
  if not installed then
    read_installed()
  end
  return installed[short]
end

-- The next question reads the list again.
function SoundPlugins.forget_installed()
  installed = nil
end

-- "/x/sfizz.vst3<1110523426{E8..." -> "sfizz.vst3", "1110523426"
local function parse_ident(ident)
  local file, id = ident:match("^(.-)<(%d+)")
  file = base_name((file or ident):gsub("{.*$", ""))
  return file, id
end
SoundPlugins.parse_ident = parse_ident

-- Is plug-in i of the track the one with this ident?
local function is_plugin(track, i, ident)
  local _, its_ident = r.TrackFX_GetNamedConfigParm(track, i, "fx_ident")
  if not its_ident or its_ident == "" then
    return false
  end
  local file_a, id_a = parse_ident(its_ident)
  local file_b, id_b = parse_ident(ident)
  return file_a == file_b and (not id_a or not id_b or id_a == id_b)
end
SoundPlugins.is_plugin = is_plugin

-- ---------------- The state of a plug-in ----------------

local function get_chunk(track, i)
  local ok, chunk = r.TrackFX_GetNamedConfigParm(track, i, "vst_chunk")
  return ok and chunk ~= "" and chunk or nil
end
SoundPlugins.get_chunk = get_chunk

local function set_chunk(track, i, chunk)
  return r.TrackFX_SetNamedConfigParm(track, i, "vst_chunk", chunk)
end

-- The state itself, without its frame.
local function state_in(chunk)
  local bytes = chunk and Helpers.decode(chunk)
  if not bytes or #bytes < 8 then
    return nil
  end
  local length = string.unpack("<I4", bytes)
  return bytes:sub(9, 8 + length)
end

-- A chunk with this state, and with the state of the window if there is one.
local function chunk_of(state, window)
  window = window or ""
  return Helpers.encode(
    string.pack("<I4I4", #state, 1) .. state .. string.pack("<I4I4", #window, 0) .. window
  )
end

-- About the first so many bytes of the state, or nil.
local function start_of_state(track, i, byte_count)
  local chunk = get_chunk(track, i)
  local bytes = chunk and Helpers.decode(chunk, byte_count)
  return bytes and bytes:sub(9)
end

-- Two plug-ins do not bear it to be changed while they play. Surge XT takes in a patch in the
-- thread of the audio, and REAPER crashes when somebody reads its state at that moment (5 of 6
-- test runs with 150 sounds; REAPER reads it itself for the undo step). DecentSampler may never
-- come back from its audio thread. An instance that has not played yet takes everything at once.
-- So the plug-in is bypassed, started anew in its place (offline and online: slot, envelopes and
-- window stay) and plays again when the sound is in.
local function set_chunk_anew(track, i, chunk)
  r.TrackFX_SetEnabled(track, i, false)
  r.TrackFX_SetOffline(track, i, true)
  r.TrackFX_SetOffline(track, i, false)
  local ok = set_chunk(track, i, chunk)
  r.TrackFX_SetEnabled(track, i, true)
  return ok
end

-- ---------------- XML ----------------

local CHARACTERS = { lt = "<", gt = ">", quot = '"', apos = "'", amp = "&" }
local ENTITIES = {
  ["&"] = "&amp;",
  ["<"] = "&lt;",
  [">"] = "&gt;",
  ['"'] = "&quot;",
  ["'"] = "&apos;",
}
local LAST_CODEPOINT = 0x10FFFF

local function from_xml(text)
  return (
    text:gsub("&(#?x?%w+);", function(entity)
      local decimal, hexadecimal = entity:match("^#(%d+)$"), entity:match("^#x(%x+)$")
      local code = decimal and tonumber(decimal) or hexadecimal and tonumber(hexadecimal, 16)
      if code then
        return utf8.char(math.min(code, LAST_CODEPOINT))
      end
      return CHARACTERS[entity]
    end)
  )
end

local function to_xml(text)
  return (text:gsub("[&<>\"']", ENTITIES))
end

-- ---------------- Kinds of files ----------------

-- One entry for each kind of file, all with these functions:
--   plugin(sound)               short name of the plug-in
--   read(sound)                 the data in the file; or nil, and why it cannot be used
--   put(track, i, data, sound, old_chunk)
--                               loads it into plug-in i. old_chunk: its state before, if it is known
--   label(track, i)             the name that the plug-in shows now
--   want(data, sound)           the name it has to show after loading
-- and maybe
--   agrees(track, i, data)      compares the sound itself, for plug-ins that show another name
--   anew = true                 it has to be started anew, see set_chunk_anew
local KINDS = {}
SoundPlugins.KINDS = KINDS

-- Surge XT: behind a header of 60 bytes the patch file is the state.

local function surge_name(text)
  local tag = text:match("<meta ([^>]*)")
  local name = tag and (tag:match('name="([^"]*)"') or tag:match("name='([^']*)'"))
  return name and from_xml(name)
end

KINDS.surge = {
  anew = true,
  plugin = function()
    return "Surge XT"
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    if
      text:sub(1, 4) ~= "CcnK"
      or text:sub(9, 12) ~= "FPCh"
      or text:sub(17, 20) ~= "cjs3"
      or text:sub(61, 64) ~= "sub3"
      or not surge_name(text:sub(61, 6060))
    then
      return nil, "This is no patch of Surge XT."
    end
    return text:sub(61)
  end,
  put = function(track, i, patch)
    return set_chunk_anew(track, i, chunk_of(patch))
  end,
  label = function(track, i)
    return surge_name(start_of_state(track, i, 1500) or "")
  end,
  want = function(patch)
    return surge_name(patch:sub(1, 6000))
  end,
}

-- DecentSampler keeps the whole preset in its state, with a few attributes of its own that begin
-- with "_", among them the folder of the samples.

-- Where the first tag that is no comment begins and ends; nil if it is not <DecentSampler>.
local function find_root_tag(text)
  local place = 1
  while true do
    local first = text:find("<[!%a]", place)
    if not first then
      return nil
    end
    if text:sub(first, first + 3) == "<!--" then
      local _, comment_end = text:find("-->", first, true)
      if not comment_end then
        return nil
      end
      place = comment_end + 1
    elseif text:sub(first + 1, first + 1) == "!" then
      place = first + 2
    else
      local last = text:find(">", first, true)
      if not last then
        return nil
      end
      local tag = text:sub(first, last)
      if not tag:match("^<DecentSampler[%s>]") or tag:sub(-2, -2) == "/" then
        return nil
      end
      return first, last
    end
  end
end

-- The first sample of a preset if none of its samples can be found, else nil. The first few tell.
local function missing_sample(text, folder)
  local MOST_SAMPLES = 5
  local count, first = 0, nil
  for path in text:gmatch('<sample%s[^>]-path="([^"]*)"') do
    path = from_xml(path):gsub("\\", "/")
    count = count + 1
    first = first or path
    local full_path = path:match("^/") and path or folder .. "/" .. path
    if r.file_exists(full_path) then
      return nil
    end
    if count >= MOST_SAMPLES then
      break
    end
  end
  return first
end

local XML_ATTRIBUTE = '([%w_:.-]+)%s*=%s*"([^"]*)"'

-- The attributes of the tag <DecentSampler>: those of the preset, the user's volume, tuning and
-- velocity curve from the state before, and what the plug-in has to know about the file.
local function decent_attributes(preset_tag, old_attributes, path)
  local new_values = {
    _presetName = stem(path),
    _samplePath = folder_of(path),
    _libraryUrl = "",
    _libraryCanonicalUrl = "",
    _libraryBookmark = "",
  }
  local attributes = {}
  local function add(name, xml_value)
    attributes[#attributes + 1] = name .. '="' .. xml_value .. '"'
  end
  for name, value in preset_tag:gmatch(XML_ATTRIBUTE) do
    if name:sub(1, 1) ~= "_" then
      add(name, value)
    end
  end
  for name, value in old_attributes:gmatch(XML_ATTRIBUTE) do
    if name:sub(1, 1) == "_" and not new_values[name] then
      add(name, value)
    end
  end
  for name, value in pairs(new_values) do
    add(name, to_xml(value))
  end
  return table.concat(attributes, " ")
end

KINDS.ds = {
  anew = true,
  plugin = function()
    return "DecentSampler"
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    local first, last = find_root_tag(text)
    if not first then
      return nil, "This is no preset of DecentSampler."
    end
    local missing = missing_sample(text, folder_of(sound.path))
    if missing then
      return nil, "Its samples are missing: " .. missing
    end
    return {
      before = text:sub(1, first - 1),
      root_tag = text:sub(first, last),
      rest = text:sub(last + 1),
    }
  end,
  put = function(track, i, preset, sound, old_chunk)
    local state = state_in(old_chunk or get_chunk(track, i))
    if not state or state:sub(1, 4) ~= "VC2!" then
      return false
    end
    local old_attributes = state:match("^<%?xml.-<DecentSampler([^>]*)>", 9)
    if not old_attributes then
      return false
    end
    local attributes = decent_attributes(preset.root_tag, old_attributes, sound.path)
    local xml = preset.before .. "<DecentSampler " .. attributes .. ">" .. preset.rest
    local new_state = "VC2!" .. string.pack("<I4", #xml) .. xml .. "\0"
    return set_chunk_anew(track, i, chunk_of(new_state))
  end,
  label = function(track, i)
    local name = (start_of_state(track, i, 4000) or ""):match('_presetName="([^"]*)"')
    return name and from_xml(name)
  end,
  want = function(_, sound)
    return stem(sound.path)
  end,
}

-- sfizz: u64 5, length and path of the file, then settings: volume, voices, oversampling, preload,
-- tuning ... and at the end the values of the controllers.

-- The settings without the controllers of the last instrument: they must not stay, the file brings
-- its own.
local function without_controllers(settings)
  local ok, place = pcall(function()
    return (select(8, string.unpack("<fi4i4i4s4i4f", settings)))
  end)
  if not ok or not place then
    return settings
  end
  -- stretch, four qualities, a switch, last key switch
  local controllers = place + 4 + 16 + 1 + 4
  if #settings < controllers + 3 then
    return settings
  end
  local COUNT_SIZE, CONTROLLER_SIZE = 4, 6
  local count = string.unpack("<I4", settings, controllers)
  if #settings ~= controllers - 1 + COUNT_SIZE + CONTROLLER_SIZE * count then
    return settings
  end
  return settings:sub(1, controllers - 1) .. string.pack("<I4", 0)
end

KINDS.sfz = {
  plugin = function()
    return "sfizz"
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    if not text:find("<region>", 1, true) and not text:find("#include", 1, true) then
      return nil, "There is no sound in this file."
    end
    return text
  end,
  put = function(track, i, _, sound)
    local KNOWN_VERSION = 5
    local state = state_in(get_chunk(track, i))
    if not state or #state < 20 then
      return false
    end
    local version, _, place = string.unpack("<I8s4", state)
    local settings = state:sub(place)
    if version == KNOWN_VERSION and #settings > 60 then
      settings = without_controllers(settings)
    end
    local start = string.pack("<I8s4", version, sound.path .. "\0")
    return set_chunk(track, i, chunk_of(start .. settings))
  end,
  label = function(track, i)
    local state = start_of_state(track, i, 4300)
    if not state or #state < 12 then
      return nil
    end
    local length = string.unpack("<I4", state, 9)
    if length <= 1 or length >= 4200 then
      return nil
    end
    return stem(state:sub(13, 11 + length))
  end,
  want = function(_, sound)
    return stem(sound.path)
  end,
}

-- Dexed: a cartridge is 32 voices. How it stands in the state depends on the version:
--   1.1.1         <root> with <cartridge sysex="...">. The voice is then chosen like a preset, which
--                 also sets all knobs
--   before 1.1    <dexedState> with <dexedBlob>: the cartridge and the voice with all its knobs. For
--                 two seconds after that Dexed ignores that a preset is chosen, so the state must
--                 have the right voice already
--   1.1.0         <root> without a cartridge. It still reads the state of before 1.1, but only the
--                 voice of it: the window then shows the name of another one. So it gets no sounds

local CARTRIDGE_SIZE = 4104
local VOICE_COUNT = 32

-- The names of the voices as Dexed shows them, nil when it is no cartridge.
local function voices(cartridge)
  -- header of 6 bytes; the last two of 4104 may be missing
  if
    not cartridge
    or #cartridge < CARTRIDGE_SIZE - 2
    or cartridge:sub(1, 2) ~= "\xF0\x43"
    or cartridge:sub(4, 6) ~= "\x09\x20\x00"
  then
    return nil
  end
  local names = {}
  for voice = 1, VOICE_COUNT do
    -- a voice is 128 bytes, the last ten are its name
    local voice_end = 6 + 128 * voice
    local name = cartridge
      :sub(voice_end - 9, voice_end)
      :gsub("\\", "Y")
      :gsub("~", ">")
      :gsub("\x7F", "<")
      :gsub("[^\x20-\x7E]", " ")
    names[voice] = clean(name)
  end
  return names
end
SoundPlugins.voices = voices

local function whole_cartridge(cartridge)
  cartridge = cartridge:sub(1, CARTRIDGE_SIZE)
  if #cartridge < CARTRIDGE_SIZE then
    cartridge = cartridge .. ("\0"):rep(CARTRIDGE_SIZE - 1 - #cartridge) .. "\xF7"
  end
  return cartridge
end

-- One voice of a cartridge (n from 0) with a byte for each knob, as the synthesizer has it: 6
-- operators of 21 bytes, 19 bytes for the whole voice, 10 for the name and 6 that are free.
local function unpack_voice(cartridge, n)
  local start = 6 + 128 * n
  local function byte(place)
    return cartridge:byte(start + place + 1) & 0x7F
  end
  local voice = {}
  local function add(...)
    for _, value in ipairs({ ... }) do
      voice[#voice + 1] = value
    end
  end
  for operator = 0, 5 do
    local first = 17 * operator
    for i = 0, 10 do
      add(byte(first + i)) -- envelope, break point and depths
    end
    local curves, detune_and_rate = byte(first + 11), byte(first + 12)
    local sensitivity, ratio = byte(first + 13), byte(first + 15)
    add(curves & 3, curves >> 2 & 3, detune_and_rate & 7)
    add(sensitivity & 3, sensitivity >> 2 & 7, byte(first + 14))
    add(ratio & 1, ratio >> 1 & 31, byte(first + 16), detune_and_rate >> 3)
  end
  for i = 102, 109 do
    add(byte(i)) -- envelope of the pitch
  end
  local feedback, lfo = byte(111), byte(116)
  add(byte(110) & 31, feedback & 7, feedback >> 3 & 1)
  add(byte(112), byte(113), byte(114), byte(115))
  add(lfo & 1, lfo >> 1 & 7, lfo >> 4, byte(117))
  for i = 118, 127 do
    add(byte(i))
  end
  add(0, 0, 0, 0, 0, 0)
  return string.char(table.unpack(voice))
end

-- Bytes as JUCE writes them into XML: their number, a dot, then six bits in each letter, the lowest
-- ones first.
local JUCE_LETTERS = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
local function juce_text(bytes)
  local letters = {}
  local letter_count = (#bytes * 8 + 5) // 6
  for i = 1, #bytes, 3 do
    local a, b, c = bytes:byte(i, i + 2)
    local bits = a | (b or 0) << 8 | (c or 0) << 16
    for shift = 0, 18, 6 do
      local place = (bits >> shift & 63) + 1
      letters[#letters + 1] = JUCE_LETTERS:sub(place, place)
    end
  end
  return #bytes .. "." .. table.concat(letters, "", 1, letter_count)
end

-- The state of a Dexed before 1.1 with this cartridge and its voice n, from 0.
local function with_blob(xml, cartridge, n)
  local first, last = xml:find("<dexedBlob [^>]*/>")
  if not first then
    return nil
  end
  local blob = ('<dexedBlob base64:sysex="%s" base64:program="%s"/>'):format(
    juce_text(cartridge),
    juce_text(unpack_voice(cartridge, n))
  )
  local head = xml
    :sub(1, first - 1)
    :gsub('currentProgram="%d*"', ('currentProgram="%d"'):format(n), 1)
    :gsub('opSwitch="%d*"', 'opSwitch="111111"', 1)
    -- the file of the last cartridge that was opened in its window
    :gsub(
      ' activeFileCartridge="[^"]*"',
      "",
      1
    )
  return head .. blob .. xml:sub(last + 1)
end

-- The state of Dexed 1.1.1 with this cartridge, nil for 1.1.0. Another voice than n is chosen in it:
-- choosing n afterwards is a change then.
local function with_cartridge_tag(xml, cartridge, n)
  local first, last = xml:find("<cartridge [^>]*/>")
  if not first then
    return nil
  end
  local tag = ('<cartridge program="%d" voiceName="" sysex="%s"/>'):format(
    (n + 1) % VOICE_COUNT,
    Helpers.encode(cartridge)
  )
  return xml:sub(1, first - 1) .. tag .. xml:sub(last + 1)
end

KINDS.dexed = {
  plugin = function()
    return "Dexed"
  end,
  read = function(sound)
    local cartridge = read_file(sound.path, 4200)
    if not cartridge then
      return nil
    end
    if not voices(cartridge) then
      return nil, "This is no cartridge with 32 voices."
    end
    return cartridge
  end,
  put = function(track, i, cartridge, sound)
    local state = state_in(get_chunk(track, i))
    if not state or state:sub(1, 4) ~= "VC2!" then
      return false
    end
    local length = string.unpack("<I4", state, 5)
    local xml = state:sub(9, 8 + length)
    cartridge = whole_cartridge(cartridge)
    if xml:find("<dexedBlob ", 1, true) then
      xml = with_blob(xml, cartridge, sound.n)
    else
      xml = with_cartridge_tag(xml, cartridge, sound.n)
    end
    if not xml then
      return false, "Dexed 1.1.0 cannot load sounds from here. Update it to 1.1.1."
    end
    local new_state = "VC2!" .. string.pack("<I4", #xml) .. xml .. state:sub(9 + length)
    -- also where the state has the voice already: REAPER knows its name only after this
    return set_chunk(track, i, chunk_of(new_state))
      and r.TrackFX_SetPresetByIndex(track, i, sound.n)
      and r.TrackFX_GetPresetIndex(track, i) == sound.n
  end,
  label = function(track, i)
    local _, name = r.TrackFX_GetPreset(track, i, "")
    return name and clean((name:gsub("[^\x20-\x7E]", " ")))
  end,
  want = function(cartridge, sound)
    return voices(cartridge)[sound.n + 1]
  end,
  -- REAPER knows the name of a voice only after it was chosen. That takes back what the user changed
  -- in it, so the state comes once more.
  restore = function(track, i, chunk)
    set_chunk(track, i, chunk)
    local state = state_in(chunk) or ""
    local n = state:match('<cartridge [^>]*program="(%d+)"')
      or state:match('currentProgram="(%d+)"')
    if n then
      r.TrackFX_SetPresetByIndex(track, i, tonumber(n))
      set_chunk(track, i, chunk)
    end
  end,
}

-- Vital: the file is what the state contains, in a frame from VST2 times.

local function vital_name(sound)
  return (stem(sound.path):gsub('[%c"\\]', " "))
end

-- The preset with the name of its file as its own.
local function with_vital_name(preset, name)
  local count
  preset, count = preset:gsub('("preset_name"%s*:%s*)"[^"]*"', function(start)
    return start .. '"' .. name .. '"'
  end, 1)
  if count == 0 then
    preset = preset:gsub("{", function()
      return '{"preset_name":"' .. name .. '",'
    end, 1)
  end
  return preset
end

KINDS.vital = {
  plugin = function()
    return "Vital"
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    if not text:match("^%s*{") or not text:find('"settings"', 1, true) then
      return nil, "This is no preset of Vital."
    end
    return text
  end,
  put = function(track, i, preset, sound)
    preset = with_vital_name(preset, vital_name(sound)) .. "\0"
    -- a bank of VST2: "FBCh", format, plug-in, its version, no programs, 128 unused bytes, data
    local bank = "FBCh"
      .. string.pack(">I4c4I4I4", 2, "Vita", 0x10604, 0)
      .. ("\0"):rep(128)
      .. string.pack(">s4", preset)
    -- the frame that Steinberg gave VST2 states inside VST3
    local frame = "VstW" .. string.pack(">I4I4I4", 8, 1, 0) .. "CcnK"
    return set_chunk(track, i, chunk_of(frame .. string.pack(">s4", bank)))
  end,
  label = function(track, i)
    return (start_of_state(track, i, 9000) or ""):match('"preset_name"%s*:%s*"([^"]*)"')
  end,
  want = function(_, sound)
    return vital_name(sound)
  end,
}

-- u-he: the state is the name in a first line and then the file, once for the sound and once for
-- the window. The plug-ins know their own presets and may show another name than that of the file
-- ("BT Drippings"), so the settings themselves are compared: over 94 % of the lines are the same
-- after loading (the rest are numbers of windows and lists), at most 79 % between two presets.

-- The settings as a set of lines, each with its part ("#cm=...") before it.
local function uhe_settings(text)
  local settings, part = {}, ""
  for line in text:gmatch("[^\r\n]+") do
    if line:sub(1, 4) == "#cm=" then
      part = line
    elseif line:match("^[%w_]+=") then
      settings[part .. "\n" .. line] = true
    end
  end
  return settings
end

KINDS.uhe = {
  agrees = function(track, i, preset)
    local wanted = uhe_settings(preset)
    local loaded = uhe_settings(state_in(get_chunk(track, i)) or "")
    local count, same = 0, 0
    for line in pairs(wanted) do
      count = count + 1
      if loaded[line] then
        same = same + 1
      end
    end
    return count > 20 and same / count > 0.9
  end,
  plugin = function(sound)
    return sound.product
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    if text:match("#AM=([^\r\n]*)") ~= sound.product then
      return nil, "This is no preset of " .. sound.product .. "."
    end
    return (text:gsub("%z+$", ""))
  end,
  put = function(track, i, preset, sound)
    local first_line = "#pgm=" .. base_name(sound.path):gsub("%c", " ") .. "\n"
    local line_end = preset:sub(-1) == "\n" and "" or "\n"
    local state = first_line .. preset .. line_end .. "\0\0"
    return set_chunk(track, i, chunk_of(state, state))
  end,
  label = function(track, i)
    local name = (start_of_state(track, i, 600) or ""):match("^#pgm=([^\r\n]*)")
    return name and stem(name)
  end,
  want = function(_, sound)
    return stem((sound.path:gsub("%c", " ")))
  end,
}

-- Six Sines: the state is the file.

local function six_sines_name(text)
  local name = text:match('<patch [^>]-name="([^"]*)"')
  return name and from_xml(name)
end

KINDS.six = {
  plugin = function()
    return "Six Sines"
  end,
  read = function(sound)
    local text = read_file(sound.path)
    if not text then
      return nil
    end
    if not text:match("<patch%s[^>]*six%-sines") then
      return nil, "This is no patch of Six Sines."
    end
    return (text:gsub("%z+$", ""))
  end,
  put = function(track, i, patch)
    return set_chunk(track, i, chunk_of(patch .. "\0"))
  end,
  label = function(track, i)
    return six_sines_name(start_of_state(track, i, 1500) or "")
  end,
  want = function(patch)
    return six_sines_name(patch)
  end,
}

-- The instrument itself, or one of the presets that REAPER keeps for it (sound.preset).

KINDS.plugin = {
  plugin = function(sound)
    return sound.plug.short
  end,
  read = function()
    return true
  end,
  put = function(track, i, _, sound)
    return not sound.preset or r.TrackFX_SetPreset(track, i, sound.preset)
  end,
  label = function(track, i)
    local ok, name = r.TrackFX_GetPreset(track, i, "")
    return ok and name or nil
  end,
  want = function(_, sound)
    return sound.preset
  end,
}

-- ---------------- For all kinds ----------------

-- The short name of the plug-in that plays a sound.
function SoundPlugins.plugin_of(sound)
  return KINDS[sound.kind].plugin(sound)
end

-- Gives a plug-in back the state it had.
function SoundPlugins.restore(kind, track, i, chunk)
  local restore = KINDS[kind].restore or KINDS[kind].anew and set_chunk_anew or set_chunk
  restore(track, i, chunk)
end

local KINDS_WITH_FIXED_PLUGIN = { "surge", "ds", "sfz", "dexed", "vital", "six" }

-- The kind of files that plug-in i of the track plays, or nil. uhe_folders(): where the presets
-- of u-he lie.
function SoundPlugins.kind_of(track, i, uhe_folders)
  local _, ident = r.TrackFX_GetNamedConfigParm(track, i, "fx_ident")
  if not ident or not ident:find(".vst3", 1, true) then
    return nil
  end
  for _, kind in ipairs(KINDS_WITH_FIXED_PLUGIN) do
    local plugin = SoundPlugins.instrument(KINDS[kind].plugin())
    if plugin and is_plugin(track, i, plugin.ident) then
      return kind
    end
  end
  local product = parse_ident(ident):gsub("%.vst3$", "")
  for _, folder in ipairs(uhe_folders()) do
    if r.EnumerateSubdirectories(folder .. "/" .. product, 0) then
      return "uhe"
    end
  end
end

return SoundPlugins
