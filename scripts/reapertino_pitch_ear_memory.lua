-- What the ear of Flex Pitch has heard before, so that a second look at a region costs nothing. A part
-- of reapertino_pitch_ear.lua.
local memory = {}

-- ---------------- What was heard ----------------
-- [name of the sound, see reapertino_ear_reader.lua] =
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

-- what is remembered of the sound with this name, see above
function memory.of(name)
  if not heard[name] then
    heard[name] = { blocks = {}, count = 0 }
  end
  last_use = last_use + 1
  heard[name].used = last_use
  return heard[name]
end

return memory
