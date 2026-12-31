-- Bounce Regions in Place: the audio files. Finds names for them, sees where their sound ends, and
-- cuts the silence off. Used by reapertino_bounce_render.lua.
local r = reaper
local floor, max, min = math.floor, math.max, math.min

local Files = {}

local SEPARATOR = package.config:sub(1, 1)
-- -90 dB: no signal any more
local SILENCE = 3e-5

-- ---------------- Names ----------------

-- names that Windows keeps for devices, beside COM1, LPT1 and so on
local DEVICE_NAMES = { CON = true, PRN = true, AUX = true, NUL = true }

-- A name that every system takes, without the $ of REAPER's wildcards. Also without ".wav": REAPER
-- does not write it twice, so its file would have another name than the one we looked for.
function Files.legal_name(name)
  local MOST_BYTES = 120
  name = name:gsub('[%c/\\:*?"<>|$]', "_"):gsub("^[%s%.]+", ""):gsub("[%s%.]+$", "")
  while name:lower():find("%.wav$") do
    name = name:sub(1, -5):gsub("[%s%.]+$", "")
  end
  while #name > MOST_BYTES do
    local last_letter = utf8.offset(name, -1) or #name
    name = name:sub(1, last_letter - 1)
  end
  name = name:gsub("%s+$", "")
  if name == "" then
    return "Bounce"
  end
  local before_dot = name:upper():match("^[^.]*")
  local is_device = DEVICE_NAMES[before_dot]
    or before_dot:find("^COM%d$")
    or before_dot:find("^LPT%d$")
  return is_device and "Bounce " .. name or name
end

function Files.path(folder, file_name)
  return folder .. SEPARATOR .. file_name
end

-- Is there anything with this name? REAPER only sees files that can be opened, not a link to a drive
-- that is away. A thing that is there can be renamed to the name it has.
local function is_taken(path)
  return r.file_exists(path) or os.rename(path, path) ~= nil
end

-- A name that nothing has yet, without ".wav": "Vocal_bip", "Vocal_bip_2" ...
function Files.unused_name(folder, name)
  local result, number = name, 1
  while is_taken(Files.path(folder, result .. ".wav")) do
    number = number + 1
    result = name .. "_" .. number
  end
  return result
end

-- The folder of the project for recordings.
function Files.folder()
  local path = r.GetProjectPathEx(0, "")
  r.RecursiveCreateDirectory(path, 0)
  return (path:gsub("[/\\]+$", ""))
end

-- Can a file be written there? When REAPER finds out itself, its window stays open with an error.
function Files.is_writable(folder)
  local path = Files.path(folder, Files.unused_name(folder, "Bounce") .. ".wav")
  local file = io.open(path, "wb")
  if not file then
    return false
  end
  file:close()
  os.remove(path)
  return true
end

-- ---------------- Sound ----------------

-- The highest value in this part of a file, 1 is full level.
local function peak(source, start, stop)
  local BY_PEAK, TARGET_DB = 2, 1
  local factor = r.CalculateNormalization(source, BY_PEAK, TARGET_DB, start, stop)
  -- with 1 dB as the target the answer 1 can only mean that there is nothing
  if factor == 1 then
    return 0
  end
  return 10 ^ (TARGET_DB / 20) / factor
end

-- Where the sound of a file ends, in seconds; 0: it is silent.
function Files.sound_end(source, length)
  local ending = length
  for _, step in ipairs({ 0.5, 0.05 }) do
    while ending > 0 and peak(source, max(0, ending - step), ending) < SILENCE do
      ending = ending - step
    end
  end
  return max(0, ending)
end

-- ---------------- A shorter WAV file ----------------

-- Writes the "data" chunk with its first byte_count bytes, and what stands before it.
local function write_shortened(input, output, other_chunks, byte_count)
  local MOST_AT_ONCE = 1 << 20
  local padding = byte_count & 1
  local before_data = table.concat(other_chunks)
  local riff_size = #"WAVE" + #before_data + 8 + byte_count + padding
  assert(
    output:write(
      "RIFF",
      string.pack("<I4", riff_size),
      "WAVE",
      before_data,
      "data",
      string.pack("<I4", byte_count)
    )
  )
  while byte_count > 0 do
    local bytes = input:read(min(byte_count, MOST_AT_ONCE))
    assert(bytes and #bytes > 0)
    assert(output:write(bytes))
    byte_count = byte_count - #bytes
  end
  if padding == 1 then
    assert(output:write("\0"))
  end
  assert(output:close())
end

-- Writes the first seconds of a WAV file into a file of their own. Returns false when it is not one
-- of the simple kind: then the long one is good enough.
function Files.shorten(from_path, to_path, seconds)
  -- the size of a file with more data stands elsewhere (RF64)
  local MOST_DATA, MOST_CHUNK = 0xFFFFFF00, 1 << 24
  local input = io.open(from_path, "rb")
  if not input then
    return false
  end
  local output
  local ok = pcall(function()
    local head = input:read(12)
    assert(head and #head == 12 and head:sub(1, 4) == "RIFF" and head:sub(9) == "WAVE")
    local chunks, frame_size, rate = {}, nil, nil
    while true do
      local chunk_head = input:read(8)
      assert(chunk_head and #chunk_head == 8)
      local id, size = chunk_head:sub(1, 4), string.unpack("<I4", chunk_head, 5)
      if id == "data" then
        local byte_count = floor(seconds * rate + 0.5) * frame_size
        assert(byte_count > 0 and byte_count < size and size < MOST_DATA)
        output = assert(io.open(to_path, "wb"))
        write_shortened(input, output, chunks, byte_count)
        return
      end
      assert(size < MOST_CHUNK)
      local padded_size = size + (size & 1)
      local body = input:read(padded_size)
      assert(body and #body == padded_size)
      if id == "fmt " then
        rate, frame_size = string.unpack("<I4", body, 5), string.unpack("<I2", body, 13)
        assert(rate > 0 and frame_size > 0)
      end
      chunks[#chunks + 1] = chunk_head .. body
    end
  end)
  input:close()
  if not ok and output then
    pcall(output.close, output)
    os.remove(to_path)
  end
  return ok
end

return Files
