-- What the ear of Flex Pitch has heard before, so that a second look at a region costs nothing. A part
-- of reapertino_pitch_ear.lua.
local part = ...
local r = reaper
local floor = math.floor
local memory = {}

local BROKEN = part("units").BROKEN

-- ---------------- What was heard ----------------
-- [name of the sound] =
--   blocks   [number] = what reapertino_pitch_ear_path.lua has packed: about six bytes for each frame
--   count    how many frames these are
--   last     the finished track and notes of the last job, see listen in reapertino_pitch_ear.lua.
--            Not all sounds have it
--   used     the higher, the later it was used
memory.heard = {}
local heard = memory.heard
local last_use = 0

-- so many sounds and frames are kept, and so many frames of finished tracks
local MOST_SOUNDS, MOST_FRAMES, MOST_FINISHED = 60, 4000000, 400000

function memory.forget()
  for name in pairs(heard) do
    heard[name] = nil
  end
end

-- The least used go when it gets too much
function memory.clean()
  while true do
    local sounds, frames, finished = 0, 0, 0
    local oldest, oldest_finished -- a name, an entry
    for name, entry in pairs(heard) do
      sounds = sounds + 1
      frames = frames + entry.count
      if not oldest or entry.used < heard[oldest].used then
        oldest = name
      end
      if entry.last then
        finished = finished + entry.last.track.n
        if not oldest_finished or entry.used < oldest_finished.used then
          oldest_finished = entry
        end
      end
    end
    if oldest_finished and finished > MOST_FINISHED and oldest_finished.used ~= last_use then
      oldest_finished.last = nil
    elseif sounds > 1 and (sounds > MOST_SOUNDS or frames > MOST_FRAMES) then
      heard[oldest] = nil
    else
      return
    end
  end
end

-- ---------------- Peaks ----------------
-- REAPER's own peaks. A file that has none yet, or only those of what it was before, gets them here, a
-- little with each call: that also makes REAPER read a changed file anew
local ASK, WORK, FINISH = 0, 1, 2 -- modes of PCM_Source_BuildPeaks
local has_peaks, asked = {}, 0 -- [name] = true, or false while they are being made
local MOST_ASKED = 500

function memory.is_there(source)
  return source and r.ValidatePtr2(0, source, "PCM_source*")
end

-- a name for a source as long as it is open
function memory.source_name(source, length, channels)
  local file = r.GetMediaSourceFileName(source, "")
  return ("%s %s %.9f %d"):format(tostring(source), file, length, channels)
end

-- True when its peaks are there. They are made for so many seconds
function memory.has_peaks(source, name, seconds)
  local done = has_peaks[name]
  if done == nil then
    if asked > MOST_ASKED then
      has_peaks, asked = {}, 0
    end
    done = r.PCM_Source_BuildPeaks(source, ASK) == 0
    asked = asked + 1
  end
  if not done then
    local stop = r.time_precise() + seconds
    repeat
      done = r.PCM_Source_BuildPeaks(source, WORK) == 0
    until done or r.time_precise() > stop
    if done then
      r.PCM_Source_BuildPeaks(source, FINISH)
    end
  end
  has_peaks[name] = done
  return done
end

-- asks REAPER anew, the file may have changed
function memory.ask_for_peaks(source, name)
  has_peaks[name] = nil
  memory.has_peaks(source, name, 0)
end

-- ---------------- The name of a sound ----------------
-- a sum over a second of its samples: a file may be rendered again with the same length
local function checksum(source, length, channels)
  local PLACES, SAMPLES, RATE = 8, 512, 4000
  local sum, buffer = 0, r.new_array(SAMPLES * channels * 2)
  for i = 0, PLACES - 1 do
    local at = length * i / PLACES
    local got = r.PCM_Source_GetPeaks(source, RATE, at, channels, SAMPLES, 0, buffer) & 0xFFFFF
    if got > 0 then
      for _, v in ipairs(buffer.table(1, got * channels)) do
        local number = v > -BROKEN and v < BROKEN and floor(v * 1e6) or 7
        sum = (sum * 31 + number) & 0xFFFFFFFFFFFF
      end
    end
  end
  return sum
end

-- its file, how long it is, which part and which channels of it, and the sum
local function sound_name(source, length, rate, channels, picked)
  local words, inner = {}, source
  if picked then
    words[1] = "only " .. table.concat(picked, "+")
  end
  while inner do
    local is_section, from, section_length, is_reversed = r.PCM_Source_GetSectionInfo(inner)
    if is_section then
      words[#words + 1] = ("section %.9f %.9f %s"):format(from, section_length, is_reversed)
    end
    local parent = r.GetMediaSourceParent(inner)
    if not parent then
      break
    end
    inner = parent
  end
  local file = r.GetMediaSourceFileName(inner, "")
  words[#words + 1] = file ~= "" and file or tostring(source)
  words[#words + 1] = ("%.9f %d %d"):format(length, rate, channels)
  words[#words + 1] = tostring(checksum(source, length, channels))
  return table.concat(words, "\n")
end

-- what is remembered of this sound, see above
function memory.of(source, length, rate, channels, picked)
  local name = sound_name(source, length, rate, channels, picked)
  if not heard[name] then
    heard[name] = { blocks = {}, count = 0 }
  end
  last_use = last_use + 1
  heard[name].used = last_use
  return heard[name]
end

return memory
