-- Small helpers for the sounds of the library: this computer, names and texts, files, base64.
-- Used by reapertino_sounds.lua and its parts.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Files = dofile(HERE .. "reapertino_files.lua")

local Helpers = {}

-- ---------------- This computer ----------------

local function system_name()
  local name = (os.getenv("REAPERTINO_OS") or r.GetOS()):lower()
  if name:find("^win") then
    return "win"
  elseif name:find("osx") or name:find("mac") then
    return "mac"
  end
  return "linux"
end
-- "win", "mac" or "linux"
Helpers.os = system_name()

-- Folders have / between their parts everywhere, also on Windows: REAPER understands both there.
function Helpers.slash(path)
  if Helpers.os == "win" then
    return (path:gsub("\\", "/"))
  end
  return path
end

function Helpers.absolute(path)
  return path:sub(1, 1) == "/" or Helpers.os == "win" and path:find("^%a:/") ~= nil
end

local home = os.getenv(Helpers.os == "win" and "USERPROFILE" or "HOME") or ""
Helpers.HOME = Helpers.slash(home)
-- favourites, the user's own folders, the list of the last search
Helpers.DATA_FOLDER = r.GetResourcePath() .. "/Data/ReaPertino/"

-- ---------------- Names and texts ----------------

-- One space between words, none at the ends, no control characters.
local function clean(text)
  return (text:gsub("%c", " "):gsub("%s+", " "):gsub("^ ", ""):gsub(" $", ""))
end
Helpers.clean = clean

-- gfx and utf8.codes want proper UTF-8
local function valid_utf8(text)
  if utf8.len(text) then
    return text
  end
  return (text:gsub("[\x80-\xFF]", "?"))
end
Helpers.valid_utf8 = valid_utf8

-- A text for the search: small letters without accents, however they are written ("Ü" as one
-- character or as U and two dots).
function Helpers.fold(text)
  -- for the characters U+00C0 to U+00DF and their small letters
  local PLAIN = "aaaaaaaceeeeiiiidnooooo ouuuuyps"
  text = text:lower()
  if not text:find("[\x80-\xFF]") then
    return text
  end
  text = text:gsub("\xC3([\x80-\xBF])", function(second_byte)
    local place = (second_byte:byte() & 31) + 1
    return PLAIN:sub(place, place)
  end)
  -- U+0300 to U+036F: accents that follow their letter
  text = text:gsub("\xCC[\x80-\xBF]", ""):gsub("\xCD[\x80-\xAF]", "")
  return text
end

-- "file.ext" of a path
local function base_name(path)
  return path:match("[^/\\]+$") or path
end
Helpers.base_name = base_name

-- "file" of a path
function Helpers.stem(path)
  return (base_name(path):gsub("%.[^.]*$", ""))
end

function Helpers.folder_of(path)
  return path:match("^(.*)[/\\]") or ""
end

local LONG_WORDS = {
  SEC = "Section",
  SOLO = "Solo",
  KS = "Keyswitch",
  FEMALE = "Female",
  MALE = "Male",
  MIXED = "Mixed",
}

local function capitalize(text)
  return (text:gsub("^%l", string.upper))
end

-- "1st-violin-SEC-pizzicato" -> "1st Violin Section Pizzicato"; names with spaces stay as they are
function Helpers.nice(name)
  name = clean(valid_utf8(name))
  if name:match("^%l+$") then
    return capitalize(name)
  end
  if name:find(" ") or not name:find("%a[-_]%a") then
    return name
  end
  name = name:gsub("[-_]+", " "):gsub("[^ ]+", function(word)
    return LONG_WORDS[word] or capitalize(word)
  end)
  return clean(name)
end

-- ---------------- Files ----------------

-- No patch is larger than 64 MB.
local MOST_BYTES = 1 << 26

-- The first so many bytes of a file; without a number all of it. nil if it cannot be read.
local function read_file(path, byte_count)
  local file = io.open(path, "rb")
  if not file then
    return nil
  end
  if not byte_count then
    local size = file:seek("end")
    if not size or size > MOST_BYTES then
      file:close()
      return nil
    end
    file:seek("set")
  end
  local text = file:read(byte_count or "a")
  file:close()
  return text
end
Helpers.read_file = read_file

Helpers.Files = Files

-- Writes a file into the data folder, whole or not at all.
local function write_data(name, text)
  r.RecursiveCreateDirectory(Helpers.DATA_FOLDER:sub(1, -2), 0)
  local ok = Files.write(Helpers.DATA_FOLDER .. name, text)
  return ok
end
Helpers.write_data = write_data

-- The lines of a file in the data folder; none if there is no such file.
function Helpers.read_lines(name)
  local path = Helpers.DATA_FOLDER .. name
  Files.mend(path)
  local lines = {}
  for line in (read_file(path) or ""):gmatch("[^\n]+") do
    lines[#lines + 1] = line
  end
  return lines
end

-- A list that is there but cannot be read must not be written anew: everything in it would be gone.
function Helpers.can_replace(name)
  local NO_SUCH_FILE = 2
  local path = Helpers.DATA_FOLDER .. name
  Files.mend(path)
  local file, _, code = io.open(path, "rb")
  if file then
    file:close()
    return true
  end
  return code == NO_SUCH_FILE
end

-- Writes a list into the data folder, one line for each entry.
function Helpers.write_lines(name, lines)
  return write_data(name, table.concat(lines, "\n") .. (#lines > 0 and "\n" or ""))
end

-- ---------------- Base64 ----------------

-- Two letters stand for 12 bits: tables with all 4096 pairs are quicker than single letters.
local LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local PAIR_OF, BITS_OF = {}, {}
for bits = 0, 4095 do
  local first, second = bits // 64 + 1, bits % 64 + 1
  local pair = LETTERS:sub(first, first) .. LETTERS:sub(second, second)
  PAIR_OF[bits] = pair
  BITS_OF[pair] = bits
end

function Helpers.encode(bytes)
  local pairs_, count, whole = {}, 0, #bytes // 3 * 3
  for i = 1, whole, 3 do
    local a, b, c = bytes:byte(i, i + 2)
    pairs_[count + 1] = PAIR_OF[a << 4 | b >> 4]
    pairs_[count + 2] = PAIR_OF[(b & 15) << 8 | c]
    count = count + 2
  end
  local left = #bytes - whole
  if left == 1 then
    pairs_[count + 1] = PAIR_OF[bytes:byte(-1) << 4] .. "=="
  elseif left == 2 then
    local a, b = bytes:byte(-2, -1)
    pairs_[count + 1] = PAIR_OF[a << 4 | b >> 4] .. PAIR_OF[(b & 15) << 8]:sub(1, 1) .. "="
  end
  return table.concat(pairs_)
end

-- byte_count: only about the first so many bytes. nil if the text is no base64.
function Helpers.decode(text, byte_count)
  if byte_count then
    text = text:sub(1, (byte_count + 2) // 3 * 4)
  end
  text = text:gsub("=+$", "")
  local parts, count, whole, char = {}, 0, #text // 4 * 4, string.char
  for i = 1, whole, 4 do
    local first, second = BITS_OF[text:sub(i, i + 1)], BITS_OF[text:sub(i + 2, i + 3)]
    if not first or not second then
      return nil
    end
    count = count + 1
    parts[count] = char(first >> 4, (first & 15) << 4 | second >> 8, second & 255)
  end
  -- two letters are one more byte, three letters two
  local rest = text:sub(whole + 1)
  if #rest >= 2 then
    local bits = (BITS_OF[rest:sub(1, 2)] or 0) << 12
    if #rest == 2 then
      parts[count + 1] = char(bits >> 16)
    else
      bits = bits | (BITS_OF[rest:sub(3, 3) .. "A"] or 0)
      parts[count + 1] = char(bits >> 16, bits >> 8 & 255)
    end
  end
  return table.concat(parts)
end

return Helpers
