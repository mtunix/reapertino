-- What the panels know about plug-ins: the list of what REAPER has found, sorted into Logic's
-- categories, menus to choose from, and channel strip settings (REAPER calls them FX chains: files
-- in the folder FXChains). Used by the inspector, the library, the New Tracks window and others.
-- What REAPER's own categories say about a plug-in comes from reapertino_plugin_categories.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local files = dofile(HERE .. "reapertino_files.lua")
local reaper_categories = dofile(HERE .. "reapertino_plugin_categories.lua")

local P = {
  analyzer = dofile(HERE .. "reapertino_analyzer.lua"),
}

-- ---------------- Settings ----------------

-- Logic's categories, and one for all that has none of the words below: "Other". The first line with
-- a word in the name wins, so special words stand first. Words are plain text, "^" and "$" mark the
-- ends of a word, "_" is a space
P.CATEGORIES = {
  "Amps and Pedals",
  "Delay",
  "Distortion",
  "Dynamics",
  "EQ",
  "Filter",
  "Imaging",
  "Metering",
  "MIDI",
  "Modulation",
  "Multi Effects",
  "Pitch",
  "Reverb",
  "Utility",
  "Other",
}
local WORDS = {
  { "MIDI", "transposer_(reapertino) midi ^arp arpegg velocit chord sequencer" },
  {
    "Metering",
    "meter analy spectrum loudness oscilloscope tuner correlat goniometer phase_detector profiler latency",
  },
  { "Distortion", "distort" }, -- "Crossover distortion" is no EQ
  { "Reverb", "verb ^hall ^plate ^room reflection impulse convol ^shimmer" },
  { "Delay", "delay ^echo compensat ^tap calcitetap" },
  { "EQ", "^eq$ equali parametric ^reaeq shelf_ tilt graphic crossover" },
  {
    "Dynamics",
    "compress limit gate expand dynamic transient deess de-ess leveler leveller ^comp$ ^reacomp ^reaxcomp maximiz ducker sidechain dyna",
  },
  { "Pitch", "pitch tune harmoni octav transpos vocod formant vocal_ " },
  { "Amps and Pedals", "^amp$ ^amps$ cabinet guitar pedal stomp ampsim" },
  {
    "Distortion",
    "saturat overdrive ^drive fuzz crush clip tape waveshap exciter tube bitred lo-fi lofi noise_gener halite",
  },
  {
    "Modulation",
    "chorus flang phaser tremolo vibrato rotary leslie ensemble ring_mod modulat autopan auto-pan wah",
  },
  { "Filter", "filter lowpass highpass low-pass high-pass bandpass" },
  { "Imaging", "stereo width pan$ panner image mid/side m/s surround ambison binaural" },
  { "Multi Effects", "effects ^multi container glitch granular beat_ slicer ^artistic" },
  {
    "Utility",
    "utility gain ^volume ^trim$ ^rout mixer mapper splitter joiner switcher ^send$ ^return$ ^insert$ ^i/o$ polarity phase_inv phase_rot dither ^dc$ tone_gen test_tone signal_gen oscillator$ ^a/b$ referenc ^reainsert ^reastream ^reacast ^reaninjam",
  },
}

-- at the end of a name, in this order: "Compressor Mono x8", "PRS Archon Mono/Stereo"
local CHANNELS_IN_NAME = { "x%d+", "stereo", "mono/stereo", "mono", "leftright", "midside" }
-- but not in "Matrix: MS to Stereo", "Pseudo-Stereo" and "MDA Stereo", which are about the image
local IMAGE_AFTER = { ["to"] = true, ["pseudo"] = true, ["mda"] = true }

reaper_categories.start(P.CATEGORIES)

-- The same plug-in in several formats comes once: the one with the lowest number here
local FORMAT_RANK = { CLAP = 1, VST3 = 2, VST = 3, LV2 = 4, AU = 5, DX = 6, JS = 7 }
local LAST_RANK = 9

-- a longer menu is divided by vendor, and the plug-ins of one vendor into parts
local LONGEST_MENU = 32
local MENU_PART = 30
-- the last entry there, for plug-ins that do not say who made them
local UNKNOWN_MAKER = "Unknown Maker"

-- links in the folder FXChains may lead back into a folder above or into a whole disk: this is
-- enough
local DEEPEST_FOLDER = 8
local MOST_ENTRIES = 5000

-- ---------------- Names ----------------

-- what REAPER writes behind the maker: "(22 out)", "(2->6ch)", "(mono)", and "(Mono)" and "(MIDI)" for
-- an LV2
local CHANNELS = { "%d+ ?out", "[%d%->]+ch", "mono" }
local CHANNELS_OF_LV2 = { "%d+ ?in", "Mono", "MIDI" }

-- "BBC Meter (Stereo)", "Quantiser (100 Steps)": what stands there belongs to the name
local function is_no_maker(text)
  return text == "Stereo" or text:match("^%d+ %a+$") ~= nil
end

local function without_channels(text, patterns)
  for _, pattern in ipairs(patterns) do
    text = text:gsub("%s*%(" .. pattern .. "%)$", "")
  end
  return text
end

-- "VST3i: Surge XT (Surge Synth Team) (22 out)" -> "Surge XT", "Surge Synth Team", "VST3", true (an
-- instrument). as_before: as it was up to 1.0.6, when "Mono" could be a maker, for settings that were
-- saved under such a name
function P.parse(name, as_before)
  local kind, instrument, rest = name:match("^(%u[%u%d]*)(i?): ?(.+)$")
  if not kind then
    return name, "", "", false
  end
  rest = without_channels(rest, CHANNELS)
  if kind == "LV2" and not as_before then
    rest = without_channels(rest, CHANNELS_OF_LV2)
  end
  local short, vendor = rest:match("^(.-)%s*%(([^()]*)%)$")
  if vendor and is_no_maker(vendor) and not as_before then
    short, vendor = rest, ""
  end
  if kind == "JS" then
    -- "Volume Adjustment [utility/volume]" or a path
    short = rest:gsub("%s*%[.-%]$", "")
    vendor = "JSFX"
  end
  if not short or short == "" then
    short, vendor = rest, vendor or ""
  end
  return short, vendor, kind, instrument == "i"
end

-- the name on a slot: renamed by the user, or the short one
local slot_names = {} -- [name in REAPER] = name on the slot
function P.slot_name(track, index)
  local _, name = r.TrackFX_GetFXName(track, index, "")
  if not slot_names[name] then
    -- without the folders of a JSFX, and our own without our name
    local short = P.parse(name):gsub("^.*/", "")
    slot_names[name] = short:gsub("^ReaPertino ", ""):gsub(" %(ReaPertino%)$", "")
  end
  return slot_names[name]
end

-- ---------------- Categories ----------------

-- is one of the words in this name? For the words see WORDS
local function has_word(name, words)
  for word in words:gmatch("%S+") do
    local at_start, at_end = word:sub(1, 1) == "^", word:sub(-1) == "$"
    word = word:gsub("^%^", ""):gsub("%$$", ""):gsub("_", " ")
    local place = 1
    while true do
      local first, last = name:find(word, place, true)
      if not first then
        break
      end
      local starts_word = first == 1 or not name:sub(first - 1, first - 1):match("%a")
      local ends_word = last == #name or not name:sub(last + 1, last + 1):match("%a")
      if (starts_word or not at_start) and (ends_word or not at_end) then
        return true
      end
      place = first + 1
    end
  end
  return false
end

-- The name in small letters without what says nothing about the effect: its maker ("FabFilter Pro-Q"
-- is no filter), and for how many channels it is ("Compressor Stereo" does nothing to the stereo
-- image). When nothing else is left, these words count
local function telling_part(name, vendor)
  name, vendor = name:lower(), vendor:lower()
  local first, last = name:find(vendor, 1, true)
  local rest = name
  if vendor ~= "" and first then
    rest = name:sub(1, first - 1) .. name:sub(last + 1)
  end
  for _, channels in ipairs(CHANNELS_IN_NAME) do
    local before = rest:match("^(.*%w)[%s%-]+" .. channels .. "$")
    if before and not IMAGE_AFTER[before:match("%w+$")] then
      rest = before
    end
  end
  return rest:find("%a") and rest or name
end

-- by the words in the name alone. vendor: may be nil
function P.category(short, is_instrument, vendor)
  if is_instrument then
    return "Instrument"
  end
  local name = telling_part(short, vendor or "")
  for _, line in ipairs(WORDS) do
    if has_word(name, line[2]) then
      return line[1]
    end
  end
  return "Other"
end

-- Where an effect stands, a list with at least one category:
--   1. where the user has put it in REAPER, that may be several
--   2. what it says about itself
--   3. what the words in its name say
--   4. what it says about itself, when that is as vague as "Tools"
-- A name with "MIDI" goes before 2: the menu of the MIDI effects shows only this category
local function categories_of(plugin)
  local chosen = reaper_categories.from_user(plugin)
  if #chosen > 0 then
    return chosen
  end
  local by_words = P.category(plugin.short, false, plugin.vendor)
  local brought, vague = reaper_categories.from_plugin(plugin)
  if by_words == "MIDI" then
    return { "MIDI" }
  elseif brought then
    return { brought }
  elseif by_words == "Other" and vague then
    return { vague }
  end
  return { by_words }
end

-- plugin: one of P.all()
function P.is_in(plugin, category)
  for _, its_category in ipairs(plugin.categories) do
    if its_category == category then
      return true
    end
  end
  return false
end

-- Does this effect belong in front of the instrument? One with such a name does also when the user has
-- put it into another category: it would do nothing behind the instrument.
function P.is_midi_effect(plugin)
  return P.is_in(plugin, "MIDI") or P.category(plugin.short, false, plugin.vendor) == "MIDI"
end

-- ---------------- Instruments on a track ----------------

function P.is_instrument(track, index)
  local ok, name = r.TrackFX_GetNamedConfigParm(track, index, "original_name")
  return ok and select(4, P.parse(name))
end

-- is there an instrument in this container?
function P.contains_instrument(track, index)
  local ok, count = r.TrackFX_GetNamedConfigParm(track, index, "container_count")
  if not ok then
    return false
  end
  for n = 0, (tonumber(count) or 0) - 1 do
    local _, item = r.TrackFX_GetNamedConfigParm(track, index, "container_item." .. n)
    item = tonumber(item)
    if item and (P.is_instrument(track, item) or P.contains_instrument(track, item)) then
      return true
    end
  end
  return false
end

-- ---------------- All plug-ins ----------------

-- plug-ins of REAPER itself without a format
local BUILT_IN = { ["Container"] = "Multi Effects", ["Video processor"] = "Utility" }

local installed -- all that REAPER has found, in every format
local all_plugins
local of_every_maker -- the same, with plug-ins of the same name from different makers

local function sorted_by_name(plugins)
  local list = {}
  for _, plugin in pairs(plugins) do
    list[#list + 1] = plugin
  end
  table.sort(list, function(a, b)
    local name_a, name_b = a.short:lower(), b.short:lower()
    if name_a ~= name_b then
      return name_a < name_b
    end
    return a.name < b.name
  end)
  return list
end

-- Is this one the better of two formats of a plug-in? The one that the user has put into a category is
-- what he wants to find there
local function is_better(plugin, other)
  if plugin.is_sorted_by_user ~= other.is_sorted_by_user then
    return plugin.is_sorted_by_user
  end
  return (FORMAT_RANK[plugin.kind] or LAST_RANK) < (FORMAT_RANK[other.kind] or LAST_RANK)
end

local function keep_best(plugins, key, plugin)
  if not plugins[key] or is_better(plugin, plugins[key]) then
    plugins[key] = plugin
  end
end

-- how many plug-ins REAPER tells scripts about now. Takes half a millisecond for 1300
local function count_in_reaper()
  local count = 0
  while r.EnumInstalledFX(count) do
    count = count + 1
  end
  return count
end

-- asks REAPER for all plug-ins
local count_when_found -- of the plug-ins in REAPER
local function find_installed()
  installed = {}
  local index = 0
  while true do
    local ok, name, ident = r.EnumInstalledFX(index)
    if not ok then
      break
    end
    index = index + 1
    local short, vendor, kind, is_instrument = P.parse(name)
    local is_listed = kind ~= "" or BUILT_IN[name]
    -- these do nothing by themselves: the Smart Controls and Live Loops add them
    if ident and (P.analyzer.is_analyzer(ident) or P.slots.is_name_of_live_loops(ident)) then
      is_listed = false
    end
    if short ~= "" and is_listed then
      installed[#installed + 1] = {
        name = name,
        short = short,
        vendor = kind == "" and "Cockos" or vendor,
        kind = kind,
        instrument = is_instrument,
        ident = ident,
      }
    end
  end
  count_when_found = index
end

-- Instruments have a menu of their own, so they stay there, whatever category they have.
local function put_into_categories(plugin)
  plugin.is_sorted_by_user = false
  if plugin.instrument then
    plugin.categories = { "Instrument" }
  else
    plugin.is_sorted_by_user = #reaper_categories.from_user(plugin) > 0
    if BUILT_IN[plugin.name] and not plugin.is_sorted_by_user then
      plugin.categories = { BUILT_IN[plugin.name] }
    else
      plugin.categories = categories_of(plugin)
    end
  end
  plugin.category = plugin.categories[1]
end

-- puts a plug-in into both lists, or the better one of its formats
local function add_to(best, best_of_maker, plugin)
  local is_js = plugin.kind == "JS"
  -- JSFX may have the same name in two folders
  local key = plugin.short .. "/" .. (is_js and plugin.ident or tostring(plugin.instrument))
  key = key:lower()
  keep_best(best, key, plugin)
  -- the formats of one plug-in do not always write its maker alike
  local maker = plugin.vendor:lower():gsub("[%s%p]", "")
  keep_best(best_of_maker, key .. "/" .. maker, plugin)
end

local function sort_installed()
  local best, best_of_maker = {}, {}
  for _, plugin in ipairs(installed) do
    if not reaper_categories.is_hidden(plugin) then
      put_into_categories(plugin)
      add_to(best, best_of_maker, plugin)
    end
  end
  all_plugins, of_every_maker = sorted_by_name(best), sorted_by_name(best_of_maker)
end

-- All plug-ins, sorted: {name = as REAPER adds it, short, vendor, kind, instrument, ident,
-- categories = where it stands, category = the first of them}. anew: reads the list of REAPER again,
-- else only when there are more or fewer plug-ins than before. The categories are always those that
-- REAPER has now, and what is hidden in REAPER ("Hidden FX") is not in the list
function P.all(anew)
  local has_new_categories = reaper_categories.read()
  local has_new_plugins = anew or not installed or count_in_reaper() ~= count_when_found
  if has_new_plugins then
    find_installed()
  end
  if has_new_plugins or has_new_categories then
    sort_installed()
  end
  return all_plugins
end

-- ---------------- The menu of a plug-in slot ----------------

-- Menus are lists of {title, function} or {title, sub = menu}, see reapertino_ui.lua. pick(plugin)
-- runs when one is chosen

-- the plug-ins from first to last as entries
local function plugin_entries(list, first, last, pick)
  local entries = {}
  for i = first, last do
    local plugin = list[i]
    entries[#entries + 1] = {
      plugin.short,
      function()
        pick(plugin)
      end,
    }
  end
  return entries
end

local function menu_by_vendor(list, pick)
  local by_vendor, vendors = {}, {}
  for _, plugin in ipairs(list) do
    local vendor = plugin.vendor:find("%S") and plugin.vendor or UNKNOWN_MAKER
    if not by_vendor[vendor] then
      by_vendor[vendor] = {}
      vendors[#vendors + 1] = vendor
    end
    table.insert(by_vendor[vendor], plugin)
  end
  table.sort(vendors, function(a, b)
    if (a == UNKNOWN_MAKER) ~= (b == UNKNOWN_MAKER) then
      return b == UNKNOWN_MAKER
    end
    return a:lower() < b:lower()
  end)

  local menu = {}
  for _, vendor in ipairs(vendors) do
    local plugins = by_vendor[vendor]
    if #plugins <= LONGEST_MENU then
      menu[#menu + 1] = { vendor, sub = plugin_entries(plugins, 1, #plugins, pick) }
    else
      -- parts with the name of their first plug-in: "Waves: Abbey Road …"
      for first = 1, #plugins, MENU_PART do
        local last = math.min(first + MENU_PART - 1, #plugins)
        local title = vendor .. ": " .. plugins[first].short:sub(1, 12) .. " …"
        menu[#menu + 1] = { title, sub = plugin_entries(plugins, first, last, pick) }
      end
    end
  end
  return menu
end

local function plugin_menu(list, pick)
  if #list <= LONGEST_MENU then
    return plugin_entries(list, 1, #list, pick)
  end
  return menu_by_vendor(list, pick)
end

local function instrument_menu(pick)
  local instruments = {}
  for _, plugin in ipairs(P.all()) do
    if plugin.instrument then
      instruments[#instruments + 1] = plugin
    end
  end
  if #instruments == 0 then
    return { { "No instruments found", off = true } }
  end
  return plugin_menu(instruments, pick)
end

-- the menu of one category with those of all plug-ins that are in it, or nil when it is empty.
-- REAPER's JSFX stand in a menu of their own below the others
local function category_menu(all, category, pick)
  local plugins, jsfx = {}, {}
  for _, plugin in ipairs(all) do
    if P.is_in(plugin, category) then
      table.insert(plugin.kind == "JS" and jsfx or plugins, plugin)
    end
  end
  if #plugins == 0 then
    return #jsfx > 0 and plugin_menu(jsfx, pick) or nil
  end
  local menu = plugin_menu(plugins, pick)
  if #jsfx > 0 then
    menu[#menu + 1] = { "-" }
    menu[#menu + 1] = { "REAPER JSFX", sub = plugin_menu(jsfx, pick) }
  end
  return menu
end

-- instrument: true for the instrument slot, else all effects by category, and below them every
-- plug-in there is, also the instruments, by maker: what is not found above has to be there
function P.menu(instrument, pick)
  if instrument then
    return instrument_menu(pick)
  end
  local menu = {}
  local all = P.all()
  for _, category in ipairs(P.CATEGORIES) do
    local sub = category_menu(all, category, pick)
    if sub then
      menu[#menu + 1] = { category, sub = sub }
    end
  end
  menu[#menu + 1] = { "-" }
  menu[#menu + 1] = { "All Plug-ins", sub = menu_by_vendor(of_every_maker, pick) }
  return menu
end

-- the menu of a place in front of the instrument
function P.midi_effect_menu(pick)
  local own, effects, jsfx = {}, {}, {}
  for _, plugin in ipairs(P.all()) do
    if P.is_in(plugin, "MIDI") and not plugin.instrument then
      local own_name = plugin.short:match("^(.+) %(ReaPertino%)$")
      table.insert(own_name and own or plugin.kind == "JS" and jsfx or effects, {
        own_name or plugin.short,
        function()
          pick(plugin)
        end,
      })
    end
  end
  if #effects == 0 then
    effects = jsfx
  elseif #jsfx > 0 then
    effects[#effects + 1] = { "-" }
    effects[#effects + 1] = { "REAPER JSFX", sub = jsfx }
  end
  if #own == 0 and #effects == 0 then
    return { { "No MIDI effects found", off = true } }
  end
  -- ours first
  if #own > 0 and #effects > 0 then
    own[#own + 1] = { "-" }
  end
  return table.move(effects, 1, #effects, #own + 1, own)
end

-- ---------------- Channel strip settings ----------------

local SETTINGS_FOLDER = r.GetResourcePath() .. "/FXChains"
local SETTING_KEY = "P_EXT:reapertino_setting" -- the name of the setting that a track has
-- and its file: settings in different folders may have the same name
local SETTING_FILE_KEY = "P_EXT:reapertino_setting_file"

-- why the plug-ins of this track cannot be changed now, or nil. Unfreezing puts the frozen ones
-- back in front of whatever came since then
function P.frozen(track)
  if r.GetMediaTrackInfo_Value(track, "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  return nil
end

local function note_setting(track, name, file)
  r.GetSetMediaTrackInfo_String(track, SETTING_KEY, name, true)
  r.GetSetMediaTrackInfo_String(track, SETTING_FILE_KEY, file, true)
end

-- The file (below FXChains) and the name of the setting that the track has. The file is nil when it is
-- not known, the name "" without a setting
function P.setting_of(track)
  local _, file = r.GetSetMediaTrackInfo_String(track, SETTING_FILE_KEY, "", false)
  local _, name = r.GetSetMediaTrackInfo_String(track, SETTING_KEY, "", false)
  if file:gsub("^.*/", ""):gsub("%.[^.]*$", "") ~= name then
    file = nil
  end
  return file, name
end

-- All names that enumerate(folder, i) gives and accept(name) wants, sorted without regard to upper
-- and lower case. counter: {how many entries were looked at so far}
local function list_folder(enumerate, folder, accept, counter)
  local names, i = {}, 0
  while true do
    local name = enumerate(folder, i)
    if not name or counter[1] > MOST_ENTRIES then
      break
    end
    if accept(name) then
      names[#names + 1] = name
    end
    i = i + 1
    counter[1] = counter[1] + 1
  end
  table.sort(names, function(a, b)
    return a:lower() < b:lower()
  end)
  return names
end

-- The settings in a folder: {name, file (below FXChains)}, and {name, sub = {...}} for folders.
-- Call it without arguments; it calls itself for the folders inside:
--   relative  the folder below FXChains, "Bass/"
--   above     a set with the look of all folders above this one
function P.settings(folder, relative, depth, above, counter)
  folder, relative, depth = folder or SETTINGS_FOLDER, relative or "", depth or 0
  above, counter = above or {}, counter or { 0 }
  -- forget what REAPER remembers of this folder
  r.EnumerateSubdirectories(folder, -1)
  r.EnumerateFiles(folder, -1)

  -- Its first file and folders are the same as those of a folder above it: a link that leads back
  local first_folder = r.EnumerateSubdirectories(folder, 0)
  local look = table.concat({
    r.EnumerateFiles(folder, 0) or "",
    first_folder or "",
    r.EnumerateSubdirectories(folder, 1) or "",
  }, "\n")
  if depth > DEEPEST_FOLDER or above[look] and #look > 2 and first_folder then
    return {}
  end
  above = setmetatable({ [look] = true }, { __index = above })

  local folders = list_folder(r.EnumerateSubdirectories, folder, function(name)
    return name:sub(1, 1) ~= "."
  end, counter)
  local files = list_folder(r.EnumerateFiles, folder, function(name)
    return name:lower():match("^[^.].*%.rfxchain$") ~= nil
  end, counter)

  local settings = {}
  for _, name in ipairs(folders) do
    local sub =
      P.settings(folder .. "/" .. name, relative .. name .. "/", depth + 1, above, counter)
    if #sub > 0 then
      settings[#settings + 1] = { name = name, sub = sub }
    end
  end
  for _, file in ipairs(files) do
    settings[#settings + 1] = { name = file:gsub("%.[^.]*$", ""), file = relative .. file }
  end
  return settings
end

-- The place of the first instrument among the plug-ins from first to last, or of a container with
-- one; nil when there is none
local function find_instrument(track, first, last)
  -- knows the JSFX that are instruments, but none that is offline
  local known_to_reaper = r.TrackFX_GetInstrument(track)
  for i = first, last do
    if i == known_to_reaper or P.is_instrument(track, i) or P.contains_instrument(track, i) then
      return i
    end
  end
end

P.find_instrument = find_instrument

-- the effect of Live Loops stays, the cells of the track need it
local function delete_plugins(track, first, last)
  for i = last, first, -1 do
    if not P.slots.is_live_loops(track, i) then
      r.TrackFX_Delete(track, i)
    end
  end
end

local function is_midi_effect_on(track, index)
  -- not the name that the user gave it
  local ok, name = r.TrackFX_GetNamedConfigParm(track, index, "original_name")
  if not ok then
    name = select(2, r.TrackFX_GetFXName(track, index, ""))
  end
  local short, vendor, kind, is_instrument = P.parse(name)
  if is_instrument then
    return false
  end
  local _, ident = r.TrackFX_GetNamedConfigParm(track, index, "fx_ident")
  local plugin = { short = short, vendor = vendor, kind = kind, ident = ident or "" }
  plugin.categories = reaper_categories.from_user(plugin)
  return P.is_midi_effect(plugin)
end

-- The place behind the MIDI effects that stand at first and right behind it.
local function behind_midi_effects(track, first)
  reaper_categories.read()
  local i = math.max(first, P.slots.first_place(track))
  while i < r.TrackFX_GetCount(track) and is_midi_effect_on(track, i) do
    i = i + 1
  end
  return i
end
P.behind_midi_effects = behind_midi_effects
P.delete_plugins = delete_plugins

-- The instrument of the track stays, and what stands in front of it. The new plug-ins, from
-- first_new on, take the place of those behind it. MIDI effects of the setting work only in front of
-- an instrument, so they go there.
local function replace_audio_effects(track, instrument, first_new)
  local midi_effects = behind_midi_effects(track, first_new) - first_new
  delete_plugins(track, instrument + 1, first_new - 1)
  for i = 0, midi_effects - 1 do
    local MOVE = true
    r.TrackFX_CopyToTrack(track, instrument + 1 + i, track, instrument + i, MOVE)
  end
end

-- Takes the instrument of a setting away again, and the MIDI effects in front of it.
local function keep_only_audio_effects(track, first_new)
  local instrument = find_instrument(track, first_new, r.TrackFX_GetCount(track) - 1)
  local first_effect = instrument and instrument + 1 or behind_midi_effects(track, first_new)
  delete_plugins(track, first_new, first_effect - 1)
end

-- Does delete_plugins take automation away with these plug-ins, points or automation items? For a
-- plug-in inside of a container REAPER tells the place of the container
local function have_automation(track, first, last)
  for i = 0, r.CountTrackEnvelopes(track) - 1 do
    local envelope = r.GetTrackEnvelope(track, i)
    local _, plugin = r.Envelope_GetParentTrack(envelope)
    local has_points = r.CountEnvelopePoints(envelope) > 0 or r.CountAutomationItems(envelope) > 0
    if
      has_points
      and plugin >= first
      and plugin <= last
      and not P.slots.is_live_loops(track, plugin)
    then
      return true
    end
  end
  return false
end

local AUTOMATION_IS_GONE =
  "The automation of the replaced plug-ins was deleted too. Undo brings it back."

-- Puts the plug-ins of a setting on a track. how:
--   nil        a setting with an instrument takes the place of all plug-ins. One without leaves the
--              instrument of the track, and what stands in front of it
--   "effects"  only its Audio FX, in the place of those of the track
--   "all"      in the place of all plug-ins
--   "add"      behind the plug-ins of the track
-- Returns false when REAPER cannot read it. Else true, whether the instrument of the track stayed, and
-- a hint for the user when automation went with the old plug-ins
function P.load(track, file, how)
  if P.frozen(track) then
    return false
  end
  local old_count = r.TrackFX_GetCount(track)
  local path = file:gsub("/", package.config:sub(1, 1))
  local index = r.TrackFX_AddByName(track, path, false, -1)
  if index < 0 or r.TrackFX_GetCount(track) == old_count then
    return false
  end
  if how == "effects" then
    keep_only_audio_effects(track, old_count)
  end
  local instrument = find_instrument(track, 0, old_count - 1)
  local has_new_instrument = find_instrument(track, old_count, r.TrackFX_GetCount(track) - 1)
  local keeps_instrument = instrument ~= nil and how ~= "all" and not has_new_instrument
  local loses_automation = false
  if how == "add" then
    keeps_instrument = instrument ~= nil
  elseif keeps_instrument then
    loses_automation = have_automation(track, instrument + 1, old_count - 1)
    replace_audio_effects(track, instrument, old_count)
  else
    loses_automation = have_automation(track, 0, old_count - 1)
    delete_plugins(track, 0, old_count - 1)
  end
  local name = file:gsub("^.*/", ""):gsub("%.[^.]*$", "")
  note_setting(track, name, file)
  P.slots.settle(track)
  return true, keeps_instrument, loses_automation and AUTOMATION_IS_GONE or nil
end

-- lines of the FX chain of a track that belong to its window, not to a setting: SHOW, LASTSEL,
-- DOCKED, WNDRECT
local function is_window_line(line)
  return line:match("^%s*[SLD][HAO][OSC]%u* ") or line:match("^%s*WNDRECT ")
end

-- the lines inside the block <FXCHAIN of a track's state
local function fx_chain_lines(state)
  local lines, depth, inside = {}, 0, false
  for line in state:gmatch("[^\n]+") do
    local first = line:match("^%s*(%S)")
    if inside then
      if first == ">" and depth == 0 then
        break
      end
      lines[#lines + 1] = line
    end
    if first == "<" then
      depth = depth + 1
      if not inside and depth == 2 and line:match("^%s*<FXCHAIN%s*$") then
        inside = true
        depth = 0
      end
    elseif first == ">" then
      depth = depth - 1
    end
  end
  return lines
end

-- The inside of the track's FX chain as an .RfxChain file has it, without the automation of this
-- song (the blocks <PARMENV), without Analyzers, which show and do not sound, and without the
-- effect of Live Loops. nil without plug-ins
local function chain_as_text(track)
  local ok, state = r.GetTrackStateChunk(track, "", false)
  if not ok then
    return nil
  end
  local lines = P.analyzer.leave_out(fx_chain_lines(state), P.slots.is_name_of_live_loops)
  local kept = {}
  local depth = 0
  local automation_depth -- set while we are inside of an automation block
  for _, line in ipairs(lines) do
    local first = line:match("^%s*(%S)")
    if first == "<" then
      depth = depth + 1
      if not automation_depth and line:match("^%s*<PARMENV ") then
        automation_depth = depth
      end
    elseif first == ">" then
      depth = depth - 1
    end
    if automation_depth then
      if depth < automation_depth then
        automation_depth = nil
      end
    elseif depth > 0 or not is_window_line(line) then
      kept[#kept + 1] = line
    end
  end
  if #kept == 0 then
    return nil
  end
  return table.concat(kept, "\n") .. "\n"
end

-- the name without what a file name cannot have; nil when nothing is left
function P.valid(name)
  name = name:gsub('[/\\:*?"<>|%c]', " "):gsub("%s+", " "):gsub("^[%s.]+", ""):gsub("[%s.]+$", "")
  return name ~= "" and #name < 150 and name or nil
end

local function setting_path(name)
  return SETTINGS_FOLDER .. "/" .. name .. ".RfxChain"
end

function P.exists(name)
  return r.file_exists(setting_path(name))
end

-- true, or false and why
function P.save(track, name)
  name = P.valid(name)
  if not name then
    return false, "This name cannot be used for a file."
  end
  local text = chain_as_text(track)
  if not text then
    return false, "There are no plug-ins on this track."
  end
  r.RecursiveCreateDirectory(SETTINGS_FOLDER, 0)
  local ok, problem = files.write(setting_path(name), text)
  if not ok then
    return false, "The file could not be written: " .. tostring(problem)
  end
  note_setting(track, name, name .. ".RfxChain")
  -- the library reads the list again
  r.SetExtState("ReaPertinoLive", "SettingSaved", tostring(r.time_precise()), false)
  return true
end

-- the places of the plug-ins in the mixer
P.slots = dofile(HERE .. "reapertino_mixer_slots.lua")(P)

return P
