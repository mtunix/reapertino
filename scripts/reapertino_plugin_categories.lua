-- REAPER's own categories for plug-ins, as its window Browse FX shows them, and what they are called
-- in the menu of ReaPertino. Used by reapertino_plugins.lua, which also has the words in the names.
-- This file only reads: REAPER writes both files itself, at once after each change. How that was
-- found out: docs/development/plugin-categories.md
--
--   reaper-fxfolders.ini  where the user has put a plug-in. It stays until the user changes it
--   reaper-fxtags.ini     what the plug-in says about itself. REAPER fills it when it looks for
--                         plug-ins
--
-- In both the lines stand in the section [category]:
--   reaeq.vst.so=EQ
--   Channel_Tool.vst3=EQ|Dynamics|Stereo
--   WaveShell1_VST3_10.0.vst3<1155363778=Dynamics
--
-- The first file also has the section [HiddenFX], what the user (or REAPER) has hidden there:
--   Item0=utility/volume
--   Item1=/usr/lib/vst3/Channel_Tool.vst3
local r = reaper

local C = {}

-- REAPER's names in small letters, and what they are in our menu. What is not here says nothing
-- about what a plug-in does ("Stereo", "Mono", "Mastering"), belongs to instruments ("Synth",
-- "Drum"), or has no place in our menu ("Restoration"). Our own names count too, see C.start
local OUR_NAMES = {
  ["allpass"] = "Filter",
  ["ambisonics"] = "Imaging",
  ["amplifier"] = "Utility", -- of LV2, where it means gain
  ["analyser"] = "Metering",
  ["analysis"] = "Metering",
  ["analyzer"] = "Metering",
  ["bandpass"] = "Filter",
  ["channel strip"] = "Multi Effects",
  ["chorus"] = "Modulation",
  ["comb"] = "Filter",
  ["compressor"] = "Dynamics",
  ["converter"] = "Utility",
  ["dynamics - multiband"] = "Dynamics",
  ["expander"] = "Dynamics",
  ["external"] = "Utility",
  ["flanger"] = "Modulation",
  ["gate"] = "Dynamics",
  ["generator"] = "Utility",
  ["granular"] = "Multi Effects",
  ["guitar"] = "Amps and Pedals",
  ["highpass"] = "Filter",
  ["limiter"] = "Dynamics",
  ["lowpass"] = "Filter",
  ["mixer"] = "Utility",
  ["modulator"] = "Modulation",
  ["multieq"] = "EQ",
  ["paraeq"] = "EQ",
  ["phaser"] = "Modulation",
  ["pitch correction"] = "Pitch",
  ["pitch shift"] = "Pitch",
  ["room"] = "Reverb",
  ["spatial"] = "Imaging",
  ["surround"] = "Imaging",
  ["tone generator"] = "Utility",
  ["tools"] = "Utility",
  ["tuner"] = "Metering",
  ["up-downmix"] = "Imaging",
  ["waveshaper"] = "Distortion",
}

-- Names that plug-ins give themselves when they have nothing better: an analyzer is under "Tools",
-- a delay under "Room", because the old VST has no name for it. The words in the name know more
local VAGUE = {
  ["analysis"] = true,
  ["external"] = true,
  ["generator"] = true,
  ["other"] = true,
  ["room"] = true,
  ["tone generator"] = true,
  ["tools"] = true,
  ["tuner"] = true, -- also corrects the pitch, as ReaTune
  ["utility"] = true,
}

-- the text of both files when they were read last, and what was in it:
-- [key of the plug-in] = REAPER's names, "EQ|Stereo"
local FROM_USER, FROM_PLUGIN = "reaper-fxfolders.ini", "reaper-fxtags.ini"
local texts = {}
local names_of = { [FROM_USER] = {}, [FROM_PLUGIN] = {} }
local hidden = {} -- {[ident in small letters, of some VST only the file name] = true}

-- ---------------- The files ----------------

-- "" when there is none, or it cannot be read
local function read_file(name)
  local file = io.open(r.GetResourcePath() .. "/" .. name, "rb")
  if not file then
    return ""
  end
  local text = file:read("a")
  file:close()
  return text or ""
end

-- calls fn(line) for the lines of one section
local function each_line(text, section, fn)
  local is_inside = false
  for line in text:gmatch("[^\r\n]+") do
    if line:sub(1, 1) == "[" then
      is_inside = line:lower():match("^%[(.*)%]") == section
    elseif is_inside then
      fn(line)
    end
  end
end

-- Lines that are damaged are left out. The user may have a category with "=" in its name, and the ident
-- of a plug-in may have one too: a line does not tell where the ident ends. So it is taken once up to
-- the first and once up to the last "=". One that no plug-in has does no harm
local function read_categories(text)
  local names = {}
  each_line(text, "category", function(line)
    for _, pattern in ipairs({ "^([^=]+)=(.*)$", "^(.+)=([^=]*)$" }) do
      local key, value = line:match(pattern)
      if key then
        names[key:lower()] = value
      end
    end
  end)
  return names
end

local function read_hidden(text)
  local idents = {}
  each_line(text, "hiddenfx", function(line)
    local ident = line:match("^Item%d+=(.+)$")
    if ident then
      idents[ident:lower()] = true
    end
  end)
  return idents
end

-- Reads both files. Returns true when something in them is new.
function C.read()
  local is_new = false
  for name in pairs(names_of) do
    local text = read_file(name)
    if text ~= texts[name] then
      texts[name] = text
      names_of[name] = read_categories(text)
      if name == FROM_USER then
        hidden = read_hidden(text)
      end
      is_new = true
    end
  end
  return is_new
end

-- our_categories: the list of the menu. Users can add each of these names to REAPER's categories
function C.start(our_categories)
  for _, category in ipairs(our_categories) do
    OUR_NAMES[category:lower()] = category
  end
end

-- ---------------- One plug-in ----------------

-- plugin: {kind, ident (from EnumInstalledFX or "fx_ident"), short, vendor}, see P.all() in
-- reapertino_plugins.lua

-- What a plug-in may be called in both files, the first one that is there counts:
--   VST   its file name, in which REAPER puts "_" for each byte that is no letter, digit or dot. In
--         a file with several plug-ins the number of this one follows. "fx_ident" always has it
--   JSFX  its file name as it is, without the folder
--   CLAP, LV2 and REAPER's own  the ident
--   AU    "Apple: AUDelay" in files from Macs. Not tried, there was no Mac
local function keys_of(plugin)
  local kind, ident = plugin.kind, plugin.ident
  if kind:find("^VST") then
    local path, number = ident:match("^([^<]*)(.*)$")
    local file = path:match("[^/\\]*$"):gsub("[^A-Za-z0-9_.]", "_")
    return { file .. number, file }
  elseif kind == "JS" then
    return { ident:match("[^/\\]*$") }
  elseif kind == "AU" then
    return { plugin.vendor .. ": " .. plugin.short, ident }
  end
  return { ident }
end

local function names_in(file, plugin)
  for _, key in ipairs(keys_of(plugin)) do
    local names = names_of[file][key:lower()]
    if names then
      return names:lower()
    end
  end
  return ""
end

-- Has the user hidden it in the window Browse FX? REAPER 7.86 leaves these out of EnumInstalledFX
-- after its next start, and older ones not always. Before 7.83 nothing can be hidden
function C.is_hidden(plugin)
  local ident = plugin.ident:lower()
  return hidden[ident] or plugin.kind:find("^VST") and hidden[ident:match("[^/\\]*$")] or false
end

-- The categories of our menu into which the user has put this plug-in, in the order of REAPER, which
-- is that of the alphabet. Empty when there is none, or when we have none of them.
function C.from_user(plugin)
  local list, is_there = {}, {}
  for name in names_in(FROM_USER, plugin):gmatch("[^|]+") do
    local category = OUR_NAMES[name]
    if category and not is_there[category] then
      list[#list + 1] = category
      is_there[category] = true
    end
  end
  return list
end

-- What the plug-in says about itself: the first name that we have, or nil. Plug-ins write the most
-- important one first. The second value is one of the vague names, for when nothing else is known.
function C.from_plugin(plugin)
  local vague
  for name in names_in(FROM_PLUGIN, plugin):gmatch("[^|]+") do
    if OUR_NAMES[name] and not VAGUE[name] then
      return OUR_NAMES[name], vague
    end
    vague = vague or OUR_NAMES[name]
  end
  return nil, vague
end

return C
