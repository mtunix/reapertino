-- Live Loops: the link to the effect that plays the cells of a track, effects/reapertino_live_loops.jsfx.
-- It finds the effect or adds it, hands sounds over, gives orders and tells what is heard now.
--
-- Both sides talk through memory that REAPER shares between scripts and effects (gmem). The numbers
-- of the places stand here and in the effect, always change both. Part of reapertino_live_engine.lua.
local r = reaper
local Link = {}

local MEMORY = "reapertino_live_loops"
local NAME, IDENT = "JS:ReaPertino/reapertino_live_loops.jsfx", "reapertino_live_loops"
local IN_FRONT = -1000 -- the place of a new effect: before all others

-- for all tracks
local CYCLE_ON, CYCLE_START, CYCLE_END = 0, 1, 2
local LAST_NUMBER, LAST_ID = 8, 9 -- only this file uses them
-- for each track. We write ...
local FIRST_TRACK, TRACK_SIZE, MOST_NUMBERS = 512, 512, 4000
local ORDER, ORDER_CELL, ORDER_BEAT = 0, 1, 2
local LOAD, LOAD_CELL, LOAD_BEATS, LOAD_PATH = 3, 4, 5, 128
local LONGEST_PATH = TRACK_SIZE - LOAD_PATH - 1
-- ... and the effect writes
local SEEN_BEAT, SEEN_ORDER, NOW_CELL, NEXT_CELL, NOW_ORIGIN = 16, 17, 18, 19, 20
local LOADED, LOAD_RESULT, ALIVE, LATE, RATE, BEAT_LENGTH = 21, 22, 23, 24, 25, 26
local TARGET = 27

local TRACK_AGAIN, TAKE_BACK = 0, -1 -- as cells of an order
local AT_ONCE = -1 -- as its beat

r.gmem_attach(MEMORY)

-- A number that nobody else has while REAPER runs, also not another panel or project
local function next_number(place, highest)
  local number = r.gmem_read(place) + 1
  if highest and number > highest then
    number = 1
  end
  r.gmem_write(place, number)
  return math.floor(number)
end

-- A new number for a sound: the effect keeps sounds under it
function Link.new_id()
  return next_number(LAST_ID)
end

-- ---------------- The effect on a track ----------------

function Link.find(track)
  for i = 0, r.TrackFX_GetCount(track) - 1 do
    local ok, ident = r.TrackFX_GetNamedConfigParm(track, i, "fx_ident")
    if ok and ident:find(IDENT, 1, true) then
      return i
    end
  end
end

-- Adds the effect when it is missing, in front of the others. false: it is not installed
function Link.add(track)
  if Link.find(track) then
    return true
  end
  local fx = r.TrackFX_AddByName(track, NAME, false, IN_FRONT)
  if fx < 0 then
    return false
  end
  r.TrackFX_SetOpen(track, fx, false)
  return true
end

function Link.remove(track)
  local fx = Link.find(track)
  if fx then
    r.TrackFX_Delete(track, fx)
  end
end

-- The line to the effect of a track, or nil when there is none. It is only good as long as the
-- effect stays the same: ask is_open()
function Link.open(track)
  local fx = Link.find(track)
  if not fx then
    return nil
  end
  -- others in front of it would work on the regions, which nobody hears while a cell plays
  if fx > 0 then
    r.TrackFX_CopyToTrack(track, fx, track, 0, true)
  end
  r.TrackFX_SetEnabled(track, 0, true)
  r.TrackFX_SetOffline(track, 0, false)

  local number = next_number(LAST_NUMBER, MOST_NUMBERS)
  local base = FIRST_TRACK + number * TRACK_SIZE
  for place = base, base + LOAD_PATH do
    r.gmem_write(place, 0)
  end
  r.gmem_write(base + SEEN_BEAT, -1)
  r.gmem_write(base + NEXT_CELL, -1)
  r.TrackFX_SetParam(track, 0, 0, number)

  local line = { track = track, fx = r.TrackFX_GetFXGUID(track, 0), number = number }
  local orders, loads = 0, 0

  local function read(place)
    return r.gmem_read(base + place)
  end

  function line.is_open()
    return r.ValidatePtr2(0, track, "MediaTrack*")
      and r.TrackFX_GetFXGUID(track, 0) == line.fx
      and math.floor(r.TrackFX_GetParam(track, 0, 0) + 0.5) == number
  end

  -- Lets the effect read a sound. Only one at a time: wait for loaded()
  function line.load(id, path, beats)
    if #path > LONGEST_PATH then
      return false
    end
    r.gmem_write(base + LOAD_CELL, id)
    r.gmem_write(base + LOAD_BEATS, beats)
    r.gmem_write(base + LOAD_PATH, #path)
    for i = 1, #path do
      r.gmem_write(base + LOAD_PATH + i, path:byte(i))
    end
    loads = loads + 1
    r.gmem_write(base + LOAD, loads)
    return true
  end

  -- nil: not yet. Then true, or false when the effect cannot read it
  function line.loaded()
    if read(LOADED) ~= loads then
      return nil
    end
    return read(LOAD_RESULT) == 1
  end

  local function order(cell, beat)
    r.gmem_write(base + ORDER_CELL, cell)
    r.gmem_write(base + ORDER_BEAT, beat)
    orders = orders + 1
    r.gmem_write(base + ORDER, orders)
  end

  -- The sound begins at this beat of the project
  function line.start(id, beat)
    order(id, beat)
  end

  -- Goes on in the same place of the round with another sound: the tempo has changed
  function line.swap(id)
    order(id, AT_ONCE)
  end

  -- The track itself is heard again from this beat on. nil: at once
  function line.stop(beat)
    order(TRACK_AGAIN, beat or AT_ONCE)
  end

  -- What waits for its beat does not happen
  function line.take_back()
    order(TAKE_BACK, AT_ONCE)
  end

  -- Has the effect got the last order?
  function line.has_order()
    return read(SEEN_ORDER) == orders
  end

  -- now: the id that is heard, 0 is the track itself. next: the id that waits, 0 as well, nil: none.
  -- target: the beat it waits for. origin: the beat where the first round began. beat: up to where the effect has calculated
  -- already, nil while nothing plays. rate: samples in a second. tempo: beats in a minute, with the
  -- play rate. alive: goes up all the time. late: orders that came after their beat
  function line.state()
    local beat, next_id, rate = read(SEEN_BEAT), read(NEXT_CELL), read(RATE)
    return {
      now = read(NOW_CELL),
      next = next_id >= 0 and next_id or nil,
      target = read(TARGET),
      origin = read(NOW_ORIGIN),
      beat = beat >= 0 and beat or nil,
      rate = rate,
      tempo = rate > 0 and read(BEAT_LENGTH) > 0 and rate * 60 / read(BEAT_LENGTH) or nil,
      alive = read(ALIVE),
      late = read(LATE),
    }
  end
  return line
end

-- ---------------- The project ----------------

-- The effect has to know the cycle area: at its end everything goes back with the project
function Link.set_cycle(is_on, first_beat, last_beat)
  r.gmem_write(CYCLE_START, first_beat)
  r.gmem_write(CYCLE_END, last_beat)
  r.gmem_write(CYCLE_ON, is_on and 1 or 0)
end

return Link
