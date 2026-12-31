-- The Analyzer: reads what the effect behind a ReaEQ hears (effects/reapertino_analyzer.jsfx) and
-- lets it move calmly. Which effect belongs to which ReaEQ: reapertino_analyzer.lua.
--
-- Script and effect share memory (gmem). The effect shows its ticket, a number that no other one
-- has, in its first parameter, and sleeps until somebody writes this ticket into its place and
-- counts up there. So it only calculates while Ear.listen is called.
local r = reaper
local max, min, exp = math.max, math.min, math.exp
local Ear = {}

-- The shared memory. The same numbers stand in the effect, which explains them
local MEMORY = "ReaPertinoAnalyzer"
local FIRST, PLACES, PLACE_SIZE = 16, 100, 4096
local ASKED, COUNTER, WRITER, NEWEST, FRAMES_AT = 0, 1, 2, 3, 8
local FRAMES, BANDS = 32, 121
local FRAME_SIZE = 1 + BANDS

local PLAYING = 1 -- a bit of GetPlayState
local OLDEST = 0.3 -- seconds: a frame that was heard longer ago is not shown any more

-- how the picture moves: up within a moment, down in a straight line
local RISE = 0.04 -- seconds until two thirds of the way up
local FALL = 28 -- dB per second
local LEAST_CHANGE = 0.05 -- dB: less is not worth a new picture

Ear.BANDS = BANDS -- from 20 Hz to 20 kHz, each as far from the next on the scale of the picture
Ear.SILENCE = -90 -- dB, nothing falls lower

-- the level of each band in dB, as it is shown now
Ear.levels = {}
-- at: time of the last call. newest: number of the last frame, that came at newest_at
local heard = { ticket = nil, at = nil, newest = nil, newest_at = 0 }

function Ear.forget()
  for band = 1, BANDS do
    Ear.levels[band] = Ear.SILENCE
  end
  heard.ticket, heard.at, heard.newest = nil, nil, nil
end
Ear.forget()

local is_attached = false
local function memory(place)
  if not is_attached then
    r.gmem_attach(MEMORY)
    is_attached = true
  end
  return r.gmem_read(place)
end

-- The frame that is heard now, as its place in the memory, or nil. REAPER calculates up to some
-- tenths of a second ahead, so the newest one is not yet heard
local function frame_now(place, now)
  local newest = math.floor(memory(place + NEWEST))
  if newest ~= heard.newest then
    heard.newest, heard.newest_at = newest, now
  elseif now - heard.newest_at > OLDEST then
    return nil -- REAPER stands still, and its effects too
  end
  local is_playing = r.GetPlayState() & PLAYING ~= 0
  local playhead = r.GetPlayPosition()
  for back = 0, FRAMES - 2 do -- the oldest one may be written just now
    local frame = place + FRAMES_AT + ((newest - back) % FRAMES) * FRAME_SIZE
    local time = memory(frame)
    if newest - back < 1 or time < -1e8 then
      return nil
    elseif not is_playing or time <= playhead and time > playhead - OLDEST then
      return frame
    end
  end
end

-- Asks the effect with this ticket for its spectrum and moves Ear.levels towards it. To be called
-- again and again. ticket nil: nobody is asked, the levels fall. now: r.time_precise().
-- True when the levels have changed
function Ear.listen(ticket, now)
  if ticket and ticket ~= heard.ticket then
    Ear.forget()
    heard.ticket = ticket
  end
  local elapsed = min(0.5, now - (heard.at or now))
  heard.at = now

  local frame
  if ticket and ticket > 0 then
    local place = math.floor(FIRST + (ticket % PLACES) * PLACE_SIZE)
    r.gmem_write(place + ASKED, ticket)
    r.gmem_write(place + COUNTER, memory(place + COUNTER) + 1)
    if memory(place + WRITER) == ticket then
      frame = frame_now(place, now)
    end
  end

  local rise, fall = 1 - exp(-elapsed / RISE), FALL * elapsed
  local levels, is_changed = Ear.levels, false
  for band = 1, BANDS do
    local old = levels[band]
    local target = frame and max(Ear.SILENCE, memory(frame + band)) or Ear.SILENCE
    local new
    if target > old then
      new = old + (target - old) * rise
    else
      new = max(target, old - fall)
    end
    levels[band] = new
    is_changed = is_changed or math.abs(new - old) > LEAST_CHANGE
  end
  return is_changed
end

return Ear
