-- Reads a region. A part of reapertino_pitch_region.lua, which says what a region is made of.
local part, E, F = ... -- gives another part; the engine for the pitch, and the one for the timing
local find, sources = part("region_find"), part("region_source")
local r = reaper
local read = {}
local floor, abs = math.floor, math.abs
local is_alive = find.is_alive

local SHORTEST = 0.02 -- seconds
-- seconds beyond the source: less is not a loop that goes round
local EDGE = 0.001
-- a region that was moved by less has not changed
local SAME, SAME_RATE = 1e-6, 1e-9
local GREY = { 150, 150, 150 }

-- the parts of a doc that say where in the project a time of the source is heard. In a loop the file
-- goes on behind its end: the second round begins at its length
local function add_times(doc)
  doc.now, doc.bad = F.markers(doc.tk, doc.len * doc.rate)
  function doc.place(time)
    return F.source_at(doc.now, doc.start, (time - doc.pos) * doc.rate)
  end
  function doc.time(source_time)
    return doc.pos + F.place_of(doc.now, doc.start, source_time) / doc.rate
  end
  function doc.fold(source_time)
    return doc.loop and source_time % doc.size or source_time
  end
  -- from where to where a note is heard. The file of a loop may go on beside it, and its notes too
  function doc.heard(note)
    if doc.loop then
      return math.max(0, note.a), math.min(doc.size, note.b)
    end
    return note.a, note.b
  end
  doc.from, doc.to = doc.place(doc.pos), doc.place(doc.pos + doc.len)
  if doc.to < doc.from then
    doc.from, doc.to = doc.to, doc.from
  end
  doc.rounds = { 0 }
  if doc.loop then
    doc.rounds = {}
    for k = floor(doc.from / doc.size), floor((doc.to - 1e-9) / doc.size) do
      doc.rounds[#doc.rounds + 1] = k * doc.size
    end
  end
end

-- The region was transposed since the notes were remembered. What was meant is transposed as well: the
-- singer is flat by another amount now, and the scale moves by whole semitones. So it goes on sounding
-- as it does
local function transpose(doc, semitones)
  for _, note in ipairs(doc.notes) do
    note.p = note.p + semitones
    note.to = note.to and note.to + semitones
  end
  local set, shift = doc.set, semitones
  if set.tune ~= 0 then
    local tune = set.tune + semitones * 100
    tune = tune - 100 * floor(tune / 100 + 0.5)
    if abs(tune) < 0.01 then
      tune = 0
    end
    shift = semitones - (tune - set.tune) / 100
    set.tune = tune
  end
  set.root = (set.root + floor(shift + 0.5)) % 12
end

-- What the take remembers goes into doc: text, set, notes, strange. False: it is from a newer version
local function recall(doc)
  local _, memory = r.GetSetMediaItemTakeInfo_String(doc.tk, sources.MEMORY, "", false)
  doc.text = memory ~= "" and memory or nil
  local old_tune, text = memory:match("^tune=([^|]*)|(.*)$")
  local old_part, rest = (text or ""):match("^part=([^|]*)|(.*)$")
  local saved, is_newer = E.parse(rest or text or "")
  if is_newer then
    return false
  end
  doc.set = saved and saved.set or E.defaults()
  doc.notes = saved and saved.notes
  if doc.notes and old_part then
    local old = sources.part_of_text(old_part)
    if old then
      doc.notes = sources.carry_notes(doc.notes, old, doc.part)
      doc.strange = not doc.notes
    end
  end
  local semitones = doc.tune - (tonumber(old_tune) or doc.tune)
  if doc.notes and abs(semitones) > 1e-6 then
    transpose(doc, semitones)
  end
  return true
end

-- a region as a doc, or nil and why it cannot be read
function read.region(item)
  if not is_alive(item, "MediaItem*") then
    return nil, "The region is not there any more."
  end
  local take = r.GetActiveTake(item)
  if not take or r.TakeIsMIDI(take) then
    return nil, "Flex Pitch works with audio regions."
  end
  local source = r.GetMediaItemTake_Source(take)
  local size, is_in_beats = 0, false
  if source then
    size, is_in_beats = r.GetMediaSourceLength(source)
  end
  if is_in_beats or not size or size <= 0 or r.GetMediaSourceNumChannels(source) < 1 then
    return nil, "The audio file of this region cannot be read."
  end
  local doc = {
    it = item,
    tk = take,
    src = source,
    size = size,
    channels = F.channels_of(take),
    pos = r.GetMediaItemInfo_Value(item, "D_POSITION"),
    len = r.GetMediaItemInfo_Value(item, "D_LENGTH"),
    rate = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE"),
    start = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"),
  }
  if doc.len <= SHORTEST then
    return nil, "This region is too short."
  end
  add_times(doc)
  -- only now it is known which part of the source is played
  local is_looped = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 1
  doc.loop = is_looped and (doc.from < -EDGE or doc.to > size + EDGE)
  add_times(doc)
  if doc.bad then
    return nil,
      "The stretch markers of this region play it backwards. Flex Pitch cannot work with it."
  end
  doc.tune = r.GetMediaItemTakeInfo_Value(take, "D_PITCH")
  if r.GetMediaItemTakeInfo_Value(take, "B_PPITCH") == 0 then
    doc.tune = doc.tune + 12 * math.log(doc.rate, 2) -- a slower take sounds lower
  end
  doc.part = sources.part(source)
  if not recall(doc) then
    return nil, "Flex Pitch was used here with a newer version of ReaPertino."
  end
  return doc
end

-- ---------------- Questions about it ----------------
-- is the region still there, with the same take?
function read.is_there(doc)
  if not doc then
    return false
  end
  return is_alive(doc.it, "MediaItem*")
      and is_alive(doc.tk, "MediaItem_Take*")
      and r.GetActiveTake(doc.it) == doc.tk
    or false
end

-- its name without the ending of the file, or that of its track
function read.name(doc)
  local name = r.GetTakeName(doc.tk)
  if name == "" then
    local _, track_name = r.GetTrackName(r.GetMediaItemTrack(doc.it))
    name = track_name
  end
  return (name:gsub("%.%w%w%w%w?$", ""))
end

function read.colour(doc)
  local native = r.GetDisplayedMediaItemColor2(doc.it, doc.tk) & 0xFFFFFF
  local colour = { r.ColorFromNative(native) }
  if colour[1] + colour[2] + colour[3] == 0 then
    colour = GREY
  end
  return colour
end

-- the curve of the ear as this region is heard, transposed
function read.track(doc, track)
  if abs(doc.tune) < 1e-6 then
    return track
  end
  local pitches = {}
  for i = 1, track.n do
    pitches[i] = track.p[i] and track.p[i] + doc.tune
  end
  return { t0 = track.t0, dt = track.dt, n = track.n, p = pitches, c = track.c, e = track.e }
end

local function has_changed(doc)
  local function item_moved(name, value)
    return abs(r.GetMediaItemInfo_Value(doc.it, name) - value) > SAME
  end
  local function take_differs(name, value, limit)
    return abs(r.GetMediaItemTakeInfo_Value(doc.tk, name) - value) > limit
  end
  return item_moved("D_POSITION", doc.pos)
    or item_moved("D_LENGTH", doc.len)
    or take_differs("D_PLAYRATE", doc.rate, SAME_RATE)
    or take_differs("D_STARTOFFS", doc.start, SAME)
end

-- why it cannot be changed, a sentence; nil: it can
function read.blocked(doc)
  if not read.is_there(doc) then
    return "The region is not there any more."
  end
  if find.are_all_locked() then
    return "Regions are locked in REAPER's lock settings."
  end
  if r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(doc.it), "I_FREEZECOUNT") > 0 then
    return "This track is frozen. Unfreeze it first."
  end
  local LOCKED = 1
  if floor(r.GetMediaItemInfo_Value(doc.it, "C_LOCK")) & LOCKED ~= 0 then
    return "This region is locked. Unlock it first."
  end
  if has_changed(doc) then
    return "The region has changed meanwhile. Try again."
  end
end

return read
