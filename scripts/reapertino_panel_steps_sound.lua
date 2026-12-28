-- The window of the step sequencer: what is heard while editing, the preview of the pattern, and
-- where the music is now.
--
-- Loaded by reapertino_panel_steps.lua, which hands over the table `panel`. Notes are written into
-- a small .mid file that the SWS extension plays through the instrument of the track (CF_Preview);
-- without SWS nothing is heard here.
local panel = ...
local r = reaper
local ui, engine, edit = panel.ui, panel.engine, panel.edit
local state, settings, sound = panel.state, panel.settings, panel.sound
local max, min = math.max, math.min

local FOLDER = r.GetResourcePath() .. "/Data/ReaPertino"
local FILES = 4 -- used in turn, so that a file is not written while it still plays
local NOTE_LENGTH = 360 -- of a single note, in ticks (960 = a quarter)
local NOTE_SECONDS = 0.6 -- after that its preview is closed
local NORMAL_BPM = 120
local LONGEST_PREVIEW = 122880 -- ticks, 32 bars: the pattern is repeated so often, or 32 times

local file_number = 0
local single_notes = {} -- that play now: {handle, till}
local preview = nil -- the pattern that plays by itself: {handle, bpm, take}

local function file_name(number)
  return FOLDER .. "/steps" .. number .. ".mid"
end

-- plays notes and controllers through the instrument of the track. They end by themselves, or with
-- the handle. -> handle, nil when nothing can be played
local function play(notes, controllers, length, bpm, loop)
  if not r.CF_CreatePreview or not state.track_exists() then
    return
  end
  r.RecursiveCreateDirectory(FOLDER, 0)
  file_number = (file_number + 1) % FILES
  local name = file_name(file_number)
  local file = io.open(name, "wb")
  if not file then
    return
  end
  file:write(edit.midi_file(notes, controllers, length, bpm))
  file:close()
  local source = r.PCM_Source_CreateFromFile(name)
  if not source then
    return
  end
  local handle = r.CF_CreatePreview(source)
  r.CF_Preview_SetOutputTrack(handle, 0, state.track)
  if loop then
    r.CF_Preview_SetValue(handle, "B_LOOP", 1)
  end
  r.CF_Preview_Play(handle)
  r.PCM_Source_Destroy(source)
  return handle
end

-- ---------------- Single notes ----------------

local function stop_single_notes()
  for _, note in ipairs(single_notes) do
    r.CF_Preview_Stop(note.handle)
  end
  single_notes = {}
end

function sound.close_finished_notes(time)
  for i = #single_notes, 1, -1 do
    if time > single_notes[i].till then
      r.CF_Preview_Stop(single_notes[i].handle)
      table.remove(single_notes, i)
    end
  end
end

-- plays step i of a row, without i the note of the row
function sound.play_step(row, i)
  if not settings.sound or state.is_playing() or preview or not row or row.kind ~= "note" then
    return
  end
  stop_single_notes()
  local note = {
    a = 0,
    b = NOTE_LENGTH,
    c = engine.channel(state.pattern, row) - 1,
    p = i and edit.step_pitch(row, i) or row.num,
    v = i and engine.get(row, i, "vel") or 100,
  }
  -- the file goes on after the note: a stop while it plays ends every note once more
  local handle = play({ note }, {}, 8 * engine.TICKS_PER_QUARTER, NORMAL_BPM)
  if handle then
    single_notes[1] = { handle = handle, till = r.time_precise() + NOTE_SECONDS }
  end
end

-- ---------------- The preview of the pattern ----------------

-- the tempo at a time, in quarters also in 7/8. Without a time: where the region begins
function sound.quarters_per_minute(time)
  if not time then
    time = 0
    if state.exists(state.item, "MediaItem*") then
      time = r.GetMediaItemInfo_Value(state.item, "D_POSITION")
    end
  end
  return (r.TimeMap2_timeToQN(0, time + 0.01) - r.TimeMap2_timeToQN(0, time)) * 6000
end

function sound.is_preview_on()
  return preview ~= nil
end

function sound.stop_preview()
  if preview then
    r.CF_Preview_Stop(preview.handle)
    preview = nil
    state.known_steps = {}
    ui.dirty = true
  end
end

-- position: where it begins, in seconds
local function start_preview(position)
  local once = engine.pattern_ticks(state.pattern)
  local times = max(1, min(32, LONGEST_PREVIEW // once))
  local length = times * once
  local notes, controllers = engine.make(state.pattern, {
    phase = 0,
    len = length,
    eff = engine.TICKS_PER_QUARTER,
    stop = length,
  })
  local bpm = sound.quarters_per_minute()
  local handle = play(notes, controllers, length, bpm, true)
  if not handle then
    ui.say("This needs the SWS extension.", true)
    return
  end
  if position then
    r.CF_Preview_SetValue(handle, "D_POSITION", position)
  end
  preview = { handle = handle, bpm = bpm, take = state.take }
  state.known_steps = {}
  ui.dirty = true
end

-- the pattern was changed while it plays: the new notes, from the same place on
function sound.restart_preview()
  if preview then
    local _, position = r.CF_Preview_GetValue(preview.handle, "D_POSITION")
    r.CF_Preview_Stop(preview.handle)
    preview = nil
    start_preview(position)
  end
end

function sound.toggle_preview()
  if preview then
    sound.stop_preview()
  elseif state.pattern then
    stop_single_notes()
    if state.is_playing() then
      r.OnStopButton()
    end
    start_preview()
  end
end

-- the preview ends with its region, and when REAPER plays
function sound.stop_preview_when_over()
  if
    preview
    and (
      preview.take ~= state.take
      or not state.pattern
      or state.is_playing()
      or not state.track_exists()
    )
  then
    sound.stop_preview()
  end
end

-- ---------------- Where the music is ----------------

-- A time of the project in ticks of a pattern, nil outside of its region. region: {item, take,
-- pattern, phase}
function sound.pattern_tick(region, time)
  local written = region.pattern.w
  local start = r.GetMediaItemInfo_Value(region.item, "D_POSITION")
  local stop = start + r.GetMediaItemInfo_Value(region.item, "D_LENGTH")
  if not written or time < start or time >= stop then
    return
  end
  local tick = r.MIDI_GetPPQPosFromProjTime(region.take, time)
  if tick >= written.len then
    tick = tick % written.len
  end
  return (tick + region.phase) * engine.TICKS_PER_QUARTER / written.eff
end

-- where in the pattern the music is now, in ticks. nil when it is somewhere else
function sound.position()
  if preview then
    local ok, seconds = r.CF_Preview_GetValue(preview.handle, "D_POSITION")
    if not ok then
      return
    end
    return seconds * preview.bpm * (engine.TICKS_PER_QUARTER // 60)
  end
  if state.is_playing() and state.pattern and state.exists(state.take, "MediaItem_Take*") then
    return sound.pattern_tick(state, r.GetPlayPosition())
  end
end

-- when the window closes
function sound.close()
  stop_single_notes()
  if preview then
    r.CF_Preview_Stop(preview.handle)
  end
  for number = 0, FILES - 1 do
    os.remove(file_name(number))
  end
end
