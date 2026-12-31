-- Listening to a loop, and the picture of its sound. A part of reapertino_loop_browser.lua, which
-- loads it and hands over its table. Needs the SWS extension for the sound (CF_CreatePreview).
--
-- With the playing project a loop begins on the next bar, and each round is a preview of its own
-- that REAPER starts on a bar line: exact to the sample. A single preview that repeats would be up
-- to 10 ms late after each round and then wait for a whole bar. A round that begins inside a bar
-- (2 beats, or 4 beats in 3/4) starts on the line before it with a pause in front. Without the
-- project a single preview repeats.
--
-- MIDI: a preview that starts on a bar line cuts its held notes, one that repeats cuts the first
-- note or plays it too early. But a start in the middle is exact. So a file of our own holds the
-- rounds of some minutes and is started in phase, silent until its bar.
local LoopBrowser, Sounds = ...
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Helpers = dofile(HERE .. "reapertino_loop_helpers.lua")
local Midi = dofile(HERE .. "reapertino_loop_midi.lua")
local beat_at, time_of_beat, round = Helpers.beat_at, Helpers.time_of_beat, Helpers.round
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local DATA_FOLDER = Sounds.data
local PLAYING, RECORDING = 1, 4 -- bits of GetPlayState
-- "Transport: Toggle preserve pitch in audio items when changing master playrate"
local ACTION_PRESERVE_PITCH = 40671
-- REAPER plays the preview of a MIDI file at this tempo, whatever its own tempo is
local MIDI_PREVIEW_TEMPO, MIDI_PREVIEW_BEAT_SECONDS = 120, 0.5

-- seconds before its bar in which a round gets ready
local PREPARE_EARLIEST, PREPARE_LATEST = 0.5, 0.06
-- a MIDI preview is made audible so many seconds before its bar
local UNMUTE_BEFORE = 0.07
local MAX_ROUNDS_READY = 64
-- the file with the rounds of a MIDI loop
local MIDI_FILE_BEATS, MIDI_FILE_EVENTS, MAX_MIDI_EVENTS = 600, 30000, 60000

LoopBrowser.can_play = r.CF_CreatePreview ~= nil

-- What is played now, or nil:
--   loop, track       the entry of the list; for MIDI the track whose instrument plays it
--   project, project_plays   where it was started, and whether that project was playing
--   file_length       seconds of the file (for MIDI in the tempo of a preview)
--   round_length      seconds of the file that one round takes, part = its share of the file
--   rate, semitones, keep_pitch   as the preview gets them
--   voice             without the project: the only one
-- With the project it has instead:
--   rounds            voices; each has `from`, the place it begins at
--   in_beats          places are beats of the project, else seconds
--   next_round        where the next round begins
--   ready_bar         rounds are ready up to the bar that begins at this beat
--   last_time, last_clock   of the project and of the computer when we looked last
-- A voice is {preview, source, heard = the source or a section of it}. For MIDI also file,
-- file_rounds (how many rounds the file holds), is_muted, is_endless.
local now

local function project_rate()
  return r.Master_GetPlayRate(0)
end

-- ---------------- Speed and pitch ----------------

-- Speed, semitones, "keep the pitch" (0 or 1). The play rate of the project counts as well, as it
-- does for a placed region: what is played through a track REAPER slows down by itself.
local function current_speed(loop, file_length)
  local time = LoopBrowser.playhead()
  local _, _, semitones = LoopBrowser.fit(loop, time, file_length)
  local follows_project = LoopBrowser.opt.tempo
  if loop.midi then
    local tempo = follows_project and LoopBrowser.project_tempo(time) or loop.tempo
    return tempo / MIDI_PREVIEW_TEMPO, semitones, 1
  end
  local rate = 1
  if loop.loop and follows_project then
    local length_in_project = loop.beats * 60 / LoopBrowser.project_tempo(time)
    rate = LoopBrowser.filled_length(loop, file_length) / length_in_project
  end
  local rate_of_project = project_rate()
  if rate_of_project == 1 or Helpers.is_action_on(ACTION_PRESERVE_PITCH) then
    return rate * rate_of_project, semitones, 1
  end
  if rate == 1 then
    return rate_of_project, semitones, 0
  end
  return rate * rate_of_project, semitones + 12 * math.log(rate_of_project, 2), 1
end

-- ---------------- Voices ----------------

local function set_value(voice, name, value)
  r.CF_Preview_SetValue(voice.preview, name, value)
end

-- Where it is, 0 to 1 of a round, and its length. nil: it is over.
local function voice_progress(voice)
  local ok, position = r.CF_Preview_GetValue(voice.preview, "D_POSITION")
  local _, length = r.CF_Preview_GetValue(voice.preview, "D_LENGTH")
  if not ok or length <= 0 then
    return nil
  end
  local progress = position / length
  if voice.file_rounds then
    progress = progress * voice.file_rounds % 1
  end
  return progress, length
end

local function stop_voice(voice)
  pcall(r.CF_Preview_Stop, voice.preview)
  if voice.heard ~= voice.source then
    r.PCM_Source_Destroy(voice.heard)
  end
  r.PCM_Source_Destroy(voice.source)
  if voice.file then
    os.remove(voice.file)
  end
end

local function stop_voices(voices)
  for _, voice in ipairs(voices) do
    stop_voice(voice)
  end
end

local function all_voices(playing)
  return playing.rounds or { playing.voice }
end

-- A loop is as long as its beats, as in the project: without the tail behind them, with the pause
-- that is missing in the file. Returns a section of the source, or the source itself.
local function cut_to_round(source, playing, pause_in_front)
  if playing.part == 1 and pause_in_front <= 0 or not r.CF_PCM_Source_SetSectionInfo then
    return source
  end
  local section = r.PCM_Source_CreateFromType("SECTION")
  if not section then
    return source
  end
  local length = playing.round_length + pause_in_front
  if r.CF_PCM_Source_SetSectionInfo(section, source, -pause_in_front, length, false, 0) then
    return section
  end
  r.PCM_Source_Destroy(section)
  return source
end

-- options: loop = true repeats, on_bar = true begins on the next bar line, pause = seconds of the
-- project in front of it, rate = another one than playing.rate, from = 0 to 1, where to begin
local function start_audio_voice(playing, options)
  local source = r.PCM_Source_CreateFromFileEx(playing.loop.path, true)
  if not source then
    return nil
  end
  local pause_in_front = (options.pause or 0) * playing.rate / project_rate()
  local heard = cut_to_round(source, playing, pause_in_front)
  local rate = options.rate or playing.rate
  local voice = { source = source, heard = heard, preview = r.CF_CreatePreview(heard) }
  set_value(voice, "D_PLAYRATE", rate)
  set_value(voice, "B_PPITCH", playing.keep_pitch)
  if playing.semitones ~= 0 then
    set_value(voice, "D_PITCH", playing.semitones)
  end
  set_value(voice, "D_VOLUME", LoopBrowser.opt.volume)
  set_value(voice, "B_LOOP", options.loop and 1 or 0)
  if options.on_bar then
    set_value(voice, "D_MEASUREALIGN", 1)
    -- it ends there: a stretched round runs on for the rest of a block
    if playing.rate ~= 1 or playing.semitones ~= 0 then
      set_value(voice, "D_FADEOUTLEN", 0.001)
    end
  end
  if options.from then
    set_value(voice, "D_POSITION", options.from * playing.round_length / rate)
  end
  if not r.CF_Preview_Play(voice.preview) then
    stop_voice(voice)
    return nil
  end
  return voice
end

-- ---------------- MIDI voices ----------------

local midi_file_count = 0

-- of a REAPER that ended while it played
local function remove_old_midi_files()
  local old_files, i = {}, 0
  while true do
    local name = r.EnumerateFiles(DATA_FOLDER, i)
    if not name then
      break
    end
    i = i + 1
    if name:match("^listen%-%d+%-%d+%.mid$") then
      old_files[#old_files + 1] = name
    end
  end
  for _, name in ipairs(old_files) do
    os.remove(DATA_FOLDER .. name)
  end
end

-- Writes the file with the rounds. Returns its path and how many rounds it holds. nil: it cannot be
-- read or written, the loop itself is played then.
local function write_rounds(loop)
  local facts = { events = {} }
  Midi.read_path(loop.path, facts)
  local events, beats = facts.events, loop.beats
  if #events == 0 or #events > MAX_MIDI_EVENTS then
    return nil
  end
  local count = max(1, min(math.ceil(MIDI_FILE_BEATS / beats), MIDI_FILE_EVENTS // #events))
  local song = Midi.new_song(count * beats)
  for i = 0, count - 1 do
    for _, event in ipairs(events) do
      local beat, message = event[1], event[2]
      local is_note_off = message:byte(1) >> 4 == 8
      if beat < beats or is_note_off then
        song.add(i * beats + min(beat, beats), message)
      end
    end
    song.end_notes((i + 1) * beats)
  end

  if midi_file_count == 0 then
    remove_old_midi_files()
  end
  midi_file_count = midi_file_count + 1
  r.RecursiveCreateDirectory(DATA_FOLDER, 0)
  local id = floor(r.time_precise() * 1000) % 1000000000
  local path = ("%slisten-%d-%d.mid"):format(DATA_FOLDER, id, midi_file_count)
  if Helpers.write_file(path, song.to_file("")) then
    return path, count
  end
end

-- due: its first round begins there, in seconds of the project; or from: 0 to 1, where to begin
local function start_midi_voice(playing, due, from)
  local MAX_TRIES = 4
  local round_seconds = playing.round_length / playing.rate
  local file, file_rounds = write_rounds(playing.loop)
  file_rounds = file_rounds or 1
  for try = 1, MAX_TRIES do
    local source = r.PCM_Source_CreateFromFileEx(file or playing.loop.path, true)
    if not source then
      if file then
        os.remove(file)
      end
      return nil
    end
    local voice = { source = source, heard = source, file_rounds = file_rounds }
    voice.preview = r.CF_CreatePreview(source)
    set_value(voice, "D_PLAYRATE", playing.rate)
    if playing.semitones ~= 0 then
      set_value(voice, "D_PITCH", playing.semitones)
    end
    if due and due - r.GetPlayPosition2() > UNMUTE_BEFORE * project_rate() then
      voice.is_muted = true
    end
    set_value(voice, "D_VOLUME", voice.is_muted and 0 or LoopBrowser.opt.volume)
    set_value(voice, "B_LOOP", 1)
    r.CF_Preview_SetOutputTrack(voice.preview, 0, playing.track)

    local time = r.GetPlayPosition2()
    local rounds_done = from or 0
    if due then
      rounds_done = (time - due) / round_seconds
    end
    -- before its bar it runs through the end of the first round, muted: the second one begins there
    local is_early = file_rounds > 1 and rounds_done < 0
    local place_in_file = rounds_done % (is_early and 1 or file_rounds)
    set_value(voice, "D_POSITION", place_in_file * round_seconds)
    if not r.CF_Preview_Play(voice.preview) then
      voice.file = file
      stop_voice(voice)
      return nil
    end
    -- else the next block of audio had begun meanwhile: again
    if not due or try == MAX_TRIES or r.GetPlayPosition2() == time then
      voice.file = file
      return voice
    end
    stop_voice(voice)
  end
end

-- MIDI is heard through the instrument of the selected track.
function LoopBrowser.track_for_midi()
  for i = 0, r.CountSelectedTracks(0) - 1 do
    local track = r.GetSelectedTrack(0, i)
    if Sounds.place(track) >= 0 then
      return track
    end
  end
end

-- ---------------- One voice that repeats, without the project ----------------

-- The speed for the next round. A stretched round of a repeating preview ends with a block of the
-- audio device, up to 10 ms too late, and this adds up. So each round gets the speed that ends with
-- the block nearest to its end.
local function rate_for_next_round(playing)
  if playing.loop.midi or playing.rate == 1 and playing.semitones == 0 then
    return playing.rate
  end
  local size_ok, block_samples = r.GetAudioDeviceInfo("BSIZE")
  local rate_ok, sample_rate = r.GetAudioDeviceInfo("SRATE")
  block_samples = tonumber(size_ok and block_samples)
  sample_rate = tonumber(rate_ok and sample_rate)
  if not block_samples or not sample_rate or block_samples < 1 or sample_rate < 8000 then
    return playing.rate
  end
  local block = block_samples / sample_rate
  local round_seconds = playing.round_length / playing.rate
  if round_seconds < 8 * block then
    return playing.rate
  end
  local late = playing.late or 0
  local block_count = max(1, floor((round_seconds - late) / block + 0.5))
  playing.late_after_round = late + block_count * block - round_seconds
  return playing.round_length / ((block_count - 0.25) * block)
end

-- ---------------- Rounds in time with the project ----------------

-- Where the project is, in the unit of this preview (beats or seconds), the same in seconds, and
-- how long a round is in that unit.
local function project_place(playing)
  local time = r.GetPlayPosition2()
  if playing.in_beats then
    return beat_at(time), time, playing.loop.beats
  end
  local round_seconds = playing.round_length / playing.rate
  if not playing.loop.midi then
    round_seconds = round_seconds * project_rate()
  end
  return time, time, round_seconds
end

local function to_seconds(playing, place)
  return playing.in_beats and time_of_beat(place) or place
end

local function from_beat(playing, beat)
  return playing.in_beats and beat or time_of_beat(beat)
end

-- the end of the bar that holds this beat, as a beat
local function next_bar_line(beat)
  local _, _, bar_end = r.TimeMap_QNToMeasures(0, beat)
  return bar_end
end

-- The project jumped (cycle, a click into the ruler): the rounds go on from there when it was by
-- whole beats. false: they have to begin anew.
local function follow_jump(playing, place)
  if not playing.last_time then
    return true
  end
  local elapsed = (r.time_precise() - playing.last_clock) * project_rate()
  local expected = playing.last_time + elapsed
  if playing.in_beats then
    expected = beat_at(expected)
  end
  local distance = place - expected
  if abs(distance) <= 0.2 then
    return true
  end
  local quarter_beats = floor(distance * 4 + 0.5) / 4
  if not playing.in_beats or abs(distance - quarter_beats) > 0.1 then
    return false
  end
  playing.next_round = playing.next_round + quarter_beats
  if playing.ready_bar then
    playing.ready_bar = playing.ready_bar + quarter_beats
  end
  for _, voice in ipairs(playing.rounds) do
    voice.from = voice.from + quarter_beats
  end
  return true
end

-- The next functions get what project_place has returned.

-- MIDI has one voice for all rounds. false: there is no sound.
local function keep_midi_in_time(playing, time, round_length)
  if not playing.next_round then
    playing.next_round = from_beat(playing, next_bar_line(beat_at(time) + 0.02))
  end
  local voice = playing.rounds[1]
  if voice then
    local rounds_between = (playing.next_round - voice.from) / round_length
    local jumped_into_round = abs(rounds_between - round(rounds_between)) > 0.001
    if jumped_into_round then
      stop_voice(voice)
      voice = nil
    end
  end
  local due = to_seconds(playing, playing.next_round)
  if not voice then
    voice = start_midi_voice(playing, due)
    playing.rounds[1] = voice
    if not voice then
      return false
    end
  end
  voice.from, voice.is_endless = playing.next_round, true
  if voice.is_muted and due - time < UNMUTE_BEFORE * project_rate() then
    voice.is_muted = nil
    set_value(voice, "D_VOLUME", LoopBrowser.opt.volume)
  end
  return true
end

local function stop_finished_rounds(playing, place, time, round_length)
  for i = #playing.rounds, 1, -1 do
    local voice = playing.rounds[i]
    local round_end = voice.from + round_length
    if place > round_end and to_seconds(playing, round_end) < time - 0.1 * project_rate() then
      stop_voice(voice)
      table.remove(playing.rounds, i)
    end
  end
end

-- Gets the rounds that begin within the next bar ready, half a second before it. false: there is no
-- sound.
local function prepare_next_bar(playing, time, round_length)
  local NEARLY = 0.02
  local bar_start = next_bar_line(beat_at(time) + 0.001)
  local wait = (time_of_beat(bar_start) - time) / project_rate()
  local ready_bar = playing.ready_bar
  if ready_bar and bar_start < ready_bar + 0.01 then
    return true
  end
  if wait < PREPARE_LATEST or ready_bar and wait > PREPARE_EARLIEST then
    return true
  end
  playing.ready_bar = bar_start

  local first_place = from_beat(playing, bar_start)
  local end_place = from_beat(playing, next_bar_line(bar_start + 0.001))
  -- the first one, or REAPER stood still: on the line
  if not playing.next_round or playing.next_round < first_place - NEARLY then
    playing.next_round = first_place
  end
  while playing.next_round < end_place - NEARLY and #playing.rounds < MAX_ROUNDS_READY do
    local pause = to_seconds(playing, playing.next_round) - time_of_beat(bar_start)
    if pause <= 0.002 then
      pause = nil
    end
    local voice = start_audio_voice(playing, { on_bar = true, pause = pause })
    if not voice then
      return false
    end
    voice.from = playing.next_round
    playing.rounds[#playing.rounds + 1] = voice
    playing.next_round = playing.next_round + round_length
  end
  return true
end

-- Called all the time. false: there is no sound, or the rounds have to begin anew.
local function keep_in_time(playing)
  local place, time, round_length = project_place(playing)
  if not follow_jump(playing, place) then
    return false
  end
  playing.last_time, playing.last_clock = time, r.time_precise()
  if playing.loop.midi then
    return keep_midi_in_time(playing, time, round_length)
  end
  stop_finished_rounds(playing, place, time, round_length)
  return prepare_next_bar(playing, time, round_length)
end

-- ---------------- Start and stop ----------------

function LoopBrowser.stop()
  local playing = now
  now = nil
  if playing then
    stop_voices(all_voices(playing))
  end
end
r.atexit(LoopBrowser.stop) -- removes the file of a MIDI preview as well

-- Seconds of the file. nil and why when REAPER cannot play it.
local function read_file_length(loop)
  local name = Helpers.base_name(loop.path)
  if not r.file_exists(loop.path) then
    return nil, "This file is gone: " .. name
  end
  local source = r.PCM_Source_CreateFromFileEx(loop.path, true)
  local length = 0
  if source then
    length = r.GetMediaSourceLength(source)
    r.PCM_Source_Destroy(source)
  end
  if length <= 0 then
    return nil, "REAPER cannot play this file: " .. name
  end
  -- it is in beats, which are played at 120
  if loop.midi then
    length = length * MIDI_PREVIEW_BEAT_SECONDS
  end
  return length
end

-- Sets round_length and part.
local function set_round_length(playing)
  local loop, file_length = playing.loop, playing.file_length
  local length = file_length
  if loop.loop and loop.midi then
    length = loop.beats * MIDI_PREVIEW_BEAT_SECONDS
  elseif loop.loop then
    length = LoopBrowser.filled_length(loop, file_length)
  end
  if abs(length - file_length) > 1e-5 and r.CF_PCM_Source_SetSectionInfo then
    playing.round_length, playing.part = length, length / file_length
  else
    playing.round_length, playing.part = file_length, 1
  end
end

-- Plays a loop. from: 0 to 1, where to begin. true, or false and why.
function LoopBrowser.play(loop, from)
  LoopBrowser.stop()
  if not LoopBrowser.can_play then
    return false, "Listening needs the SWS extension."
  end
  if r.GetPlayState() & RECORDING ~= 0 then
    return false, "Not while recording."
  end
  local track
  if loop.midi then
    track = LoopBrowser.track_for_midi()
    if not track then
      return false, "This is a MIDI loop. Select an instrument track to hear it."
    end
  end
  local file_length, why = read_file_length(loop)
  if not file_length then
    return false, why
  end
  local playing = {
    loop = loop,
    file_length = file_length,
    track = track,
    project = r.EnumProjects(-1),
    project_plays = r.GetPlayState() & PLAYING ~= 0,
  }
  set_round_length(playing)
  playing.rate, playing.semitones, playing.keep_pitch = current_speed(loop, file_length)
  if from and (from <= 0 or from >= playing.part) then
    from = nil
  end

  if loop.loop and playing.project_plays and not from then
    playing.rounds, playing.in_beats = {}, loop.midi or LoopBrowser.opt.tempo
    if not keep_in_time(playing) then
      stop_voices(playing.rounds)
      return false, "REAPER's audio is off."
    end
  else
    local from_in_round = from and from / playing.part
    if loop.midi then
      playing.voice = start_midi_voice(playing, nil, from_in_round)
    else
      local rate = loop.loop and rate_for_next_round(playing) or nil
      local options = { loop = loop.loop, rate = rate, from = from_in_round }
      playing.voice = start_audio_voice(playing, options)
    end
    if not playing.voice then
      return false, "REAPER's audio is off."
    end
  end
  now = playing
  return true
end

-- The loop that is played, or nil.
function LoopBrowser.playing()
  return now and now.loop
end

-- Where the preview is, 0 to 1 of the file.
function LoopBrowser.position()
  if not now then
    return 0
  end
  local progress
  if now.rounds then
    local place, _, round_length = project_place(now)
    for _, voice in ipairs(now.rounds) do
      local is_over = not voice.is_endless and place >= voice.from + round_length
      if place >= voice.from and not is_over then
        progress = (place - voice.from) / round_length % 1
      end
    end
  else
    progress = voice_progress(now.voice)
  end
  if not progress then
    return 0
  end
  return max(0, min(1, progress * now.part))
end

function LoopBrowser.set_volume(volume)
  LoopBrowser.opt.volume = max(0, min(2, volume))
  if not now then
    return
  end
  for _, voice in ipairs(all_voices(now)) do
    if not voice.is_muted then
      set_value(voice, "D_VOLUME", LoopBrowser.opt.volume)
    end
  end
end

-- ---------------- While it plays ----------------

-- recording, another project, or its track has no instrument any more
local function is_in_the_way(playing, play_state)
  if play_state & RECORDING ~= 0 or r.EnumProjects(-1) ~= playing.project then
    return true
  end
  local track = playing.track
  if not track then
    return false
  end
  return not (r.ValidatePtr2(0, track, "MediaTrack*") and Sounds.place(track) >= 0)
end

-- Follows the tempo and key of the project. true when the speed has changed.
local function update_speed(playing)
  local rate, semitones, keep_pitch = current_speed(playing.loop, playing.file_length)
  local new_rate = abs(rate / playing.rate - 1) > 1e-6
  if new_rate or semitones ~= playing.semitones or keep_pitch ~= playing.keep_pitch then
    playing.rate, playing.semitones, playing.keep_pitch = rate, semitones, keep_pitch
    for _, voice in ipairs(all_voices(playing)) do
      set_value(voice, "D_PITCH", semitones)
      set_value(voice, "B_PPITCH", keep_pitch)
      set_value(voice, "D_PLAYRATE", rate)
    end
  end
  return new_rate
end

local function restart(playing, from)
  LoopBrowser.play(playing.loop, from)
end

-- Called all the time: ends a preview that is over or in the way, follows the tempo of the project.
-- true when something changed.
function LoopBrowser.watch()
  local playing = now
  if not playing then
    return false
  end
  local play_state = r.GetPlayState()
  if is_in_the_way(playing, play_state) then
    LoopBrowser.stop()
    return true
  end
  local loop, progress = playing.loop, nil
  if playing.voice then
    local length
    progress, length = voice_progress(playing.voice)
    local is_over = not progress or not loop.loop and (1 - progress) * length < 0.001
    if is_over then
      LoopBrowser.stop()
      return true
    end
  end

  -- the project was started or stopped: again in time with it; when it stops the loop goes on from
  -- where it is
  local project_plays = play_state & PLAYING ~= 0
  if project_plays ~= playing.project_plays then
    playing.project_plays = project_plays
    if loop.loop then
      local position = LoopBrowser.position()
      local goes_on = not project_plays and position > 0
      restart(playing, goes_on and position or nil)
      return true
    end
  end

  -- Use Project Tempo was switched
  if playing.rounds and playing.in_beats ~= (loop.midi or LoopBrowser.opt.tempo) then
    restart(playing)
    return true
  end
  local new_rate = update_speed(playing)
  if playing.rounds then
    if not keep_in_time(playing) then
      restart(playing)
      return true
    end
    return false
  end
  if loop.loop then
    local begins_again = playing.last_progress and progress < playing.last_progress - 0.5
    playing.last_progress = progress
    if begins_again then
      playing.late = playing.late_after_round
    end
    if begins_again or new_rate then
      set_value(playing.voice, "D_PLAYRATE", rate_for_next_round(playing))
    end
  end
  return false
end

-- ---------------- The picture of the sound ----------------
-- For each column its highest and lowest value: {hi = {}, lo = {}}, 0 to 1 and 0 to -1. Of a MIDI
-- loop its notes: {notes = {start, length, pitch}, beats}. length: seconds of the file.

local COLUMNS = 400
local MAX_PICTURES = 120 -- Live Loops shows many at once
-- bytes; on Windows a larger file is not copied
local MAX_COPIED_SIZE = 60000000

local pictures = {} -- path -> picture
local picture_order = {} -- their paths, the oldest first
-- The one that is being made: {path, link, source, length, is_unfinished}. link: our own name for
-- the file, REAPER writes its waveform beside it
local building
local link_count = 0

local function keep_picture(path, picture)
  pictures[path] = picture
  picture_order[#picture_order + 1] = path
end

-- nil: not there yet, LoopBrowser.build makes it.
function LoopBrowser.wave(loop)
  local picture = pictures[loop.path]
  if picture then
    return picture
  end
  if loop.midi then
    picture = { notes = {} }
    Midi.read_path(loop.path, picture)
    picture.beats = loop.beats
    keep_picture(loop.path, picture)
  elseif not building or building.path ~= loop.path then
    LoopBrowser.drop_wave()
    building = { path = loop.path }
  end
  if #picture_order > MAX_PICTURES then
    pictures[table.remove(picture_order, 1)] = nil
  end
  return picture
end

-- Takes the link and what REAPER wrote beside it away.
function LoopBrowser.drop_wave()
  local build = building
  building = nil
  if not build or not build.link then
    return
  end
  if build.source then
    r.PCM_Source_Destroy(build.source)
  end
  local link = build.link
  os.remove(r.GetPeakFileName(link))
  os.remove(link .. ".reapeaks")
  os.remove(Helpers.folder_of(link) .. "/peaks/" .. Helpers.base_name(link) .. ".reapeaks")
  os.remove(link)
end
r.atexit(LoopBrowser.drop_wave)

local function make_link(path)
  link_count = link_count + 1
  r.RecursiveCreateDirectory(DATA_FOLDER .. "wave", 0)
  local id, extension = floor(r.time_precise() * 1000) % 1000000000, path:match("%w+$")
  local link = ("%swave/%d-%d.%s"):format(DATA_FOLDER, id, link_count, extension)
  if Sounds.os ~= "win" then
    local quote = Helpers.shell_quote
    os.execute("ln -s " .. quote(path) .. " " .. quote(link) .. " 2>/dev/null")
  else
    -- a link needs special rights there
    local content = Helpers.read_file(path)
    if content and #content < MAX_COPIED_SIZE then
      Helpers.write_file(link, content)
    end
  end
  return link
end

local function read_columns(source, length)
  local picture = { hi = {}, lo = {}, length = length }
  if length <= 0 then
    return picture
  end
  local channels = min(2, r.GetMediaSourceNumChannels(source))
  local buffer = r.new_array(channels * COLUMNS * 2)
  buffer.clear()
  local result = r.PCM_Source_GetPeaks(source, COLUMNS / length, 0, channels, COLUMNS, 0, buffer)
  local column_count = result & 0xFFFFF
  -- first the highest values of all columns, then the lowest ones
  local values = buffer.table()
  local lowest = COLUMNS * channels
  for column = 0, COLUMNS - 1 do
    local high, low = 0, 0
    if column < column_count then
      for channel = 1, channels do
        high = max(high, values[column * channels + channel])
        low = min(low, values[lowest + column * channels + channel])
      end
    end
    picture.hi[column + 1], picture.lo[column + 1] = min(1, high), max(-1, low)
  end
  return picture
end

-- Goes on with the picture for so many seconds. true when it was finished.
function LoopBrowser.build(seconds)
  local build = building
  if not build then
    return false
  end
  if not build.source then
    build.link = make_link(build.path)
    build.source = r.PCM_Source_CreateFromFileEx(build.link, true)
    build.length = build.source and r.GetMediaSourceLength(build.source) or 0
    build.is_unfinished = build.length > 0 and r.PCM_Source_BuildPeaks(build.source, 0) ~= 0
    if build.is_unfinished then
      return false
    end
  end
  if build.is_unfinished and not Helpers.build_peaks(build.source, seconds) then
    return false
  end
  keep_picture(build.path, read_columns(build.source, build.length))
  LoopBrowser.drop_wave()
  return true
end
