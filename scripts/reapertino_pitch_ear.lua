-- The ear of Flex Pitch: hears a single voice (sung, spoken or played) and tells its pitch, how loud it
-- is, and which notes it has. It knows only sources (files), no regions, no window.
--
-- How it listens: every 5 ms it asks how like itself the sound is after a short time, the lag. A tone
-- is like itself after each of its periods, a hiss never. Each of these frames gives several candidates
-- for the pitch, and "nothing is sung here" is one of them. The best path through all of them decides:
-- a jump costs, and so does each change between sung and not sung. So a frame that is wrong by an
-- octave for itself is put right by those around it.
--
-- Then the notes: vibrato is taken out of the pitch first, and what is left is divided into steps,
-- where each new step has to be worth its price.
--
-- All that a frame depends on lies within a few seconds around it. So the ear can listen to a part of a
-- long file, in small steps, and comes to the same result as for the whole.
--
-- This file has the jobs. The parts are, in the order in which a sound goes through them:
--   reapertino_pitch_ear_units.lua    frames, decibels, semitones
--   reapertino_pitch_ear_memory.lua   what was heard before
--   reapertino_pitch_ear_sound.lua    brings the samples to a lower rate
--   reapertino_pitch_ear_frames.lua   one frame: which pitches can it have?
--   reapertino_pitch_ear_path.lua     the best path through the candidates of all frames
--   reapertino_pitch_ear_judge.lua    several voices? What hums, thuds or echoes?
--   reapertino_pitch_ear_vibrato.lua  the pitch without its vibrato, the centre of a note
--   reapertino_pitch_ear_notes.lua    where notes begin and end
-- How a source is opened and read says reapertino_ear_reader.lua.
local floor, max, min = math.floor, math.max, math.min
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Reader = dofile(HERE .. "reapertino_ear_reader.lua")
local E = {}

-- Each part is loaded once, and gets this function to load others
local loaded = {}
local function part(name)
  if not loaded[name] then
    loaded[name] = assert(loadfile(HERE .. "reapertino_pitch_ear_" .. name .. ".lua"))(part)
  end
  return loaded[name]
end
local units = part("units")
local memory = part("memory")
local sound = part("sound")
local path = part("path")
local judge = part("judge")
local vibrato = part("vibrato")
local notes = part("notes")

local FRAME, BLOCK = units.FRAME, units.BLOCK

-- seconds beside the wished part that are heard as well: a note may reach beyond it
local BESIDE = 1
local STEP = 0.008 -- seconds a step takes when nothing else is said
local PEAKS_PER_SECOND = 500 -- so closely is looked how loud a second is
-- so much is done when all is heard: the rest is the notes
local HEARD = 0.98

-- What was heard, see reapertino_pitch_ear_memory.lua
E.heard = memory.heard
E.forget = memory.forget

-- What a note is like, see reapertino_pitch_ear_vibrato.lua: (track, from, to)
E.measure = vibrato.measure

-- ---------------- Jobs ----------------
-- What the owner of a job can read:
--   done, progress   progress: 0 to 1
--   fault            why nothing can be heard, or nil
--   track            how the sound goes, frame by frame. It belongs to the ear, do not change it
--     t0, dt, n      time of the first frame, seconds from one to the next, how many
--     p, c, e, h     [1 to n]: pitch or false, how sure it is (0 to 1), how loud it is and how loud what
--                    is bright in it (dB)
--   notes            {s0, s1 = from and to, p = centre}, seconds in the source
--   poly             these are several notes at once, so there are no notes
--   forced           they would be, but somebody said that it is one voice
--   odd              how much speaks for several notes, 0 to 1
-- Only the ear uses:
--   reader           of the source, see reapertino_ear_reader.lua
--   from, to         the wished part, seconds
--   alone            somebody said that this is one voice
--   memory           what is remembered of this sound
--   first, last      blocks to be heard
--   next_block       the one that comes next
--   frames           how many the source has
--   listener         see sound.listener. Reader and listener have the large arrays and are only there
--                    while they are needed
local Job = {}
Job.__index = Job

-- hears all blocks that are not known yet, and finds the notes. rest(): called often, it comes back
-- when there is time again
local function listen(job, rest)
  local known = job.memory
  for block = job.first, job.last do
    if not known.blocks[block] then
      local from = block * BLOCK
      local to = min(job.frames, from + BLOCK)
      known.blocks[block] = path.hear(job.listener, job.frames, from, to, rest)
      known.count = known.count + to - from
    end
    job.next_block = block + 1
    rest()
  end

  local track, seen = path.track(known.blocks, job.first, job.last, rest)
  local is_refused, odd = judge.is_several(track, seen, rest)
  local is_poly = is_refused and not job.alone
  if not is_poly then
    judge.remove_hum(track, rest)
    if is_refused then
      judge.fold_echo(track, rest)
    end
    judge.remove_islands(track, seen, rest)
  end
  rest()
  local found = {}
  if not is_poly then
    found = judge.without_drums(track, seen, notes.find(track, rest), rest)
  end
  known.last = {
    first = job.first,
    last = job.last,
    is_refused = is_refused,
    alone = job.alone,
    track = track,
    notes = found,
    poly = is_poly,
    odd = odd,
  }
end

-- gives the job what is remembered as the last result of its sound
local function finish(job)
  local result = job.memory.last
  job.track, job.poly, job.odd = result.track, result.poly, result.odd
  job.forced = result.is_refused and not result.poly
  job.notes = {}
  for _, note in ipairs(result.notes) do
    if note.s1 > job.from and note.s0 < job.to then
      job.notes[#job.notes + 1] = { s0 = note.s0, s1 = note.s1, p = note.p }
    end
  end
  job.done, job.progress = true, 1
  memory.clean()
  job.reader, job.listener = nil, nil
end

-- there is nothing to hear
local function be_silent(job)
  job.done = true
  job.poly = false
  job.notes = {}
  job.track = { t0 = 0, dt = FRAME, n = 0, p = {}, c = {}, e = {}, h = {} }
end

local function fail(job, why)
  job.fault = why
  be_silent(job)
end

-- the blocks that must be heard for the wished part
local function find_blocks(job)
  local function block_at(time)
    return floor(time / FRAME / BLOCK)
  end
  job.first = max(0, block_at(job.from - BESIDE))
  job.last = max(0, min((job.frames - 1) // BLOCK, block_at(job.to + BESIDE)))
  job.first = min(job.first, job.last)
  job.next_block = job.first
end

-- was just this heard the last time?
local function is_known(job)
  local result = job.memory.last
  return result
    and result.first == job.first
    and result.last == job.last
    and (result.alone == job.alone or not result.is_refused)
end

-- source: a PCM_source. from, to: only this part of it (seconds), nil: all. The track then covers this
-- part and at least a second around it, the notes are those that touch it.
-- alone: somebody who knows says that this is one voice. What would be refused as several gets its
-- notes all the same, and job.forced is true. For all else nothing changes.
-- picked: a list of one or two channels, only these are heard, nil: all.
function E.job(source, from, to, alone, picked)
  local job = setmetatable({ progress = 0, done = false, alone = alone and true or false }, Job)
  local reader, fault = Reader.open(source, picked, PEAKS_PER_SECOND)
  if not reader then
    fail(job, fault)
    return job
  end
  if reader.width == 0 then
    be_silent(job)
    job.progress = 1
    return job
  end
  job.reader = reader
  job.frames = max(1, floor(reader.length / FRAME))
  job.memory = memory.of(reader.name)
  job.from, job.to = max(0, from or 0), min(reader.length, to or reader.length)
  find_blocks(job)
  if is_known(job) then
    finish(job)
    return job
  end
  job.listener = sound.listener(reader)
  path.prepare(job.listener)
  reader:begin(function(rest)
    listen(job, rest)
  end)
  return job
end

-- Goes on for so many seconds. True when it is done
function Job:step(seconds)
  if self.done then
    return true
  end
  -- these stay when an error comes out of the listening
  self.done, self.fault = true, Reader.FAILED
  local is_heard, fault = self.reader:step(seconds or STEP)
  self.fault = nil
  if fault then
    fail(self, fault)
  elseif is_heard then
    finish(self)
  else
    self.done = false
    self.progress = (self.next_block - self.first) / (self.last - self.first + 1) * HEARD
  end
  return self.done
end

return E
