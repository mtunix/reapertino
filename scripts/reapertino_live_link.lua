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
local RENDERS, START_COUNT, HEARTBEAT = 3, 4, 5
local LAST_ID = 9
local STARTS = 16 -- up to FIRST_TRACK
-- for each track. We write ...
local FIRST_TRACK, TRACK_SIZE = 512, 512
local ORDER, ORDER_CELL, ORDER_BEAT = 0, 1, 2
local LOAD, LOAD_CELL, LOAD_BEATS, LOAD_PATH = 3, 4, 5, 128
local LONGEST_PATH = TRACK_SIZE - LOAD_PATH - 1
-- ... and the effect writes
local SEEN_BEAT, SEEN_ORDER, NOW_CELL, NEXT_CELL, NOW_ORIGIN = 16, 17, 18, 19, 20
local LOADED, LOAD_RESULT, ALIVE, LATE, RATE, QUARTER_LENGTH = 21, 22, 23, 24, 25, 26
local TARGET = 27

local TRACK_AGAIN, TAKE_BACK = 0, -1 -- as cells of an order
local AT_ONCE = -1 -- as its beat

local SHOWS_NUMBER_AFTER = 0.2 -- seconds

r.gmem_attach(MEMORY)

-- A new number for a sound: the effect keeps sounds under it. Nobody else has it while REAPER runs,
-- also not another panel
function Link.new_id()
  local id = r.gmem_read(LAST_ID) + 1
  r.gmem_write(LAST_ID, id)
  return math.floor(id)
end

-- ---------------- Beats ----------------
-- Here and in all other scripts a beat is a quarter note. Effects count the beats of the time
-- signature from the beginning of the project: eighths in 6/8.

-- where another lower number of the time signature begins: {beat, effect_beat, meter}
local meters

-- Reads the time signatures of the project. Call it once in each round
function Link.read_meters()
  local _, meter = r.TimeMap_GetTimeSigAtTime(0, 0)
  local last = { beat = 0, effect_beat = 0, meter = meter }
  meters = { last }
  for i = 0, r.CountTempoTimeSigMarkers(0) - 1 do
    local _, time, _, _, _, _, new_meter = r.GetTempoTimeSigMarker(0, i)
    if new_meter > 0 and new_meter ~= last.meter then
      local beat = r.TimeMap2_timeToQN(0, time)
      local effect_beat = last.effect_beat + (beat - last.beat) * last.meter / 4
      last = { beat = beat, effect_beat = effect_beat, meter = new_meter }
      meters[#meters + 1] = last
    end
  end
end

local function convert(value, from, to, factor)
  if not meters then
    Link.read_meters()
  end
  local part = meters[1]
  for _, other in ipairs(meters) do
    if other[from] <= value + 1e-9 then
      part = other
    end
  end
  return part[to] + (value - part[from]) * factor(part)
end

local function to_effect(beat)
  return convert(beat, "beat", "effect_beat", function(part)
    return part.meter / 4
  end)
end

local function from_effect(beat)
  return convert(beat, "effect_beat", "beat", function(part)
    return 4 / part.meter
  end)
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

-- The line to the effect of a track, or nil when there is none. Each effect has a number, which its
-- only parameter shows. The line is good as long as the effect stays the same: ask is_open()
function Link.open(track)
  local fx = Link.find(track)
  if not fx then
    return nil
  end
  -- others in front of it would work on the regions, which nobody hears while a cell plays
  if fx > 0 then
    r.TrackFX_CopyToTrack(track, fx, track, 0, true)
  end
  -- each of them is an undo step in REAPER, also when nothing changes
  if not r.TrackFX_GetEnabled(track, 0) then
    r.TrackFX_SetEnabled(track, 0, true)
  end
  if r.TrackFX_GetOffline(track, 0) then
    r.TrackFX_SetOffline(track, 0, false)
  end

  local line = { track = track, fx = r.TrackFX_GetFXGUID(track, 0) }
  local place = 0 -- of the effect: the user may put others in front of it
  local since = r.time_precise()
  -- known when the effect has shown its number; the counters go on where an earlier panel ended
  local number, base, orders, loads

  local function read(place)
    return base and r.gmem_read(base + place) or 0
  end

  local function shown_number()
    return math.floor(r.TrackFX_GetParam(track, place, 0) + 0.5)
  end

  local function is_there()
    if not r.ValidatePtr2(0, track, "MediaTrack*") then
      return false
    end
    if r.TrackFX_GetFXGUID(track, place) == line.fx then
      return true
    end
    for i = 0, r.TrackFX_GetCount(track) - 1 do
      if r.TrackFX_GetFXGUID(track, i) == line.fx then
        place = i
        return true
      end
    end
    return false
  end

  -- Is it the same effect still? Call this in each round: a new effect needs a moment until it shows
  -- its number, and a copied one shows that of the other one until then
  function line.is_open()
    if not is_there() then
      return false
    end
    if not number then
      if shown_number() > 0 and r.time_precise() - since > SHOWS_NUMBER_AFTER then
        number = shown_number()
        base = FIRST_TRACK + number * TRACK_SIZE
        orders, loads = read(ORDER), read(LOAD)
      end
      return true
    end
    return shown_number() == number
  end

  -- Lets the effect read a sound. Only one at a time: wait for loaded()
  function line.load(id, path, beats)
    if #path > LONGEST_PATH then
      return false
    end
    -- only called when loaded() has answered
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
    if not number or read(LOADED) ~= loads then
      return nil
    end
    return read(LOAD_RESULT) == 1
  end

  local function order(cell, beat)
    if not number then
      return
    end
    r.gmem_write(base + ORDER_CELL, cell)
    r.gmem_write(base + ORDER_BEAT, beat)
    orders = orders + 1
    r.gmem_write(base + ORDER, orders)
  end

  -- The sound begins at this beat of the project
  function line.start(id, beat)
    order(id, to_effect(beat))
  end

  -- Goes on in the same place of the round with another sound: the tempo has changed
  function line.swap(id)
    order(id, AT_ONCE)
  end

  -- The track itself is heard again from this beat on. nil: at once
  function line.stop(beat)
    order(TRACK_AGAIN, beat and to_effect(beat) or AT_ONCE)
  end

  -- What waits for its beat does not happen
  function line.take_back()
    order(TAKE_BACK, AT_ONCE)
  end

  -- Has the effect got the last order?
  function line.has_order()
    return not number or read(SEEN_ORDER) == orders
  end

  -- now: the id that is heard, 0 is the track itself. next: the id that waits, 0 as well, nil: none.
  -- target: the beat it waits for. origin: the beat where the first round began. beat: up to where the effect has calculated
  -- already, nil while nothing plays. rate: samples in a second. tempo: beats in a minute, with the
  -- play rate. alive: goes up all the time. late: orders that came after their beat
  function line.state()
    if not number then
      return { now = 0, target = 0, origin = 0, rate = 0, alive = 0, late = 0 }
    end
    local beat, next_id, rate = read(SEEN_BEAT), read(NEXT_CELL), read(RATE)
    return {
      now = read(NOW_CELL),
      next = next_id >= 0 and next_id or nil,
      target = from_effect(read(TARGET)),
      origin = from_effect(read(NOW_ORIGIN)),
      beat = beat >= 0 and from_effect(beat) or nil,
      rate = rate,
      tempo = rate > 0 and read(QUARTER_LENGTH) > 0 and rate * 60 / read(QUARTER_LENGTH) or nil,
      alive = read(ALIVE),
      late = read(LATE),
    }
  end
  return line
end

-- ---------------- The project ----------------

-- The effect has to know the cycle area: at its end everything goes back with the project
-- Runs fn, which bounces or freezes: the cells are not heard in it. For other scripts too
function Link.without_cells(fn)
  r.gmem_write(RENDERS, 1)
  local ok, problem = xpcall(fn, debug.traceback)
  r.gmem_write(RENDERS, 0)
  if not ok then
    error(problem, 0)
  end
end

-- Tells the effects in each round that REAPER really plays, and the beats where a bounce would begin
-- (nil: anywhere). They see no other difference between a bounce and a moved playhead
function Link.beat_heart(render_starts)
  for i, beat in ipairs(render_starts or {}) do
    r.gmem_write(STARTS + i - 1, to_effect(beat))
  end
  r.gmem_write(START_COUNT, render_starts and #render_starts or -1)
  r.gmem_write(HEARTBEAT, r.gmem_read(HEARTBEAT) + 1)
end

function Link.set_cycle(is_on, first_beat, last_beat)
  r.gmem_write(CYCLE_START, to_effect(first_beat))
  r.gmem_write(CYCLE_END, to_effect(last_beat))
  r.gmem_write(CYCLE_ON, is_on and 1 or 0)
end

return Link
