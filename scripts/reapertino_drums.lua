-- What Replace or Double Drum Track does, without the window: the hits of an audio track become
-- notes on a new instrument track below it. The window is reapertino_panel_drums.lua. The options
-- are those of Logic (User Guide, "Replace or double drum sounds").
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, max, min = math.floor, math.max, math.min

local L = dofile(HERE .. "reapertino_core.lua")
local Hits = dofile(HERE .. "reapertino_region_hits.lua")
local hidden_regions = dofile(HERE .. "reapertino_hidden_regions.lua")

local Drums = { core = L, Hits = Hits }

-- ---------------- Choices ----------------

-- {value, text, the note that Auto takes}
Drums.INSTRUMENTS = {
  { "kick", "Kick", 36 },
  { "snare", "Snare", 38 },
  { "tom", "Tom", 45 },
  { "other", "Other", 60 },
}
-- {low, high, step, normal}
Drums.THRESHOLD = { low = -60, high = 0, step = 1, normal = -24 } -- dB below the loudest hit
Drums.OFFSET = { low = -50, high = 50, step = 1, normal = 0 } -- milliseconds

local EXT_SECTION, EXT_KEY = "ReaPertino", "drums"
local AUTO = -1

function Drums.normal()
  return {
    instrument = "kick",
    mode = "replace", -- or "double"
    threshold = Drums.THRESHOLD.normal,
    note = AUTO,
    offset = Drums.OFFSET.normal,
  }
end

local function is_instrument(value)
  for _, instrument in ipairs(Drums.INSTRUMENTS) do
    if instrument[1] == value then
      return true
    end
  end
  return false
end

-- what was chosen last
function Drums.read()
  local options = Drums.normal()
  local text = r.GetExtState(EXT_SECTION, EXT_KEY)
  local instrument, mode, threshold, note, offset =
    text:match("^(%l+) (%l+) (%-?%d+) (%-?%d+) (%-?%d+)$")
  if not instrument or not is_instrument(instrument) then
    return options
  end
  options.instrument = instrument
  options.mode = mode == "double" and "double" or "replace"
  local limits = Drums.THRESHOLD
  options.threshold = max(limits.low, min(limits.high, tonumber(threshold)))
  options.note = max(AUTO, min(127, tonumber(note)))
  limits = Drums.OFFSET
  options.offset = max(limits.low, min(limits.high, tonumber(offset)))
  return options
end

function Drums.write(options)
  local text = ("%s %s %d %d %d"):format(
    options.instrument,
    options.mode,
    floor(options.threshold),
    floor(options.note),
    floor(options.offset)
  )
  r.SetExtState(EXT_SECTION, EXT_KEY, text, true)
end

local function chosen_instrument(options)
  for _, instrument in ipairs(Drums.INSTRUMENTS) do
    if instrument[1] == options.instrument then
      return instrument
    end
  end
end

-- the note that sounds: 0 to 127
function Drums.note(options)
  return options.note == AUTO and chosen_instrument(options)[3] or options.note
end

-- ---------------- What is selected ----------------

-- not muted, not locked, and on a lane that plays
local function is_taken(item)
  local MUTED, LOCKED = "B_MUTE", 1
  return r.GetMediaItemInfo_Value(item, MUTED) == 0
    and floor(r.GetMediaItemInfo_Value(item, "C_LOCK")) & LOCKED == 0
    and hidden_regions.is_heard(item)
end

-- {track, items = its audio regions, those that are muted or locked stay out}, or nil and why
function Drums.look()
  local track = r.GetSelectedTrack(0, 0)
  if not track then
    return nil, "Select an audio track with drums"
  end
  local items = {}
  for i = 0, r.CountTrackMediaItems(track) - 1 do
    local item = r.GetTrackMediaItem(track, i)
    local take = r.GetActiveTake(item)
    if take and not r.TakeIsMIDI(take) and is_taken(item) then
      items[#items + 1] = item
    end
  end
  if #items == 0 then
    return nil, "There are no audio regions on the selected track"
  end
  return { track = track, items = items }
end

-- ---------------- Hits ----------------

local SAME_HIT = 0.012 -- seconds: two regions that overlap have the same one
local LOWEST_VELOCITY = 1

local function loudest_of(hits)
  local loudest = -math.huge
  for _, list in ipairs(hits) do
    for _, hit in ipairs(list) do
      loudest = max(loudest, hit.loud)
    end
  end
  return loudest
end

-- The hits that count: for each region a list {{time, velocity}, ...}, and how many in all. Of two
-- regions with the same hit the first one gets it, as loud as it is in the louder one.
-- hits: listener.hits, see reapertino_region_hits.lua. The loudest one gets the velocity 127. Half
-- as many decibels as the ear hears are left to the instrument, as with most samplers: 12 dB
-- softer is half the velocity
function Drums.pick(hits, options)
  local loudest = loudest_of(hits)
  local all, count = {}, 0
  -- the hits so far, in boxes as long as SAME_HIT: the same one lies in the same box or beside it
  local boxes = {}
  local function same_hit(time)
    local box = floor(time / SAME_HIT)
    local nearest, distance = nil, SAME_HIT
    for near = box - 1, box + 1 do
      local other = boxes[near]
      if other and math.abs(time - other.time) <= distance then
        nearest, distance = other, math.abs(time - other.time)
      end
    end
    return nearest
  end
  for i, list in ipairs(hits) do
    local picked = {}
    for _, hit in ipairs(list) do
      local below = hit.loud - loudest
      if below >= options.threshold then
        local velocity = max(LOWEST_VELOCITY, floor(127 * 10 ^ (below / 40) + 0.5))
        local same = same_hit(hit.time)
        if same then
          same.velocity = max(same.velocity, velocity)
        else
          local new_hit = { time = hit.time, velocity = velocity }
          boxes[floor(hit.time / SAME_HIT)] = new_hit
          picked[#picked + 1] = new_hit
        end
      end
    end
    count = count + #picked
    all[i] = picked
  end
  return all, count
end

-- ---------------- Doing it ----------------

local NOTE_LENGTH = 0.1 -- seconds
local SHORTEST_NOTE = 0.005

-- one MIDI region for the hits of an audio region, as long as that one
local function add_region(track, item, picked, options)
  local start = r.GetMediaItemInfo_Value(item, "D_POSITION")
  local stop = start + r.GetMediaItemInfo_Value(item, "D_LENGTH")
  local shift = options.offset / 1000
  local notes = {}
  for i, hit in ipairs(picked) do
    local next_hit = picked[i + 1]
    local from = max(0, hit.time + shift)
    local to = from + NOTE_LENGTH
    if next_hit then
      to = min(to, max(from + SHORTEST_NOTE, next_hit.time + shift))
    end
    notes[i] = { from = from, to = to, velocity = hit.velocity }
  end
  -- the offset may move the first or the last note out of it
  start = min(start, notes[1].from)
  stop = max(stop, notes[#notes].from + SHORTEST_NOTE)

  local new_item = r.CreateNewMIDIItemInProj(track, start, stop, false)
  local take = r.GetActiveTake(new_item)
  r.SetMediaItemInfo_Value(new_item, "B_LOOPSRC", 0)
  local name = r.GetTakeName(r.GetActiveTake(item)):gsub("%.%w+$", "")
  r.GetSetMediaItemTakeInfo_String(take, "P_NAME", name, true)
  local pitch = Drums.note(options)
  for _, note in ipairs(notes) do
    local from = r.MIDI_GetPPQPosFromProjTime(take, note.from)
    local to = r.MIDI_GetPPQPosFromProjTime(take, min(stop, note.to))
    r.MIDI_InsertNote(take, false, false, from, to, 0, pitch, note.velocity, true)
  end
  r.MIDI_Sort(take)
  return new_item
end

-- selection: see Drums.look. hits: as in Drums.pick. -> true when there were hits
function Drums.go(selection, hits, options)
  local all, count = Drums.pick(hits, options)
  if count == 0 then
    return false
  end
  local is_replacement = options.mode == "replace"
  L.edit(is_replacement and "Replace drum track" or "Double drum track", function()
    local track = L.add_track("inst", selection.track)
    local _, name = r.GetTrackName(selection.track)
    local instrument = chosen_instrument(options)[2]
    r.GetSetMediaTrackInfo_String(track, "P_NAME", name .. " " .. instrument, true)
    for _, delay in ipairs({ "I_PLAY_OFFSET_FLAG", "D_PLAY_OFFSET" }) do
      local value = r.GetMediaTrackInfo_Value(selection.track, delay)
      r.SetMediaTrackInfo_Value(track, delay, value)
    end
    r.SelectAllMediaItems(0, false)
    for i, item in ipairs(selection.items) do
      if #all[i] > 0 then
        r.SetMediaItemSelected(add_region(track, item, all[i], options), true)
      end
      -- nothing replaces a region that could not be heard
      if is_replacement and not hits[i].fault then
        r.SetMediaItemInfo_Value(item, "B_MUTE", 1)
      end
    end
    r.UpdateArrange()
  end)
  return true
end

return Drums
