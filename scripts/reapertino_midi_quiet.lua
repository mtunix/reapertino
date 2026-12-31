-- Ends the notes of our MIDI effects (effects/reapertino_arpeggiator.jsfx and the others) when one of
-- them is bypassed while it plays. REAPER tells neither the effect nor the instrument behind it, so the
-- last note would sound for ever.
--
-- The effects count in shared memory how often they were asked for sound, and how many notes they have
-- sounding (life_tell in effects/reapertino_midi_notes.jsfx-inc). When one of ours was bypassed, and one
-- stands still with notes, the bypassed one is switched on for a moment with the order to end its
-- notes, and off again. The helper reapertino_control_bar_state.lua calls this file about 30 times a
-- second.
local r = reaper

-- as in effects/reapertino_midi_notes.jsfx-inc
local MEMORY = "ReaPertinoMidi"
local COUNT, FIRST, WIDTH, PLACES = 0, 16, 4, 4096
local BLOCKS, NOTES, ORDER = 0, 1, 2
local BE_QUIET = 1

local PAUSED = 2 -- bit of GetPlayState
local PAUSE_BETWEEN_LOOKS = 0.15 -- seconds. Much longer than a block of sound
local LOOKS = 4 -- so often a bypassed effect is looked at: the first two only show whether it stands still
local LONGEST_WAIT = 0.4 -- seconds until the effect has ended its notes. REAPER works ahead a bit
local INPUT_EFFECTS = 0x1000000 -- REAPER counts the effects at the input of a track from here on
local EFFECTS = { "arpeggiator", "chord_trigger", "transposer", "velocity" }

local project, state_seen -- when bypassed was read
local bypassed = {} -- id of an effect -> {track, guid}: all that are bypassed
local fresh, looks_left = {}, 0 -- those among them that were bypassed just now
local blocks_seen = {} -- number of the effect -> its count at the last look
local next_look = 0

local function read(number, what)
  return r.gmem_read(FIRST + number * WIDTH + what)
end

local function is_bypassed_effect_of_ours(track, index)
  if r.TrackFX_GetEnabled(track, index) or r.TrackFX_GetOffline(track, index) then
    return false
  end
  local ok, ident = r.TrackFX_GetNamedConfigParm(track, index, "fx_ident")
  local name = ok and ident:lower():match("reapertino[/\\]reapertino_([%w_]+)%.jsfx")
  for _, ours in ipairs(EFFECTS) do
    if name == ours then
      return true
    end
  end
  return false
end

-- calls fn(index) for each effect of a track, those at its input too
local function each_effect(track, fn)
  for index = 0, r.TrackFX_GetCount(track) - 1 do
    fn(index)
  end
  for index = 0, r.TrackFX_GetRecCount(track) - 1 do
    fn(INPUT_EFFECTS + index)
  end
end

local function read_bypassed()
  local found = {}
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    each_effect(track, function(index)
      if is_bypassed_effect_of_ours(track, index) then
        local guid = r.TrackFX_GetFXGUID(track, index)
        found[r.GetTrackGUID(track) .. guid] = { track = track, guid = guid }
      end
    end)
  end
  return found
end

-- Which ones were bypassed since the last look? Those that were it before stay as they are
local function look_for_fresh()
  local current, state = r.EnumProjects(-1), r.GetProjectStateChangeCount(0)
  if current == project and state == state_seen then
    return
  end
  local found = read_bypassed()
  if current ~= project then
    fresh = {}
  else
    for id, effect in pairs(found) do
      if not bypassed[id] then
        fresh[id], looks_left = effect, LOOKS
      end
    end
    for id in pairs(fresh) do
      fresh[id] = found[id]
    end
  end
  project, state_seen, bypassed = current, state, found
end

-- the place of an effect may have changed in the meantime
local function switch(effect, on)
  if not r.ValidatePtr2(0, effect.track, "MediaTrack*") then
    return
  end
  each_effect(effect.track, function(index)
    if r.TrackFX_GetFXGUID(effect.track, index) == effect.guid then
      r.TrackFX_SetEnabled(effect.track, index, on)
    end
  end)
end

-- the numbers of the effects that got no block since the last look, and whether one of them has notes
-- sounding
local function standing_still()
  local still, has_notes = {}, false
  local count = math.min(r.gmem_read(COUNT), PLACES)
  for number = 0, count - 1 do
    local blocks = read(number, BLOCKS)
    if blocks == blocks_seen[number] then
      still[#still + 1] = number
      has_notes = has_notes or read(number, NOTES) > 0
    end
    blocks_seen[number] = blocks
  end
  return still, has_notes
end

local function order(numbers, value)
  for _, number in ipairs(numbers) do
    r.gmem_write(FIRST + number * WIDTH + ORDER, value)
  end
end

-- so many of them have got a block in the meantime
local function count_awake(numbers)
  local count = 0
  for _, number in ipairs(numbers) do
    if read(number, BLOCKS) ~= blocks_seen[number] then
      count = count + 1
    end
  end
  return count
end

-- All in one go, REAPER waits for that moment: on and off in two rounds would be two undo steps
local function end_notes(numbers)
  local wanted = 0
  -- nobody knows which number belongs to which effect. So all that stand still get the order
  order(numbers, BE_QUIET)
  r.Undo_BeginBlock2(0)
  for _, effect in pairs(fresh) do
    switch(effect, true)
    wanted = wanted + 1
  end
  local wait_until = r.time_precise() + LONGEST_WAIT
  repeat
    local is_done = count_awake(numbers) >= wanted
  until is_done or r.time_precise() > wait_until
  for _, effect in pairs(fresh) do
    switch(effect, false)
  end
  r.Undo_EndBlock2(0, "", 0)
  order(numbers, 0)
end

local function look()
  if r.gmem_read(COUNT) == 0 then
    return
  end
  look_for_fresh()
  -- REAPER asks no effect for sound in a pause, so the notes can only be ended after it
  if not next(fresh) or r.GetPlayState() & PAUSED ~= 0 then
    return
  end
  local numbers, has_notes = standing_still()
  looks_left = looks_left - 1
  if has_notes then
    end_notes(numbers)
  end
  if has_notes or looks_left <= 0 then
    fresh, blocks_seen = {}, {}
  end
end

return function(now)
  if now < next_look then
    return
  end
  next_look = now + PAUSE_BETWEEN_LOOKS
  -- the memory belongs to the script, and other parts of it may use another one
  local memory_before = r.gmem_attach(MEMORY)
  look()
  if type(memory_before) == "string" and memory_before ~= "" then
    r.gmem_attach(memory_before)
  end
end
