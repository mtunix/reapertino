-- Live Loops: which cells play. Starts and stops cells in time with the project, without a window,
-- so that it can be tested alone (tests/test_live.py). The window is reapertino_panel_live.lua.
--
-- Its parts:
--   reapertino_live_grid.lua    the cells in the project, and what becomes a cell
--   reapertino_live_sound.lua   makes the sound of a cell ready: tempo, pitch, length
--   reapertino_live_link.lua    talks to the effect that plays it, effects/reapertino_live_loops.jsfx
--
-- A start goes through these steps, a piece in each round of Engine.step:
--   1. the sound is made, when there is none for this tempo yet
--   2. the effect of the track reads it
--   3. when all cells that were started together have come so far, they get the same beat
-- After that the effect does everything alone, to the sample. What is started together, begins
-- together, or it waits together.
--
-- REAPER works ahead: what an effect calculates now is heard a moment later. So the beat has to lie
-- behind everything that is calculated already, and the effects tell how far they are.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
dofile(HERE .. "reapertino_compat.lua")
local Grid = dofile(HERE .. "reapertino_live_grid.lua")
local Sound = dofile(HERE .. "reapertino_live_sound.lua")
local Link = dofile(HERE .. "reapertino_live_link.lua")
local max, min, abs = math.max, math.min, math.abs

local Engine = {
  grid = Grid,
  link = Link,
  -- where cells begin, see QUANTIZE
  quantize = "1 Bar",
  NO_EFFECT = "The effect that plays the cells is missing. Install ReaPertino again.",
  PLUGINS_OFF = "The plug-ins of this track are switched off, and with them its cells.",
  -- what went wrong last, for the window. It takes it away
  problem = nil,
}

-- Quantize Start: bars, or nil for each beat
Engine.QUANTIZE = {
  { name = "1 Beat" },
  { name = "1 Bar", bars = 1 },
  { name = "2 Bars", bars = 2 },
  { name = "4 Bars", bars = 4 },
}

local PLAYING, PAUSED = 1, 2 -- bits of GetPlayState
local ACTION_REPEAT = 1068
local BEING_RENDERED = 0x40000000 -- for EnumProjects
local RENDER_CUSTOM, RENDER_PROJECT, RENDER_TIME_SELECTION = 0, 1, 2 -- RENDER_BOUNDSFLAG

-- seconds between now and the first beat that can still be reached
local ORDER_TIME = 0.06
-- the tempo has to stay for so long before all sounds are made again
local TEMPO_RESTS = 0.4
-- seconds until an effect should have answered
local ANSWER_TIME = 3
-- REAPER can be set to run no effects while it stands still, then nobody answers
local ANSWER_TIME_STOPPED = 0.5
-- seconds without a sign of life until an effect counts as standing still. REAPER asks the effects of
-- a muted track for nothing, and what they told last is old then
local STILL_TIME = 0.5
-- made sounds that are kept, in values of 4 bytes: about 250 MB
local MOST_KEPT = 64000000
local NEARLY = 0.0001 -- beats
-- seconds that taking away the effect of a cell may wait for its end
local LONGEST_FADE = 0.5
local MOST_REGIONS = 200 -- whose places the effects are told
-- seconds for new sounds in one round, then the window has its turn
local WORK_TIME = 0.02
-- seconds until a sound that is half made and that nobody asks for any more is given up
local JOB_KEPT = 5

local project -- the one that the lines belong to
-- For each track that has played a cell: {track, line, wish, playing, scene_of, sound_of}
--   wish      what was asked for and is not heard yet: {scene, cell, group, sound, stage}, scene nil: stop
--   scene_of  id of a sound -> its scene
--   sound_of  id of a sound -> the sound
--   failed    the cell that was put in the place of the one that plays, asked for once
--   alive, alive_since  the last sign of life of its effect, and when it came
--   ended_at  its sign of life when the project was stopped: until the next one the effect does not know
--   seen      what doing() has answered in this round
--   misfit    {sound, tempo}: this sound cannot be made for this tempo
local voices = {}
-- What was asked for together: {wishes, target = the beat, once it is known}
local groups = {}
-- Made sounds: key -> {path, beats, frames, used, of_scene}
--   of_scene  scene -> the same with an id. The same loop in two scenes is one file, but the effect has
--             to tell which of them plays
local sounds, use_count = {}, 0
-- Sounds that are being made: key -> {job, asked = the last time somebody asked for it}, see Sound.begin
local jobs = {}
local is_starting -- the time when REAPER was told to play, until it does
local last_tempo, tempo_since
local was_stopped = true
local playing_since -- a time, nil while REAPER does not play

-- ---------------- The project ----------------

local function is_playing()
  return r.GetPlayState() & PLAYING ~= 0
end

local function is_stopped()
  return r.GetPlayState() == 0
end

-- Quarter notes in a minute at a beat, as they are heard: with the play rate
local function tempo_at(beat)
  local time = r.TimeMap2_QNToTime(0, beat)
  local quarters = r.TimeMap2_timeToQN(0, time + 0.01) - r.TimeMap2_timeToQN(0, time)
  return quarters * 6000 * r.Master_GetPlayRate(0)
end

-- Does REAPER ask the effect for sound?
local function runs(voice)
  return r.time_precise() - voice.alive_since < STILL_TIME
end

local function watch_life()
  for _, voice in pairs(voices) do
    local alive = voice.line.state().alive
    if alive ~= voice.alive then
      voice.alive, voice.alive_since = alive, r.time_precise()
    end
  end
end

local function sample_rate()
  for _, voice in pairs(voices) do
    local rate = voice.line.state().rate
    if rate > 0 then
      return rate
    end
  end
  local ok, rate = r.GetAudioDeviceInfo("SRATE", "")
  return ok and tonumber(rate) or 48000
end

-- Up to where the effects have calculated, nil when none is running
local function calculated_beat()
  local beat
  for _, voice in pairs(voices) do
    local seen = runs(voice) and voice.line.state().beat
    beat = seen and max(beat or 0, seen) or beat
  end
  return beat
end

-- What is heard now, or where it would begin
local function current_beat()
  if is_stopped() then
    return r.TimeMap2_timeToQN(0, r.GetCursorPosition())
  end
  local beat, calculated = r.TimeMap2_timeToQN(0, r.GetPlayPosition()), calculated_beat()
  -- For a moment after the start REAPER still tells the place of a clock that ran before
  local has_just_begun = not playing_since or r.time_precise() - playing_since < 0.5
  if has_just_begun and calculated and beat > calculated + 1 then
    return calculated
  end
  return beat
end

-- The first line of the quantize grid that is not before this beat
local function line_after(beat)
  local bars
  for _, choice in ipairs(Engine.QUANTIZE) do
    if choice.name == Engine.quantize then
      bars = choice.bars
    end
  end
  local measure, first, last = r.TimeMap_QNToMeasures(0, beat + NEARLY)
  if not bars then
    return min(last, first + math.ceil(beat - first - NEARLY))
  end
  if beat <= first + NEARLY and (measure - 1) % bars == 0 then
    return first
  end
  -- the bars are counted from the beginning of the project
  repeat
    measure, first, last = r.TimeMap_QNToMeasures(0, last + NEARLY)
  until (measure - 1) % bars == 0
  return first
end

-- The cycle area in beats, or nil while Cycle mode is off
local function cycle()
  if r.GetToggleCommandState(ACTION_REPEAT) ~= 1 then
    return nil
  end
  local first, last = r.GetSet_LoopTimeRange2(0, false, true, 0, 0, false)
  if last - first < 0.01 then
    return nil
  end
  return r.TimeMap2_timeToQN(0, first), r.TimeMap2_timeToQN(0, last)
end

-- Runs fn without an undo step: what belongs to playing is nothing to take back
local function without_undo(fn)
  if reapertino_compat.view then
    local answer
    reapertino_compat.view(function()
      answer = fn()
    end)
    return answer
  end
  r.Undo_BeginBlock2(0)
  local ok, result = xpcall(fn, debug.traceback)
  r.Undo_EndBlock2(0, "", 8)
  if not ok then
    error(result, 0)
  end
  return result
end

-- ---------------- Sounds ----------------

local function forget_old_sounds()
  local all, total = {}, 0
  for key, sound in pairs(sounds) do
    all[#all + 1], total = key, total + sound.frames * 2
  end
  table.sort(all, function(a, b)
    return sounds[a].used < sounds[b].used
  end)
  for _, key in ipairs(all) do
    if total <= MOST_KEPT then
      break
    end
    total = total - sounds[key].frames * 2
    os.remove(sounds[key].path)
    sounds[key] = nil
  end
end

-- Two cells with the same text sound the same
local function describe(cell)
  return table.concat({
    cell.path,
    cell.start,
    cell.sound,
    cell.length,
    cell.speed,
    cell.beats,
    cell.semitones,
    cell.gain,
  }, "\n")
end

-- Goes on with making a sound until this time. Returns its path, false and why, or nil: not ready yet
local function make_sound(key, cell, tempo, rate, work_ends)
  local entry = jobs[key]
  if not entry then
    local job, why = Sound.begin(cell, tempo, rate)
    if not job then
      return false, why
    end
    entry = { job = job }
    jobs[key] = entry
  end
  entry.asked = r.time_precise()
  local path, why = entry.job.step(work_ends)
  if path ~= nil then
    jobs[key] = nil
  end
  return path, why
end

local function give_up_jobs(seconds)
  for key, entry in pairs(jobs) do
    if r.time_precise() - entry.asked >= seconds then
      entry.job.cancel()
      jobs[key] = nil
    end
  end
end

-- The sound of a cell at this tempo. False and why when it cannot be made, nil: it is not ready yet, ask
-- again in the next round. work_ends: the time when the window has its turn
local function sound_for(cell, scene, tempo, work_ends)
  local rate = sample_rate()
  local key = ("%s\n%.6f\n%d"):format(describe(cell), tempo, rate)
  use_count = use_count + 1
  -- another REAPER with this panel empties the folder too
  if sounds[key] and not r.file_exists(sounds[key].path) then
    sounds[key] = nil
  end
  if not sounds[key] then
    local path, why = make_sound(key, cell, tempo, rate, work_ends)
    if not path then
      return path, why
    end
    sounds[key] = {
      of_scene = {},
      path = path,
      beats = cell.beats,
      frames = Sound.frames(cell.beats, tempo, rate),
      cell = cell,
      tempo = tempo,
    }
    sounds[key].used = use_count
    forget_old_sounds()
  end
  local sound = sounds[key]
  sound.used = use_count
  if not sound.of_scene[scene] then
    sound.of_scene[scene] = setmetatable({ id = Link.new_id() }, { __index = sound })
  end
  return sound.of_scene[scene]
end

-- ---------------- Tracks ----------------

-- The voice of a track. nil and why when it cannot have one
local function voice_of(track)
  local guid = r.GetTrackGUID(track)
  local voice = voices[guid]
  if voice and voice.line.is_open() then
    return voice
  end
  local why = Grid.why_not(track)
  if why then
    return nil, why
  end
  local line = without_undo(function()
    return Link.add(track) and Link.open(track) or nil
  end)
  if not line then
    return nil, Engine.NO_EFFECT
  end
  voice = { track = track, line = line, scene_of = {}, sound_of = {}, alive_since = 0 }
  voices[guid] = voice
  return voice
end

local function known_voice(track)
  return voices[r.GetTrackGUID(track)]
end

-- What the effect is doing: scene that plays (nil: none), scene that waits (false: a stop waits,
-- nil: nothing), and all it tells. The window asks for each cell, so it is looked up once in a round
local function doing(voice)
  local seen = voice.seen
  if not seen then
    local state = voice.line.state()
    seen = { state = state }
    voice.seen = seen
    if state.alive ~= voice.ended_at then
      seen.playing = voice.scene_of[state.now]
      if state.next then
        seen.waiting = voice.scene_of[state.next] or false
      end
    end
  end
  return seen.playing, seen.waiting, seen.state
end

-- ---------------- Wishes ----------------

-- What still waited on this track does not count any more
local function drop_wish(voice)
  local wish = voice.wish
  if not wish then
    return
  end
  voice.wish = nil
  for i, other in ipairs(wish.group.wishes) do
    if other == wish then
      table.remove(wish.group.wishes, i)
      break
    end
  end
end

-- list: {{track, scene}}, scene nil: stop
local function ask(list)
  local group = { wishes = {}, since = r.time_precise() }
  for _, entry in ipairs(list) do
    local track, scene = entry[1], entry[2]
    local cell = scene and Grid.cells(track)[scene]
    local voice, why = known_voice(track), nil
    if cell and r.GetMediaTrackInfo_Value(track, "I_FXEN") == 0 then
      -- nobody would play it, it would wait for ever
      voice, why = nil, Engine.PLUGINS_OFF
    elseif cell then
      voice, why = voice_of(track)
    end
    if why then
      Engine.problem = why
    end
    if voice then
      drop_wish(voice)
      local wish = { voice = voice, scene = cell and scene, cell = cell, group = group }
      wish.stage = cell and "make" or "ready"
      voice.wish = wish
      group.wishes[#group.wishes + 1] = wish
    end
  end
  if #group.wishes > 0 then
    groups[#groups + 1] = group
  end
end

local function fail(wish, why)
  Engine.problem = why
  drop_wish(wish.voice)
end

-- One step for one wish
local function prepare(wish, work_ends)
  local line = wish.voice.line
  if wish.stage == "make" then
    -- it stays the same while the sound is made: where the tempo changes all the time that would never
    -- end. The cell begins, and watch_tempo does the rest
    wish.tempo = wish.tempo or tempo_at(line_after(current_beat()))
    local sound, why = sound_for(wish.cell, wish.scene, wish.tempo, work_ends)
    if sound == nil then
      return
    elseif not sound then
      fail(wish, why)
      return
    end
    wish.sound, wish.stage = sound, "load"
  elseif wish.stage == "load" then
    wish.asked = wish.asked or r.time_precise()
    -- the sound before has to be read first
    if line.loaded() ~= nil then
      if not line.load(wish.sound.id, wish.sound.path, wish.sound.beats) then
        fail(wish, "The path of REAPER's resource folder is too long for the effect.")
        return
      end
      wish.stage, wish.asked = "loading", r.time_precise()
    end
  elseif wish.stage == "loading" then
    local ok = line.loaded()
    if ok then
      wish.stage = "ready"
      wish.voice.scene_of[wish.sound.id] = wish.scene
      wish.voice.sound_of[wish.sound.id] = wish.sound
    elseif ok == false then
      fail(wish, "The effect that plays the cells cannot read this sound.")
    end
  end
  if wish.asked and wish.stage ~= "ready" and r.time_precise() - wish.asked > ANSWER_TIME then
    fail(wish, "The effect that plays the cells does not answer.")
  end
end

-- The first beat that all tracks can still reach
local function reachable_beat()
  if is_stopped() then
    return current_beat()
  end
  local beat = calculated_beat() or current_beat()
  return beat + ORDER_TIME / 60 * tempo_at(beat)
end

local function next_target()
  local target = line_after(reachable_beat())
  -- the project never comes behind the end of the cycle area: there it is the beginning
  local cycle_start, cycle_end = cycle()
  local beat = current_beat()
  if cycle_start and beat >= cycle_start - NEARLY and beat < cycle_end then
    if target >= cycle_end - NEARLY then
      -- the effect counts on behind the end. When the cycle does not begin on a line, there is a wait
      local line = line_after(cycle_start)
      target = cycle_end + (line < cycle_end - NEARLY and line - cycle_start or 0)
    end
  end
  return target
end

local function give_orders(group)
  group.target = next_target()
  for _, wish in ipairs(group.wishes) do
    local line = wish.voice.line
    if wish.scene then
      line.start(wish.sound.id, group.target)
    else
      line.stop(group.target)
    end
    wish.stage = "ordered"
  end
  group.ordered = r.time_precise()
end

-- Everything of the group is there. While REAPER stands still, it begins to play with the first cell
local function finish_group(group)
  local has_all, starts = true, false
  for _, wish in ipairs(group.wishes) do
    -- a muted track gets its order when it is heard again, nobody waits for it
    has_all = has_all and (wish.voice.line.has_order() or not runs(wish.voice))
    starts = starts or wish.scene ~= nil
  end
  if not is_playing() then
    if not starts then
      return true
    end
    if not has_all and r.time_precise() - group.ordered < ANSWER_TIME_STOPPED then
      return false
    end
    if not is_starting then
      is_starting = r.time_precise()
      r.OnPlayButton()
    end
    return false
  end
  return has_all
end

local function step_groups()
  local work_ends = r.time_precise() + WORK_TIME
  for i = #groups, 1, -1 do
    local group = groups[i]
    if not group.target then
      -- a copy: a wish that fails goes out of the list
      for _, wish in ipairs({ table.unpack(group.wishes) }) do
        if r.time_precise() < work_ends then
          prepare(wish, work_ends)
        end
      end
      local is_ready = true
      for _, wish in ipairs(group.wishes) do
        is_ready = is_ready and wish.stage == "ready"
      end
      if is_ready and #group.wishes > 0 then
        give_orders(group)
      end
    end
    if #group.wishes == 0 then
      table.remove(groups, i)
    elseif group.target and finish_group(group) then
      table.remove(groups, i)
    end
  end
end

-- An order has reached the effect: from now on that tells what waits
local function forget_reached_wishes()
  for _, voice in pairs(voices) do
    local wish = voice.wish
    if wish and wish.stage == "ordered" and voice.line.has_order() then
      voice.wish, voice.seen = nil, nil
    end
  end
end

-- ---------------- What the user does ----------------

-- "playing", "waiting" (it begins soon), "stopping" (it plays and ends soon), or nil
function Engine.cell_state(track, scene)
  local voice = known_voice(track)
  if not voice then
    return nil
  end
  local wish = voice.wish
  local playing, waiting = doing(voice)
  if wish then
    waiting = wish.scene or false
  end
  if playing == scene then
    return waiting ~= nil and waiting ~= scene and "stopping" or "playing"
  end
  return waiting == scene and "waiting" or nil
end

-- The same for the whole track, and the scene
function Engine.track_state(track)
  local cells = Grid.cells(track)
  for scene in pairs(cells) do
    local state = Engine.cell_state(track, scene)
    if state == "playing" or state == "stopping" then
      return state, scene
    end
  end
  for scene in pairs(cells) do
    if Engine.cell_state(track, scene) then
      return "waiting", scene
    end
  end
end

-- By how many beats everything goes back at the end of the cycle area: whole bars, as in the effect
local function cycle_step(cycle_start, cycle_end)
  local _, first, last = r.TimeMap_QNToMeasures(0, cycle_start + NEARLY)
  local bar = last - first
  return math.ceil((cycle_end - cycle_start) / bar - 0.5) * bar
end

-- Where the cell that plays is in its round, 0 to 1. nil: none plays
function Engine.progress(track)
  local voice = known_voice(track)
  if not voice or not is_playing() then
    return nil
  end
  local playing, _, state = doing(voice)
  if not playing then
    return nil
  end
  local sound, beat, origin = voice.sound_of[state.now], current_beat(), state.origin
  -- the effect has gone back to the beginning of the cycle area already, what is heard not yet
  local cycle_start, cycle_end = cycle()
  if cycle_start and state.beat and state.beat < beat - NEARLY then
    origin = origin + cycle_step(cycle_start, cycle_end)
  end
  return (beat - origin) / sound.beats % 1
end

function Engine.start(track, scene)
  ask({ { track, scene } })
end

function Engine.stop(track)
  ask({ { track } })
end

-- Takes back what waits on this track: a start or a stop
function Engine.take_back(track)
  local voice = known_voice(track)
  if not voice then
    return
  end
  drop_wish(voice)
  local _, _, state = doing(voice)
  if state.next or not voice.line.has_order() then
    voice.line.take_back()
  end
end

-- A click on a cell: it starts; a playing one stops; what waits is taken back
function Engine.click(track, scene)
  local state = Engine.cell_state(track, scene)
  if state == "waiting" or state == "stopping" then
    Engine.take_back(track)
  elseif state == "playing" then
    Engine.stop(track)
  elseif Grid.cells(track)[scene] then
    Engine.start(track, scene)
  else
    Engine.stop(track)
  end
end

local function all_tracks()
  local tracks = {}
  for i = 0, r.CountTracks(0) - 1 do
    tracks[i + 1] = r.GetTrack(0, i)
  end
  return tracks
end

-- The whole scene. A track without a cell in it stops
function Engine.start_scene(scene)
  local list = {}
  for _, track in ipairs(all_tracks()) do
    if Grid.cells(track)[scene] then
      list[#list + 1] = { track, scene }
    elseif Engine.track_state(track) then
      list[#list + 1] = { track }
    end
  end
  ask(list)
end

function Engine.stop_all()
  local list = {}
  for _, track in ipairs(all_tracks()) do
    if Engine.track_state(track) then
      list[#list + 1] = { track }
    end
  end
  ask(list)
end

-- ---------------- In each round ----------------

-- Fades a cell out at once and waits until that is heard: REAPER works ahead. Without its effect the
-- track would jump out of the middle of the sound. It cannot be taken away later: REAPER makes an
-- undo step of that
local function silence(voice)
  if not voice or not is_playing() or not runs(voice) or voice.line.state().now == 0 then
    return
  end
  voice.line.stop()
  local deadline = r.time_precise() + LONGEST_FADE
  while voice.line.state().now ~= 0 and r.time_precise() < deadline do
  end
  -- REAPER does not move the play position while a script runs, so the clock has to tell when
  local ahead = r.TimeMap2_QNToTime(0, voice.line.state().beat or 0) - r.GetPlayPosition()
  local heard_at = min(deadline, r.time_precise() + max(0, ahead))
  while r.time_precise() < heard_at do
  end
end

-- Puts a cell into the grid (nil empties the place), and the effect that plays it onto the track. The
-- caller makes the undo step
function Engine.put(track, scene, cell)
  Grid.set(track, scene, cell)
  if cell then
    Link.add(track)
  elseif Grid.is_empty(track) then
    silence(known_voice(track))
    Link.remove(track)
  end
end

-- Everything silent at once, and nothing waits: the window closes, or another project is shown
function Engine.close()
  for _, voice in pairs(voices) do
    voice.line.stop()
  end
  voices, groups, is_starting = {}, {}, nil
  give_up_jobs(0)
end

-- The project was stopped: the effects have let go of their cells already
local function forget_wishes()
  for _, voice in pairs(voices) do
    voice.wish = nil
    -- the effect of a muted track does not see the stop. Later it would go on, or begin to play by itself
    local state = voice.line.state()
    if state.now ~= 0 or state.next or not voice.line.has_order() then
      voice.line.stop()
      voice.ended_at, voice.seen = state.alive, nil
    end
  end
  groups = {}
end

local function watch_transport()
  if is_starting then
    if is_playing() then
      is_starting = nil
    elseif r.time_precise() - is_starting > ANSWER_TIME then
      is_starting = nil
      forget_wishes()
      Engine.problem = "REAPER does not play. Is its audio device on?"
    end
  end
  local stopped = is_stopped()
  if stopped and not was_stopped then
    forget_wishes()
  end
  was_stopped = stopped
  playing_since = is_playing() and (playing_since or r.time_precise()) or nil
end

-- The cell in this place of the grid is not the one that the sound was made for
local function is_replaced(voice, scene, cell)
  local cell_now = Grid.cells(voice.track)[scene]
  return cell_now ~= cell and cell_now ~= voice.failed and describe(cell_now) ~= describe(cell)
end

-- Cells that were taken away or replaced while they wait or play
local function watch_cells(voice)
  local playing, waiting, state = doing(voice)
  local cells, wish = Grid.cells(voice.track), voice.wish
  local scene, cell = waiting, nil
  if wish then
    scene, cell = wish.scene, wish.cell
  elseif waiting then
    cell = voice.sound_of[state.next].cell
  elseif waiting == nil and playing then
    scene, cell = playing, voice.sound_of[state.now].cell
  end
  if not scene then
    return
  end
  if not cells[scene] then
    if scene == playing and not wish and waiting == nil then
      Engine.stop(voice.track)
    else
      Engine.take_back(voice.track)
    end
  elseif is_replaced(voice, scene, cell) then
    voice.failed = cells[scene] -- when it cannot be played, the old one goes on
    Engine.start(voice.track, scene)
  end
end

-- Tracks and effects that are gone
local function watch_voices()
  for guid, voice in pairs(voices) do
    if not voice.line.is_open() then
      drop_wish(voice)
      voices[guid] = nil
    else
      watch_cells(voice)
    end
  end
end

-- The playhead was moved back: a cell that waits would wait until it comes there again
local function watch_waiting()
  if not is_playing() then
    return
  end
  local again = {}
  for _, voice in pairs(voices) do
    local _, waiting, state = doing(voice)
    if waiting ~= nil and not voice.wish and state.beat then
      -- it was the next line, or the one behind it when that was too near
      local farthest = line_after(line_after(state.beat) + 2 * NEARLY)
      if state.target > farthest + NEARLY then
        again[#again + 1] = { voice.track, waiting or nil }
      end
    end
  end
  if #again > 0 then
    ask(again)
  end
end

-- The tempo has changed: the same sounds anew, and on in the same place
local function watch_tempo()
  if not is_playing() then
    last_tempo = nil
    return
  end
  local now, tempo = r.time_precise(), tempo_at(current_beat())
  if not last_tempo or abs(tempo - last_tempo) > 0.0005 then
    last_tempo, tempo_since = tempo, now
  end
  if now - tempo_since < TEMPO_RESTS then
    return
  end
  local work_ends = now + WORK_TIME
  for _, voice in pairs(voices) do
    if r.time_precise() > work_ends then
      return -- the others in the next round
    end
    local playing, waiting, state = doing(voice)
    local sound, misfit = playing and voice.sound_of[state.now], voice.misfit
    if
      sound
      and runs(voice)
      and waiting == nil
      and not voice.wish
      and abs(sound.tempo - tempo) > 0.0005
      and not (misfit and misfit.sound == sound and abs(misfit.tempo - tempo) <= 0.0005)
    then
      local swap = voice.swap
      if not swap or swap.from ~= sound then
        local new_sound, why = sound_for(sound.cell, playing, tempo, work_ends)
        if new_sound == nil then
          return -- it goes on in the next round
        elseif not new_sound then
          Engine.problem = why
          voice.misfit = { sound = sound, tempo = tempo } -- not again and again
        elseif voice.line.loaded() ~= nil then
          voice.line.load(new_sound.id, new_sound.path, new_sound.beats)
          voice.swap = { from = sound, to = new_sound }
        end
      elseif voice.line.loaded() then
        voice.scene_of[swap.to.id], voice.sound_of[swap.to.id] = playing, swap.to
        voice.line.swap(swap.to.id)
        voice.swap = nil
      end
    end
  end
end

-- The beats where REAPER would begin to write a file: a bounce, the frozen sound or stem of a track, or
-- a region with the plug-ins of its track. nil when it could be anywhere
local function render_starts()
  local bounds = r.GetSetProjectInfo(0, "RENDER_BOUNDSFLAG", 0, false)
  local selection_start = r.GetSet_LoopTimeRange2(0, false, false, 0, 0, false)
  local time
  if bounds == RENDER_CUSTOM then
    time = r.GetSetProjectInfo(0, "RENDER_STARTPOS", 0, false)
  elseif bounds == RENDER_PROJECT then
    time = 0
  elseif bounds == RENDER_TIME_SELECTION then
    time = selection_start
  end
  local regions = r.CountSelectedMediaItems(0)
  if not time or regions > MOST_REGIONS then
    return nil
  end
  local starts = {}
  local function add(start)
    starts[#starts + 1] = r.TimeMap2_timeToQN(0, start)
  end
  add(0)
  add(time)
  add(selection_start)
  for i = 0, regions - 1 do
    add(r.GetMediaItemInfo_Value(r.GetSelectedMediaItem(0, i), "D_POSITION"))
  end
  return starts
end

-- Call this all the time
function Engine.step()
  local current = r.EnumProjects(-1)
  if current ~= project then
    Engine.close()
    project, was_stopped, last_tempo = current, is_stopped(), nil
  end
  for _, voice in pairs(voices) do
    voice.seen = nil
  end
  Link.tell_meters()
  watch_life()
  watch_transport()
  watch_voices()
  local cycle_start, cycle_end = cycle()
  Link.set_cycle(cycle_start ~= nil, cycle_start or 0, cycle_end or 0)
  if not r.EnumProjects(BEING_RENDERED) then
    Link.beat_heart(render_starts())
  end
  step_groups()
  forget_reached_wishes()
  watch_waiting()
  watch_tempo()
  give_up_jobs(JOB_KEPT)
end

-- For the tests
Engine.voice = known_voice
function Engine.waiting_groups()
  return groups
end
function Engine.is_making()
  return next(jobs) ~= nil
end

-- true while something waits: the window blinks
function Engine.is_waiting()
  if #groups > 0 then
    return true
  end
  for _, voice in pairs(voices) do
    local _, waiting = doing(voice)
    if waiting ~= nil then
      return true
    end
  end
  return false
end

Sound.clean()
r.atexit(function()
  Engine.close()
  Sound.clean()
end)

return Engine
