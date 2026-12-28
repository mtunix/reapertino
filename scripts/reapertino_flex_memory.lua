-- The memory of Flex: what the user asked for and what was written, as a text in each take
-- (P_EXT:reapertino_flex). It goes along with undo, copies and splits. This file turns it into a
-- table and back, and knows the settings with their limits. A part of the Flex engine
-- (reapertino_flex_engine.lua).
--
-- The text has these fields, with | between them:
--
--   1          the version of this format
--   settings   on=yes;quantize=no;grid=1/16; and so on, see SETTINGS
--   hand       what was done by hand: t:to:marks, ... (to is - when it was not moved)
--   base       the markers before Flex, as a map (see reapertino_flex_maps.lua)
--   written    the markers of Flex
--   edges      the edges of the plan: before:after:before:after
--   numbers    name=value;... see below
--   beats      the tempo under the region when it was written, as a map from places to quarters.
--              With it a tempo change is told from a change by somebody else
--   pins       where edges were before the region was pulled out: {in the base, in the plan, side}
--   first      the region before Flex, when that is not the base: offset;speed;map (before_flex)
--   hits       what the ear found, for the whole set. So a region that is alone later, or a later
--              version with another ear, still has the same plan
--
-- The numbers:
--
--   off, scale     of the base: source at the place 0, places now for each place in the base
--   gap, behind    the smallest distance of two points, what is not stretched behind an attack.
--                  In seconds and in quarters
--   pos, len, start  the region when it was written: position, length in places, start offset
--   flags, mode, play  I_STRETCHFLAGS: before Flex, as written, and for a region that is bent
--   fade           the crossfade at the markers before Flex; -1: the user has chosen another one
--   ring           1: a held sound, 0: not
--   me, track, id  the GUIDs of the region and its track, and a name for the set
--   of, ends       of the whole set: how many regions, and its edges like `edges`
--   cut            which edges are cuts: 1 the left one, 2 the right one, 3 both
--   part           when it was a part of a plan already: the edges of that part, and its cuts
--
-- All places are seconds from the beginning of the region times the play rate of the take, as
-- REAPER counts its stretch markers. So they still fit after trimming, splitting, moving, another
-- speed or another tempo.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local grid = part("grid")
local memory = {}
local floor, max, min, abs = math.floor, math.max, math.min, math.abs

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

local KEY = "P_EXT:reapertino_flex"
local VERSION = 1
-- so many texts are kept as tables, because the same regions are read again and again
local MOST_PARSED = 200

-- ---------------- Settings ----------------
-- for a region that Flex touches for the first time and whose sound nobody has chosen: nearest to
-- the original in all measurements, see flex.md
memory.BEST_SOUND = "precise"

function memory.defaults()
  return {
    on = true, -- false: the base sounds, the settings stay
    quantize = false, -- false: only what was done by hand
    grid = "1/16",
    swing = 50, -- %
    strength = 100, -- %
    leave = 5, -- ms: a hit that close to its goal stays where it is
    sense = 50, -- 0 to 100: more or fewer hits
    feel = false, -- true: beats that are always late or early stay so
    sound = memory.BEST_SOUND, -- the stretch mode, see SOUNDS in reapertino_flex_engine.lua
  }
end

-- in the order in which they stand in the text. The sound is not in it, it stands in the take itself
local SETTINGS = { "on", "quantize", "grid", "swing", "strength", "leave", "sense", "feel" }
local IS_SWITCH = { on = true, quantize = true, feel = true }
local LIMITS = { swing = { 50, 75 }, strength = { 0, 100 }, leave = { 0, 60 }, sense = { 0, 100 } }

-- ---------------- Table to text ----------------
-- a number so that it comes back exactly
local function exact(v)
  if v == floor(v) and abs(v) < 1e15 then
    return ("%d"):format(v)
  end
  return ("%.17g"):format(v)
end

-- a number to a billionth, without zeros at its end
local function short(v)
  return (("%.9f"):format(v):gsub("%.?0+$", ""))
end
memory.short = short

local function map_to_text(map, format)
  local words = {}
  for i, marker in ipairs(map) do
    words[i] = format(marker[PLACE]) .. ":" .. format(marker[SOURCE])
    if marker[SLOPE] ~= 0 then
      words[i] = words[i] .. ":" .. format(marker[SLOPE])
    end
  end
  return table.concat(words, ",")
end

function memory.settings_to_text(set)
  local words = {}
  for i, name in ipairs(SETTINGS) do
    local v = set[name]
    local text = tostring(v)
    if v == true then
      text = "yes"
    elseif v == false then
      text = "no"
    elseif type(v) == "number" then
      text = exact(v)
    end
    words[i] = name .. "=" .. text
  end
  return table.concat(words, ";")
end

-- place_at: a function from a time in the document to the number that is written
local function hand_to_text(hand, place_at)
  local words = {}
  for i, entry in ipairs(hand) do
    words[i] = short(place_at(entry.t))
      .. ":"
      .. (entry.to and short(place_at(entry.to)) or "-")
      .. ":"
      .. (entry.gone and "g" or "")
      .. (entry.own and "o" or "")
  end
  return table.concat(words, ",")
end

-- How much a hit counts, 0 to 1. The ear tells how loud it is within its own microphone (l, in dB):
-- a kick counts more than the hi-hat that comes just before, however sudden that one is. Without it
-- the strength decides
function memory.hit_weight(hit)
  if hit.l then
    return max(0, min(1, 1 + hit.l / 25))
  end
  return max(0, min(1, hit.v or 1))
end
local hit_weight = memory.hit_weight

-- each hit: hundred millionths of a second since the one before, strength in thousandths, weight in
-- thousandths if it is known. place_at: from a time to a place
local function hits_to_text(hits, place_at)
  local words, last = {}, 0
  for i, hit in ipairs(hits) do
    local place = floor(place_at(hit.t) * 1e8 + 0.5)
    local strength = floor(max(0, min(1, hit.v or 1)) * 1000 + 0.5)
    words[i] = ("%d.%d"):format(place - last, strength)
    if hit.l then
      words[i] = words[i] .. (".%d"):format(floor(hit_weight(hit) * 1000 + 0.5))
    end
    last = place
  end
  return table.concat(words, ",")
end

-- what the user can change in a document, as a text: to see whether there is something to write
function memory.state_text(doc)
  local function rounded(t)
    return floor(t * 1e6 + 0.5) / 1e6
  end
  return memory.settings_to_text(doc.set)
    .. ";"
    .. doc.set.sound
    .. "|"
    .. hand_to_text(doc.hand, rounded)
end

local function edges_to_text(edges)
  return ("%s:%s:%s:%s"):format(short(edges[1]), short(edges[2]), short(edges[3]), short(edges[4]))
end

local function numbers_to_text(m)
  local words = {
    "off=" .. exact(m.off),
    "scale=" .. exact(m.scale),
    "gap=" .. exact(m.gap),
    ("flags=%d"):format(m.flags),
    "pos=" .. exact(m.pos),
    "len=" .. exact(m.len),
    "start=" .. exact(m.start),
    "behind=" .. exact(m.behind),
    "me=" .. m.me,
    "track=" .. m.track,
    ("mode=%d"):format(m.mode),
    ("play=%d"):format(m.play),
    "id=" .. m.id,
    ("cut=%d"):format(m.cut),
    ("of=%d"):format(m.of),
    "ends=" .. edges_to_text(m.ends),
  }
  if m.ring then
    words[#words + 1] = "ring=" .. m.ring
  end
  if m.fade then
    words[#words + 1] = "fade=" .. exact(m.fade)
  end
  if m.part then
    words[#words + 1] = ("part=%s:%d"):format(edges_to_text(m.part), m.part[5])
  end
  return table.concat(words, ";")
end

-- m: a table like the one that `parse` gives. Only the hand and the hits have times in it instead of
-- places, hand_place and hit_place make places of them
local function to_text(m, hand_place, hit_place)
  local first = ""
  if m.before_flex then
    local before = m.before_flex
    first = exact(before.off) .. ";" .. exact(before.speed) .. ";" .. map_to_text(before.map, exact)
  end
  return table.concat({
    VERSION,
    memory.settings_to_text(m.set),
    hand_to_text(m.hand, hand_place),
    map_to_text(m.base, exact),
    map_to_text(m.written, short),
    edges_to_text(m.edges),
    numbers_to_text(m),
    map_to_text(m.beats, short),
    map_to_text(m.pins, short),
    first,
    hits_to_text(m.hits, hit_place),
  }, "|")
end

-- ---------------- Text to table ----------------
-- nil when it is no map
local function text_to_map(text)
  local map = {}
  for one in text:gmatch("[^,]+") do
    local place, source, slope = one:match("^([^:]+):([^:]+):?(.*)$")
    place, source = tonumber(place), tonumber(source)
    if not place or not source then
      return nil
    end
    map[#map + 1] = { place, source, tonumber(slope) or 0 }
  end
  return map
end

function memory.text_to_settings(text)
  local set = memory.defaults()
  for name, value in text:gmatch("(%w+)=([^;]*)") do
    local number, limits = tonumber(value), LIMITS[name]
    if IS_SWITCH[name] then
      set[name] = value == "yes"
    elseif name == "grid" then
      if grid.STEPS[value] then
        set.grid = value
      end
    elseif limits and number then
      set[name] = max(limits[1], min(limits[2], number))
    end
  end
  return set
end

local function text_to_hand(text)
  local hand = {}
  for one in text:gmatch("[^,]+") do
    local t, to, marks = one:match("^([^:]+):([^:]+):(%a*)$")
    t = tonumber(t)
    if t then
      hand[#hand + 1] = {
        t = t,
        to = tonumber(to),
        gone = marks:find("g") and true or nil,
        own = marks:find("o") and true or nil,
      }
    end
  end
  return hand
end

local function text_to_hits(text)
  local hits, place = {}, 0
  for step, strength, weight in text:gmatch("(%-?%d+)%.(%d+)%.?(%d*)") do
    place = place + tonumber(step)
    weight = tonumber(weight)
    hits[#hits + 1] = {
      t = place / 1e8,
      v = tonumber(strength) / 1000,
      l = weight and (weight / 1000 - 1) * 25,
    }
  end
  return hits
end

-- numbers with : between them
local function text_to_list(text)
  local list = {}
  for one in text:gmatch("[^:]+") do
    list[#list + 1] = tonumber(one)
  end
  return list
end

-- puts name=value;... into the table
local function read_numbers(text, into)
  for name, value in text:gmatch("(%w+)=([^;]*)") do
    if name == "id" or name == "me" or name == "track" then
      into[name] = value
    elseif name == "ends" or name == "part" then
      local list = text_to_list(value)
      into[name] = #list >= 4 and list or nil
    else
      into[name] = tonumber(value)
    end
  end
end

local function is_complete(m)
  return m.base
    and m.written
    and #m.edges == 4
    and m.off
    and m.scale
    and m.flags
    and m.pos
    and m.len
    and m.start
end

local function parse(text)
  local version = tonumber(text:match("^(%d+)|"))
  if version and version > VERSION then
    return nil, true
  end
  local fields = {}
  for one in (text .. "|"):gmatch("([^|]*)|") do
    fields[#fields + 1] = one
  end
  if #fields < 7 or fields[1] ~= tostring(VERSION) then
    return nil
  end
  local m = {
    set = memory.text_to_settings(fields[2]),
    hand = text_to_hand(fields[3]),
    base = text_to_map(fields[4]),
    written = text_to_map(fields[5]),
    edges = text_to_list(fields[6]),
    beats = text_to_map(fields[8] or "") or {},
    pins = text_to_map(fields[9] or "") or {},
    hits = text_to_hits(fields[11] or ""),
  }
  read_numbers(fields[7], m)
  if not is_complete(m) then
    return nil
  end
  local off, speed, map = (fields[10] or ""):match("^([^;]+);([^;]+);(.*)$")
  if tonumber(off) and tonumber(speed) then
    m.before_flex = { map = text_to_map(map) or {}, off = tonumber(off), speed = tonumber(speed) }
  end
  return m
end

-- ---------------- The text in the take ----------------
function memory.text_in(take)
  local _, text = r.GetSetMediaItemTakeInfo_String(take, KEY, "", false)
  return text
end

local parsed, parsed_count = {}, 0

-- The table for a text, nil when there is nothing or it cannot be read. Second value: true when a
-- newer version of ReaPertino wrote it. The tables are kept: nobody may write into them
function memory.parse(text)
  if text == "" then
    return nil
  end
  local known = parsed[text]
  if not known then
    if parsed_count > MOST_PARSED then
      parsed, parsed_count = {}, 0
    end
    known = { parse(text) }
    parsed[text] = known
    parsed_count = parsed_count + 1
  end
  return known[1], known[2]
end

-- writes a memory (see to_text) into the take and gives its text
function memory.write(take, m, hand_place, hit_place)
  local text = to_text(m, hand_place, hit_place)
  r.GetSetMediaItemTakeInfo_String(take, KEY, text, true)
  return text
end

function memory.erase(take)
  r.GetSetMediaItemTakeInfo_String(take, KEY, "", true)
end

return memory
