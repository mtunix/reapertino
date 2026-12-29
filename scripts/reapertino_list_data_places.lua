-- Places in the project as the list editors write them: bar, beat, division and tick, or hours to
-- frames, and the names of notes. A part of reapertino_list_data.lua.
--
-- A place is a number of quarter notes from the start of the project (q). Shown it is {bar, beat,
-- division (1/16), tick (240 to a division)}, as in Logic. A beat is the lower number of the time
-- signature, so a bar of 7/8 has seven beats of two divisions.
local r = reaper
local floor, max, min = math.floor, math.max, math.min
local Places = {}

local TICKS_PER_QUARTER = 960
local TICKS_PER_DIVISION = 240
local QUARTERS_PER_DIVISION = 0.25
-- Logic divides a frame into 80 parts
local SUBFRAMES = 80
-- format 5 of format_timestr_pos and parse_timestr_pos: hours:minutes:seconds:frames
local TIME_AS_FRAMES = 5

local function round(value)
  return floor(value + 0.5)
end

local function config(name)
  return tonumber((select(2, r.get_config_var_string(name)))) or 0
end

local function frame_rate()
  local rate = r.TimeMap_curFrameRate(0)
  if rate > 0 then
    return rate
  end
  return 30
end

-- ---------------- Quarter notes and seconds ----------------

function Places.qn(time)
  return r.TimeMap2_timeToQN(0, time)
end

function Places.time(q)
  return r.TimeMap2_QNToTime(0, q)
end

-- ---------------- Bars and beats ----------------

-- The number that REAPER shows for the first bar of the project.
local function first_bar_number()
  return floor(config("projmeasoffs")) + 1
end

-- A bar by its number, counted from 0: start, end, length of a beat, upper and lower number of the
-- time signature.
function Places.bar_info(bar)
  local _, start, finish, numerator, denominator = r.TimeMap_GetMeasureInfo(0, bar)
  return start, finish, 4 / denominator, floor(numerator), floor(denominator)
end
local bar_info = Places.bar_info

-- The bar of a place: its number, counted from 0, then the same as bar_info.
function Places.bar_of(q)
  local bar
  if q < 0 then
    local start, finish = bar_info(0)
    bar = floor(q / (finish - start) + 1e-9)
  else
    bar = floor(r.TimeMap_QNToMeasures(0, q + 1e-7)) - 1
  end
  return bar, bar_info(bar)
end
local bar_of = Places.bar_of

-- Ticks as whole beats, divisions and ticks.
local function split_ticks(ticks, ticks_per_beat)
  local rest = ticks % ticks_per_beat
  return ticks // ticks_per_beat, rest // TICKS_PER_DIVISION, rest % TICKS_PER_DIVISION
end

-- The size of each part in quarter notes.
local function part_sizes(bar_length, beat_length)
  return { bar_length, beat_length, QUARTERS_PER_DIVISION, 1 / TICKS_PER_QUARTER }
end

-- {bar, beat, division, tick} of a place, and the size of each part in quarter notes.
function Places.place(q)
  local bar, start, finish, beat = bar_of(q)
  local ticks = round((q - start) * TICKS_PER_QUARTER)
  -- less than half a tick before the bar line: it is the next bar
  if ticks >= round((finish - start) * TICKS_PER_QUARTER) then
    bar = bar + 1
    start, finish, beat = bar_info(bar)
    ticks = 0
  end
  local beats, divisions, rest = split_ticks(ticks, round(beat * TICKS_PER_QUARTER))
  return { bar + first_bar_number(), beats + 1, divisions + 1, rest + 1 },
    part_sizes(finish - start, beat)
end

-- The way back. Parts that are left out are the first ones.
function Places.from_place(parts)
  local start, _, beat = bar_info(floor(parts[1]) - first_bar_number())
  return start
    + max(0, (parts[2] or 1) - 1) * beat
    + max(0, (parts[3] or 1) - 1) * QUARTERS_PER_DIVISION
    + max(0, (parts[4] or 1) - 1) / TICKS_PER_QUARTER
end

-- A length in the same parts, each counted from 0. Bars and beats are those of the place where it
-- begins.
function Places.length(q, end_q)
  local _, start, finish, beat = bar_of(q)
  local ticks_per_bar = round((finish - start) * TICKS_PER_QUARTER)
  local ticks = round((end_q - q) * TICKS_PER_QUARTER)
  local bars = ticks // ticks_per_bar
  local beats, divisions, rest =
    split_ticks(ticks - bars * ticks_per_bar, round(beat * TICKS_PER_QUARTER))
  return { bars, beats, divisions, rest }, part_sizes(finish - start, beat)
end

function Places.from_length(q, parts)
  local _, start, finish, beat = bar_of(q)
  return (parts[1] or 0) * (finish - start)
    + (parts[2] or 0) * beat
    + (parts[3] or 0) * QUARTERS_PER_DIVISION
    + (parts[4] or 0) / TICKS_PER_QUARTER
end

-- Typed numbers: "3 2 1 1", "3.2.2.2", "3, 2". nil when there are none.
function Places.numbers(text)
  local numbers = {}
  for number in text:gmatch("%-?%d+") do
    numbers[#numbers + 1] = tonumber(number)
  end
  if #numbers > 0 and #numbers < 5 and not text:find("[^%d%s.,;:%-]") then
    return numbers
  end
end

-- The place that is so many bars, beats, divisions or ticks (part 1 to 4) further. A bar further is
-- the same place in another bar, however long the bars between are.
function Places.step(q, part, count)
  if part > 1 then
    local _, sizes = Places.place(q)
    return q + count * sizes[part]
  end
  local bar, start = bar_of(q)
  return bar_info(bar + count) + q - start
end

-- ---------------- Hours to frames ----------------

-- A place counts from the start time of the project (1:00:00 for a film), a length from 0.
local function project_start_time()
  return config("projtimeoffs")
end

-- A time as Logic shows it: {hours, minutes, seconds, frames, 80ths of a frame}.
function Places.clock(time, is_length)
  if is_length then
    time = time - project_start_time()
  end
  local text = r.format_timestr_pos(time + 1e-7, "", TIME_AS_FRAMES)
  local start_of_frame = r.parse_timestr_pos(text, TIME_AS_FRAMES)
  local sign, hours, minutes, seconds, frames = text:match("^(%-?)(%d+)[:;](%d+)[:;](%d+)[:;](%d+)")
  if not hours then
    return { 0, 0, 0, 0, 0 }
  end
  local subframes = floor((time + 1e-7 - start_of_frame) * frame_rate() * SUBFRAMES)
  return {
    tonumber(sign .. hours),
    tonumber(minutes),
    tonumber(seconds),
    tonumber(frames),
    max(0, min(SUBFRAMES - 1, subframes)),
  }
end

-- A typed time in seconds, nil when it is none. "1:05" are minutes and seconds, "0:1:5:12" hours to
-- frames.
function Places.from_clock(text, is_length)
  local numbers = {}
  for number in text:gmatch("[%d.]+") do
    numbers[#numbers + 1] = tonumber(number)
  end
  if #numbers == 0 or #numbers > 5 or text:find("[^%d%s.,:;]") then
    return
  end
  if #numbers <= 3 then
    local seconds = 0
    for _, number in ipairs(numbers) do
      seconds = seconds * 60 + number
    end
    if is_length then
      return seconds
    end
    return seconds - project_start_time()
  end
  local to_the_frame = ("%d:%02d:%02d:%02d"):format(
    numbers[1] // 1,
    numbers[2] // 1,
    numbers[3] // 1,
    numbers[4] // 1
  )
  local time = r.parse_timestr_pos(to_the_frame, TIME_AS_FRAMES)
  if is_length then
    time = time + project_start_time()
  end
  return time + (numbers[5] or 0) / SUBFRAMES / frame_rate()
end

-- ---------------- Names of notes ----------------

local NOTE_NAMES = { "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B" }
local NOTE_OF_LETTER = { C = 0, D = 2, E = 4, F = 5, G = 7, A = 9, B = 11 }

-- Middle C (60) is C3, as ReaPertino sets it with REAPER's octave offset.
local function octave_shift()
  return floor(config("midioctoffs")) - 2
end

function Places.note_name(note)
  return NOTE_NAMES[note % 12 + 1] .. (note // 12 + octave_shift())
end

-- "C#3", "db2" or a number. nil when it is no note.
function Places.note_number(text)
  if text:match("^%s*%d+%s*$") then
    return tonumber(text)
  end
  local letter, accidental, octave = text:upper():match("^%s*([A-G])([#B]?)%s*(%-?%d+)%s*$")
  if not letter then
    return
  end
  local note = NOTE_OF_LETTER[letter] + (tonumber(octave) - octave_shift()) * 12
  if accidental == "#" then
    note = note + 1
  elseif accidental == "B" then
    note = note - 1
  end
  if note >= 0 and note < 128 then
    return note
  end
end

return Places
