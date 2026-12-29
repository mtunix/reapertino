-- The sounds of this computer for the library: finds the patches of the installed instruments,
-- sorts them by kind of sound as Logic does (not by plug-in), searches them, and puts one on a
-- track. Without a window, so that it can be tested alone (tests/test_library.py); the window is
-- reapertino_panel_library.lua.
--
-- This file has the search, the favourites and what tells sounds of the same name apart. Its parts:
--   reapertino_sounds_categories.lua   the kinds of sounds, and sorting by name and folder
--   reapertino_sounds_plugins.lua      the plug-ins, their files, and how a file gets into them
--   reapertino_sounds_finder.lua       the folders, the search for files, the list
--   reapertino_sounds_track.lua        the sound of a track, and loading one
--   reapertino_sounds_helpers.lua      small helpers
--
-- To support another instrument: add its kind of file in reapertino_sounds_plugins.lua, and in
-- reapertino_sounds_finder.lua its folders and a reader.
--
-- A sound is a file (or a voice in a file), or an instrument itself. Its fields:
--   id, name     as text; the id is made of the others
--   kind         a key of Sounds.KINDS: "surge", "ds", "sfz", "dexed", "vital", "uhe", "six", or
--                "plugin" for the instrument itself or a preset that REAPER keeps for it
--   path         the file; for "plugin" the ident of the plug-in
--   n            voice of a cartridge, from 0
--   preset       name of REAPER's preset
--   plug         only "plugin": {name, ident, short}
--   product      only "uhe": the plug-in, for example "Diva"
--   cat          kind of sound, see reapertino_sounds_categories.lua
--   by           author or library
--   low, sort    the text for the search, and the one for the order by name
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_sounds_helpers.lua")
local Categories = dofile(HERE .. "reapertino_sounds_categories.lua")
local Plugins = dofile(HERE .. "reapertino_plugins.lua")

local function load_part(name, ...)
  return assert(loadfile(HERE .. "reapertino_sounds_" .. name .. ".lua"))(...)
end
local SoundPlugins = load_part("plugins", Helpers, Plugins)

local FAVORITES_FILE = "favorites.txt"

local Sounds = {
  plugins = Plugins,
  names = Categories.names,
  files = Helpers.Files, -- writes files whole or not at all, see reapertino_files.lua
  -- this computer
  os = Helpers.os, -- "win", "mac" or "linux"
  slash = Helpers.slash,
  absolute = Helpers.absolute,
  home = Helpers.HOME,
  data = Helpers.DATA_FOLDER,
  -- texts
  fold = Helpers.fold,
  nice = Helpers.nice,
  encode = Helpers.encode,
  decode = Helpers.decode,
  -- kinds of sounds
  CATEGORIES = Categories.LIST,
  category = Categories.by_key,
  sort_in = Categories.sort_in,
  for_symbol = Categories.for_symbol,
  instrument_kind = Categories.instrument_kind,
  -- plug-ins
  instrument = SoundPlugins.instrument,
  KINDS = SoundPlugins.KINDS,
  voices = SoundPlugins.voices,
  plug_name = SoundPlugins.plugin_of,
}
load_part("finder", Sounds, Helpers, Categories, SoundPlugins)
load_part("track", Sounds, SoundPlugins)

-- ---------------- Search ----------------

local function has_all_words(text, words)
  for i = 1, #words do
    if not text:find(words[i], 1, true) then
      return false
    end
  end
  return true
end

-- The sounds with these words in any order; each must be there. Those whose name begins with the
-- first word come first, then those with all words in the name.
function Sounds.search(list, text)
  local words = {}
  for word in Helpers.fold(text):gmatch("%S+") do
    words[#words + 1] = word
  end
  if #words == 0 then
    return list
  end
  local first_word = words[1]
  local at_start, in_name, elsewhere = {}, {}, {}
  for _, sound in ipairs(list) do
    if has_all_words(sound.low, words) then
      local name = Helpers.fold(sound.name)
      local group = elsewhere
      if has_all_words(name, words) then
        group = name:sub(1, #first_word) == first_word and at_start or in_name
      end
      group[#group + 1] = sound
    end
  end
  table.move(in_name, 1, #in_name, #at_start + 1, at_start)
  return table.move(elsewhere, 1, #elsewhere, #at_start + 1, at_start)
end

-- Is the sound of this kind, or of one below it?
function Sounds.inside(category, sound)
  local its_category = Categories.by_key[sound.cat]
  return sound.cat == category or its_category and its_category.parent == category
end

-- ---------------- Sounds of the same name ----------------

local function by_text(sound)
  return sound.by or ""
end
local function folder_text(sound)
  local folder = Helpers.base_name(Helpers.folder_of(sound.path))
  return Helpers.valid_utf8(Helpers.clean(folder))
end

-- What can tell sounds apart, the simplest first: the plug-in, who made it or its bank, its
-- folder, or both.
local TEXTS = {
  SoundPlugins.plugin_of,
  by_text,
  folder_text,
  function(sound)
    return by_text(sound) .. " / " .. folder_text(sound)
  end,
}

local function count_different(sounds, text_of)
  local seen, count = {}, 0
  for _, sound in ipairs(sounds) do
    local text = text_of(sound)
    if text ~= "" and not seen[text] then
      seen[text] = true
      count = count + 1
    end
  end
  return count
end

-- The first of TEXTS that tells most of these sounds apart.
local function best_text(sounds)
  local best, most = nil, -1
  for _, text_of in ipairs(TEXTS) do
    local count = count_different(sounds, text_of)
    if count > most then
      best, most = text_of, count
    end
  end
  return best
end

-- What tells sounds of the same name apart: id -> text. Nothing when the plug-in is enough: it is
-- shown anyway.
function Sounds.tell_apart(list)
  local same_name, apart = {}, {}
  for _, sound in ipairs(list) do
    if sound.kind then
      local sounds = same_name[sound.name]
      if sounds then
        sounds[#sounds + 1] = sound
      else
        same_name[sound.name] = { sound }
      end
    end
  end
  for _, sounds in pairs(same_name) do
    local text_of = #sounds > 1 and best_text(sounds)
    if text_of and text_of ~= SoundPlugins.plugin_of then
      for _, sound in ipairs(sounds) do
        local text = text_of(sound)
        if text ~= "" then
          apart[sound.id] = text
        end
      end
    end
  end
  return apart
end

-- ---------------- Favourites ----------------

local favorites -- id -> true; nil: not read yet

function Sounds.favorites()
  if not favorites then
    favorites = {}
    for _, id in ipairs(Helpers.read_lines(FAVORITES_FILE)) do
      favorites[id] = true
    end
  end
  return favorites
end

-- Returns false if the list cannot be written.
function Sounds.set_favorite(id, is_favorite)
  if not Helpers.can_replace(FAVORITES_FILE) then
    return false
  end
  favorites = nil -- read again: another REAPER may have changed it
  Sounds.favorites()[id] = is_favorite or nil
  local ids = {}
  for favorite in pairs(favorites) do
    ids[#ids + 1] = favorite
  end
  table.sort(ids)
  return Helpers.write_lines(FAVORITES_FILE, ids)
end

return Sounds
