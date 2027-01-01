-- Where the hits of audio regions are in the song. The ear of Flex (reapertino_flex_ear.lua) finds
-- them in the files; this translates them for regions with an offset, a speed, stretch markers or a
-- loop. Used by Replace or Double Drum Track and Convert to New Sampler Track.
--
--   local listener = Hits.listen(items)
--   while not listener:step(0.02) do ... end      -- about that many seconds of work each time
--   listener.hits[i]                              -- of items[i], in order: {{time, loud}, ..., fault}
--
--   time   seconds in the song
--   loud   dB, what the hit adds to the sound before it, with the volume of the region
--   fault  why the region could not be heard, a text. nil: it was heard, even when it has no hits
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local ear = dofile(HERE .. "reapertino_flex_ear.lua")
local maps
do
  local loaded = {}
  local function part(name)
    loaded[name] = loaded[name]
      or assert(loadfile(HERE .. "reapertino_flex_" .. name .. ".lua"))(part)
    return loaded[name]
  end
  maps = part("maps")
end

local Hits = {}

-- seconds: a region that was cut right on a hit begins a little behind it
local AT_START = 0.006
-- how sensitive the ear is, 0 to 100
local NORMAL_SENSE = 50

local Listener = {}
Listener.__index = Listener

-- A region can be deleted, or come back as another one with Undo, while the ear works
local function is_there(region)
  return region.take
    and r.ValidatePtr2(0, region.take, "MediaItem_Take*")
    and r.GetMediaItemTake_Source(region.take) == region.source
end

local function decibels(volume)
  return 20 * math.log(math.max(1e-9, math.abs(volume)), 10)
end

local function look_at(item)
  local take = r.GetActiveTake(item)
  if not take or r.TakeIsMIDI(take) then
    return nil
  end
  local length = r.GetMediaItemInfo_Value(item, "D_LENGTH")
  local rate = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local map = maps.read_take(take, length * rate)
  local source = r.GetMediaItemTake_Source(take)
  local offset = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS")
  local loops = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") > 0 and #map == 0
  local volume = r.GetMediaItemInfo_Value(item, "D_VOL")
    * r.GetMediaItemTakeInfo_Value(take, "D_VOL")
  local channels = maps.channels_of(take)
  local from = maps.source_at(map, offset, 0)
  local to = maps.source_at(map, offset, length * rate)
  return {
    start = r.GetMediaItemInfo_Value(item, "D_POSITION"),
    length = length,
    rate = rate,
    map = map,
    offset = offset,
    loops = loops,
    take = take,
    source = source,
    source_length = r.GetMediaSourceLength(source),
    volume = decibels(volume),
    channels = channels,
    job = loops and ear.job(source, nil, nil, channels) or ear.job(source, from, to, channels),
  }
end

local PEAK_RATE = 1000 -- peaks per second
local AFTER, BEFORE = 30, 10 -- how many are looked at behind a hit and in front of it
local GAP = 0.002 -- seconds: a hit may begin a little earlier than the ear says
local MOST_CHANNELS = 128
local peaks = r.new_array(AFTER * MOST_CHANNELS * 2)

local function highest_peak(region, time, count)
  local channels = math.min(MOST_CHANNELS, r.GetMediaSourceNumChannels(region.source))
  peaks.clear()
  r.PCM_Source_GetPeaks(region.source, PEAK_RATE, time, channels, count, 0, peaks)
  local highest = 0
  local function look_at_channel(channel)
    for i = channel, count * channels * 2, channels do
      highest = math.max(highest, math.abs(peaks[i]))
    end
  end
  if region.channels then
    for _, channel in ipairs(region.channels) do
      if channel <= channels then
        look_at_channel(channel)
      end
    end
  else
    for channel = 1, channels do
      look_at_channel(channel)
    end
  end
  return highest
end

-- How loud a hit is by itself, in dB: what it adds to the sound before it. A soft hit of another
-- drum while a loud one still rings would count as loud otherwise
local function loudness_of(region, time)
  local after = highest_peak(region, time, AFTER)
  local start = time - GAP - BEFORE / PEAK_RATE
  local before = start > 0 and highest_peak(region, start, BEFORE) or 0
  return decibels(math.max(0, after - before))
end

local function in_the_song(region)
  local found = {}
  local function add(source_time, hit)
    local place = maps.place_of(region.map, region.offset, source_time)
    local time = place / region.rate
    if time > -AT_START and time < region.length - AT_START then
      found[#found + 1] = {
        time = region.start + math.max(0, time),
        loud = hit.loud + region.volume,
      }
    end
  end
  local first, last = 0, 0
  if region.loops and region.source_length > 0 then
    first = math.floor(region.offset / region.source_length)
    last = math.floor((region.offset + region.length * region.rate) / region.source_length)
  end
  local hits = ear.pick(region.job.hits, NORMAL_SENSE)
  for _, hit in ipairs(hits) do
    hit.loud = hit.loud or loudness_of(region, hit.s)
  end
  for round = first, last do
    for _, hit in ipairs(hits) do
      add(hit.s + round * region.source_length, hit)
    end
  end
  table.sort(found, function(a, b)
    return a.time < b.time
  end)
  return found
end

-- true when everything was heard. A file that is missing has no hits but a fault, a region that is gone
-- has neither
function Listener:step(seconds)
  local stop = r.time_precise() + seconds
  for i, region in ipairs(self.regions) do
    if not self.hits[i] then
      local rest = stop - r.time_precise()
      local can_be_heard = region.job and is_there(region)
      if rest <= 0 or can_be_heard and not region.job:step(rest) then
        return false
      end
      self.hits[i] = can_be_heard and in_the_song(region) or {}
      self.hits[i].fault = can_be_heard and region.job.fault or nil
    end
  end
  self.done = true
  return true
end

-- how many regions could not be heard, and why the first of them
function Listener:not_heard()
  local count, why = 0, nil
  for _, hits in pairs(self.hits) do
    if hits.fault then
      count, why = count + 1, why or hits.fault
    end
  end
  return count, why
end

-- 0 to 1
function Listener:progress()
  local sum = 0
  for i, region in ipairs(self.regions) do
    sum = sum + (self.hits[i] and 1 or region.job and region.job.progress or 0)
  end
  return #self.regions > 0 and sum / #self.regions or 1
end

function Hits.listen(items)
  local regions = {}
  for i, item in ipairs(items) do
    regions[i] = look_at(item) or {}
  end
  return setmetatable({ regions = regions, hits = {}, done = false }, Listener)
end

-- The columns of a picture in pieces that run evenly through the source: they end at the stretch
-- markers and where a loop begins again. -> {{first column, columns, from, to in the source}, ...}
local function even_pieces(region, from, to, count)
  local per_column = (to - from) / count
  local cuts = { 0, count }
  local function cut_at(time)
    local column = math.floor((time - from) / per_column + 0.5)
    if column > 0 and column < count then
      cuts[#cuts + 1] = column
    end
  end
  for i, marker in ipairs(region.map) do
    local PLACE, SLOPE = 1, 3
    local time = region.start + marker[PLACE] / region.rate
    cut_at(time)
    local next_marker = region.map[i + 1]
    if next_marker and marker[SLOPE] ~= 0 then
      -- bent: in short pieces it is nearly even
      local stop, step = region.start + next_marker[PLACE] / region.rate, 8 * per_column
      for between = math.max(time, from) + step, math.min(stop, to), step do
        cut_at(between)
      end
    end
  end
  local length = region.source_length
  local is_round = region.loops and length > 0
  if is_round then
    for round = 1, math.floor((region.offset + region.length * region.rate) / length) do
      cut_at(region.start + (round * length - region.offset) / region.rate)
    end
  end
  table.sort(cuts)

  local function source_at(column)
    local time = from + column * per_column
    return maps.source_at(region.map, region.offset, (time - region.start) * region.rate)
  end
  local pieces = {}
  for i = 1, #cuts - 1 do
    local first, last = cuts[i], cuts[i + 1]
    if last > first then
      local source_from, source_to = source_at(first), source_at(last)
      if is_round then
        local shift = math.floor((source_from + source_to) / 2 / length) * length
        source_from, source_to = source_from - shift, source_to - shift
      end
      pieces[#pieces + 1] =
        { first = first, count = last - first, from = source_from, to = source_to }
    end
  end
  return pieces
end

-- the picture of a region between two times of the song, as `count` columns: maxima and minima, and
-- false while REAPER still builds the peaks. region: listener.regions[i]
function Hits.wave(region, from, to, count)
  if not is_there(region) then
    return {}, {}, true
  end
  local key = ("%.9f %.9f %d"):format(from, to, count)
  local picture = region.picture
  if picture and picture.key == key then
    return picture.highs, picture.lows, true
  end
  local highs, lows, is_final = {}, {}, true
  for _, piece in ipairs(even_pieces(region, from, to, count)) do
    local up, down, is_ready =
      ear.wave(region.source, piece.from, piece.to, piece.count, region.channels)
    for i = 1, piece.count do
      highs[piece.first + i], lows[piece.first + i] = up[i], down[i]
    end
    is_final = is_final and is_ready
  end
  if is_final then
    region.picture = { key = key, highs = highs, lows = lows }
  end
  return highs, lows, is_final
end

return Hits
