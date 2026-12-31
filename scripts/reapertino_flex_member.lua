-- One region as Flex sees it: what it is now, and what Flex remembers about it. A part of the Flex
-- engine (reapertino_flex_engine.lua), which puts several of them together to a document.
--
-- A member is a table:
--
--   it, tk, src     the region (item), its take, the audio source
--   source_length   seconds of the source
--   channels        the channels of it that are played, nil: all (see maps.channels_of)
--   pos, len        position and length in the project, seconds
--   speed, start    play rate and start offset of the take now
--   flags, fade     I_STRETCHFLAGS and F_STRETCHFADESIZE now
--   loop            true: the source is repeated
--   now             its stretch markers now, a map (see reapertino_flex_maps.lua)
--   broken          true: they have to be written again, whatever they are
--   text, memory    what Flex remembers: the text in the take, and as a table
--
--   base, off       where things sound without Flex: a map, and the source at the place 0 for a map
--                   without markers
--   rate, scale     the play rate that belongs to the base, and places now for each of its places
--   before_flex     the region before Flex, when that is not the base (see reapertino_flex_follow.lua)
--   is_bent         the markers of Flex move something
--
--   flags_before    the stretch mode without Flex; flags_bent: the one for when the region is bent,
--                   nil when nobody has chosen one yet
--   fade_before     the crossfade at the markers without Flex; fade_is_chosen: the user has set one
--                   of his own after Flex, that stays
--   added           true: it came in by itself, because it was flexed together with a selected one
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local memory = part("memory")
local member = {}
local floor, abs = math.floor, math.abs

-- The crossfade at the markers for a held sound, in seconds: a bass, keys, strings. Between the two
-- markers of an attack REAPER's short one makes the pitch wobble. Drums keep the short one
member.HELD_FADE = 0.025

-- ---------------- Stretch modes ----------------
-- The sound of a region is one of REAPER's stretch modes. In the order of the menu, with the bits
-- that say so in I_STRETCHFLAGS
member.SOUNDS = {
  { "precise", 5 },
  { "default", 0 },
  { "balanced", 1 },
  { "tonal", 2 },
  { "rhythmic", 4 },
}
local STRETCH_MODE = 7 -- all of these bits
local SOUND_OF_BITS = {
  [0] = "default",
  [1] = "balanced",
  [2] = "tonal",
  [3] = "tonal",
  [4] = "rhythmic",
  [5] = "precise",
  [6] = "default",
  [7] = "default",
}

function member.sound_of_flags(flags)
  return SOUND_OF_BITS[flags & STRETCH_MODE]
end

-- has somebody chosen one?
function member.has_stretch_mode(m)
  return m.flags & STRETCH_MODE ~= 0
end

-- I_STRETCHFLAGS for the bent regions of a document. A sound that is there stays, until another one
-- is chosen for all
function member.flags_for(m, doc)
  local sound, bits = doc.set.sound, 0
  for _, one in ipairs(member.SOUNDS) do
    if one[1] == sound then
      bits = one[2]
    end
  end
  local flags = m.flags_bent
  if flags and (sound == doc.sound or member.sound_of_flags(flags) == sound) then
    bits = flags & STRETCH_MODE
  end
  return m.flags & ~STRETCH_MODE | bits
end

-- ---------------- Regions ----------------

-- a GUID, only its letters and digits
local function plain(guid)
  return (guid:gsub("%W", ""))
end

function member.item_guid(item)
  local _, guid = r.GetSetMediaItemInfo_String(item, "GUID", "", false)
  return plain(guid)
end

function member.track_guid(track)
  return plain(r.GetTrackGUID(track))
end

-- why this region cannot be flexed, or nil
function member.why_not(item)
  local take = r.GetActiveTake(item)
  if not take then
    return "This region is empty."
  end
  if r.TakeIsMIDI(take) then
    return "This is a MIDI region. Flex works with audio regions."
  end
  local source = r.GetMediaItemTake_Source(take)
  if not source then
    return "This region has no audio file."
  end
  local length, in_quarters = r.GetMediaSourceLength(source)
  if in_quarters then
    return "Flex works with audio regions only."
  end
  if not length or length <= 0 or r.GetMediaSourceNumChannels(source) < 1 then
    return "The audio file of this region cannot be read."
  end
  if r.GetMediaItemInfo_Value(item, "D_LENGTH") <= 0.001 then
    return "This region is too short."
  end
end

-- is it still where and what it was when it was loaded?
function member.is_unchanged(m)
  local take = m.tk
  return abs(r.GetMediaItemInfo_Value(m.it, "D_POSITION") - m.pos) <= maps.SAME
    and abs(r.GetMediaItemInfo_Value(m.it, "D_LENGTH") - m.len) <= maps.SAME
    and abs(r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE") - m.speed) <= 1e-9
    and abs(r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS") - m.start) <= maps.SAME
    and maps.are_equal(m.now, (maps.read_take(take, m.len * m.speed)))
end

-- The stretch mode. When somebody chose another one after Flex, it is his
local function judge_stretch_mode(m)
  local then_ = m.memory
  local is_ours = then_ and (not then_.mode or then_.mode == m.flags)
  m.flags_before = is_ours and then_.flags or m.flags
  if is_ours and then_.play then
    m.flags_bent = then_.play
  elseif then_ or member.has_stretch_mode(m) then
    m.flags_bent = m.flags
  end
end

-- The crossfade at the markers, in the same way
local function judge_fade(m)
  local before = m.memory and m.memory.fade
  m.fade_is_chosen = false
  if before then
    m.fade_is_chosen = before < 0 or abs(m.fade - member.HELD_FADE) > 1e-6
  end
  m.fade_before = before and not m.fade_is_chosen and before or m.fade
end

-- a region as it stands in the project, or nil and why it cannot be flexed
function member.load(item)
  local why = member.why_not(item)
  if why then
    return nil, why
  end
  local take = r.GetActiveTake(item)
  local source = r.GetMediaItemTake_Source(take)
  local speed = r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE")
  local m = {
    it = item,
    tk = take,
    src = source,
    source_length = r.GetMediaSourceLength(source),
    channels = maps.channels_of(take),
    pos = r.GetMediaItemInfo_Value(item, "D_POSITION"),
    len = r.GetMediaItemInfo_Value(item, "D_LENGTH"),
    loop = r.GetMediaItemInfo_Value(item, "B_LOOPSRC") == 1,
    speed = speed,
    rate = speed,
    scale = 1,
    start = r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"),
    flags = floor(r.GetMediaItemTakeInfo_Value(take, "I_STRETCHFLAGS")),
    fade = r.GetMediaItemTakeInfo_Value(take, "F_STRETCHFADESIZE"),
  }
  local backwards, newer
  m.now, backwards, m.broken = maps.read_take(take, m.len * m.speed)
  m.text = memory.text_in(take)
  m.memory, newer = memory.parse(m.text)
  if newer then
    return nil, "This region was flexed with a newer version of ReaPertino."
  end
  if backwards then
    if not m.memory then
      return nil,
        "The stretch markers of this region play it backwards. Flex cannot work with them."
    end
    -- somebody did that to our markers: a change like any other, or not even Remove Flex could help
    m.broken = true
  end
  judge_stretch_mode(m)
  judge_fade(m)
  return m
end

-- writes what Flex remembers about it, see reapertino_flex_memory.lua
function member.remember(m, values, hand_place, hit_place)
  m.text = memory.write(m.tk, values, hand_place, hit_place)
  m.memory = memory.parse(m.text)
end

function member.forget(m)
  memory.erase(m.tk)
  m.text, m.memory = "", nil
end

-- ---------------- Project time and source ----------------
-- project time in the base -> seconds in the source
function member.source_at(m, time)
  return maps.source_at(m.base, m.off, (time - m.pos) * m.rate)
end

-- and back
function member.time_of(m, source)
  return m.pos + maps.place_of(m.base, m.off, source) / m.rate
end

return member
