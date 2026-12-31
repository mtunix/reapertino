-- Ends the notes of our MIDI effects (effects/reapertino_arpeggiator.jsfx and the others) when one of
-- them is bypassed while it plays. REAPER tells neither the effect nor the instrument behind it, so the
-- last note would sound for ever.
--
-- The effects count in shared memory how often they were asked for sound, and how many notes they have
-- sounding (life_tell in effects/reapertino_midi_notes.jsfx-inc). When one stands still with notes, and
-- there is a bypassed effect of ours, that one is switched on for a moment with the order to end its
-- notes, and off again. The helper reapertino_control_bar_state.lua calls this file about 30 times a
-- second.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local Analyzer = dofile(HERE .. "reapertino_analyzer.lua")

-- as in effects/reapertino_midi_notes.jsfx-inc
local MEMORY = "ReaPertinoMidi"
local COUNT, FIRST, WIDTH, PLACES = 0, 16, 4, 4096
local BLOCKS, NOTES, ORDER = 0, 1, 2
local BE_QUIET = 1

local PAUSE_BETWEEN_LOOKS = 0.15 -- seconds. Much longer than a block of sound
local LONGEST_WAIT = 0.5 -- for the effect to end its notes

local blocks_seen = {} -- number of the effect -> its count at the last look
local answered = {} -- number -> the count at which it was found standing still
local next_look = 0
local woken -- {numbers, effects = {{track, guid}}, until}: those that are on for a moment

local function read(number, what)
  return r.gmem_read(FIRST + number * WIDTH + what)
end

local function is_bypassed_effect_of_ours(track, index)
  if r.TrackFX_GetEnabled(track, index) or r.TrackFX_GetOffline(track, index) then
    return false
  end
  local ok, ident = r.TrackFX_GetNamedConfigParm(track, index, "fx_ident")
  return ok
    and ident:lower():find("reapertino[/\\]reapertino_") ~= nil
    and not Analyzer.is_analyzer(ident)
end

local function bypassed_effects()
  local found = {}
  for i = 0, r.CountTracks(0) - 1 do
    local track = r.GetTrack(0, i)
    for index = 0, r.TrackFX_GetCount(track) - 1 do
      if is_bypassed_effect_of_ours(track, index) then
        found[#found + 1] = { track = track, guid = r.TrackFX_GetFXGUID(track, index) }
      end
    end
  end
  return found
end

-- the place of an effect may have changed in the meantime
local function switch(effect, on)
  if not r.ValidatePtr2(0, effect.track, "MediaTrack*") then
    return
  end
  for index = 0, r.TrackFX_GetCount(effect.track) - 1 do
    if r.TrackFX_GetFXGUID(effect.track, index) == effect.guid then
      r.TrackFX_SetEnabled(effect.track, index, on)
    end
  end
end

-- the numbers of the effects that have notes sounding and got no block since the last look
local function standing_still()
  local still = {}
  local count = math.min(r.gmem_read(COUNT), PLACES)
  for number = 0, count - 1 do
    local blocks = read(number, BLOCKS)
    if blocks == blocks_seen[number] and read(number, NOTES) > 0 and answered[number] ~= blocks then
      answered[number] = blocks
      still[#still + 1] = number
    end
    blocks_seen[number] = blocks
  end
  return still
end

local function order(numbers, value)
  for _, number in ipairs(numbers) do
    r.gmem_write(FIRST + number * WIDTH + ORDER, value)
  end
end

local function wake(now)
  local numbers = standing_still()
  if #numbers == 0 then
    return
  end
  local effects = bypassed_effects()
  if #effects == 0 then
    return
  end
  order(numbers, BE_QUIET)
  for _, effect in ipairs(effects) do
    switch(effect, true)
  end
  woken = { numbers = numbers, effects = effects, wait_until = now + LONGEST_WAIT }
end

local function sleep_again(now)
  local notes = 0
  for _, number in ipairs(woken.numbers) do
    notes = notes + read(number, NOTES)
  end
  if notes > 0 and now < woken.wait_until then
    return
  end
  for _, effect in ipairs(woken.effects) do
    switch(effect, false)
  end
  order(woken.numbers, 0)
  woken = nil
end

return function(now)
  if not woken and now < next_look then
    return
  end
  -- the memory belongs to the script, and other parts of it may use another one
  local memory_before = r.gmem_attach(MEMORY)
  if woken then
    sleep_again(now)
  else
    next_look = now + PAUSE_BETWEEN_LOOKS
    wake(now)
  end
  if type(memory_before) == "string" and memory_before ~= "" then
    r.gmem_attach(memory_before)
  end
end
