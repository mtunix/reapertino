-- Writes a plan into the regions, and takes Flex out of them again. A part of the Flex engine
-- (reapertino_flex_engine.lua). Undo steps are made by the caller.
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local memory = part("memory")
local members = part("member")
local follow = part("follow")
local plans = part("plan")
local markers = part("markers")
local players = part("players")
local sets = part("sets")
local document = part("document")
local write = {}
local max, min, abs = math.max, math.min, math.abs
local SAME = maps.SAME

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

-- Which regions belong together must be asked again: something changed, and there may be no undo step
-- for it yet
function write.forget_answers()
  sets.forget()
  players.forget()
end

-- a new name for a set of regions. By this they are known later
local function new_id()
  return (r.genGuid(""):gsub("%W", ""))
end

-- ---------------- One region ----------------
-- without markers the start in the source counts again
local function put_start(member, start)
  local difference = start - member.start
  local is_loop = member.loop and member.source_length > 0
  if is_loop then
    difference = maps.wrap(difference, member.source_length)
  end
  if abs(difference) > SAME then
    -- in a loop REAPER writes the place in the first round
    member.start = is_loop and start % member.source_length or start
    r.SetMediaItemTakeInfo_Value(member.tk, "D_STARTOFFS", member.start)
  end
end

-- The take gets these markers. Without any, start is where it begins in the source, and speed the
-- factor of its play rate: a tempo change that REAPER put into the markers goes there
local function put_markers(member, map, start, speed)
  local take = member.tk
  for _, marker in ipairs(map) do
    if abs(marker[PLACE]) < 1e-12 then
      marker[PLACE] = 0
    end
  end
  if member.broken or not maps.are_equal(map, member.now) then
    member.broken = false
    r.DeleteTakeStretchMarkers(take, 0, r.GetTakeNumStretchMarkers(take))
    for _, marker in ipairs(map) do
      r.SetTakeStretchMarker(take, -1, marker[PLACE], marker[SOURCE])
    end
    for i, marker in ipairs(map) do
      if marker[SLOPE] ~= 0 then
        r.SetTakeStretchMarkerSlope(take, i - 1, marker[SLOPE])
      end
    end
    member.now = maps.copy(map)
  end
  if #map == 0 then
    put_start(member, start)
    if speed ~= 1 then
      member.speed = member.speed * speed
      r.SetMediaItemTakeInfo_Value(take, "D_PLAYRATE", member.speed)
    end
  end
end

local function put_fade(member, fade)
  if not member.fade_is_chosen and abs(fade - member.fade) > 1e-9 then
    r.SetMediaItemTakeInfo_Value(member.tk, "F_STRETCHFADESIZE", fade)
    member.fade = r.GetMediaItemTakeInfo_Value(member.tk, "F_STRETCHFADESIZE")
  end
end

local function put_flags(member, flags)
  if flags ~= member.flags then
    r.SetMediaItemTakeInfo_Value(member.tk, "I_STRETCHFLAGS", flags)
    member.flags = flags
  end
end

-- Is it a held sound? 1 when at least one of the regions surely is one and none is not, 0 when one
-- is not, nil when nobody can tell yet
local function find_ring(doc, hits)
  local function call(f)
    return f and f()
  end
  local ring
  for _, member in ipairs(doc.members) do
    local is_held = players.held(member, hits, call)
    if is_held == false then
      return 0
    elseif is_held then
      ring = 1
    end
  end
  return ring
end

-- ---------------- The memory ----------------
-- the bits that say which edges are cuts
local function cut_bits(first, last)
  return (first and 1 or 0) + (last and 2 or 0)
end

-- Writes what Flex knows about a region into its take. id: the same one for all of a set. heard:
-- {list = hits, ends = where they were looked for}. piece: plan.part
local function remember(doc, member, id, heard, piece)
  local function place(time)
    return (time - member.pos) * member.rate
  end
  local function places(times)
    return { place(times[1]), place(times[2]), place(times[3]), place(times[4]) }
  end
  local pins = {}
  for i, pin in ipairs(doc.pins) do
    pins[i] = { place(pin.t0), place(pin.t1), pin.side }
  end
  local fade
  if member.fade_is_chosen then
    fade = -1
  elseif abs(member.fade - member.fade_before) > 1e-9 then
    fade = member.fade_before
  end
  local part_of
  if piece then
    part_of = places(piece.edges)
    part_of[5] = cut_bits(piece.cut1, piece.cut2)
  end
  -- the tempo also further out, for when the region is pulled out
  local now, size, reach = member.now, member.len * member.speed, 60
  local beats = follow.beats_under(
    member,
    min(0, now[1] and now[1][PLACE] or 0) - reach,
    max(size, now[1] and now[#now][PLACE] or 0) + reach
  )
  members.remember(member, {
    set = doc.set,
    hand = doc.hand,
    base = member.base,
    written = now,
    edges = places(doc.edges),
    beats = beats,
    pins = pins,
    hits = heard.list,
    before_flex = member.before_flex,
    off = member.off,
    scale = member.scale,
    gap = doc.gap,
    behind = doc.behind,
    flags = member.flags_before,
    mode = member.flags,
    play = member.flags_bent or member.flags,
    pos = member.pos,
    len = size,
    start = member.start,
    me = members.item_guid(member.it),
    track = members.track_guid(r.GetMediaItemTrack(member.it)),
    id = id,
    cut = cut_bits(doc.cut[1], doc.cut[2]),
    of = #doc.members,
    ends = places(heard.ends),
    ring = doc.ring,
    fade = fade,
    part = part_of,
  }, function(time)
    return place(time + doc.pos)
  end, place)
end

-- ---------------- Writing a plan ----------------
-- Do the regions sound like this plan already? False after a change, or when a quantised region was
-- moved on the time line
function write.is_there(doc, plan)
  for _, member in ipairs(doc.members) do
    if not markers.is_there(member, (markers.of_plan(member, plan))) then
      return false
    end
  end
  return true
end

-- puts the markers of one member, its sound and what is remembered. is_quiet: this region stays as it
-- is, is_idle: all of them do
local function write_member(doc, member, map, is_quiet, is_idle)
  local fade = member.fade_before
  if not is_idle and doc.ring == 1 then
    fade = members.HELD_FADE
  end
  put_fade(member, fade)
  put_markers(member, map, member.off, 1 / member.scale)

  local flags = members.flags_for(member, doc)
  -- Nothing of ours is in there: markers of its own are played as without Flex, unless somebody
  -- chose the sound just now
  if not (is_idle and doc.set.sound == doc.sound) then
    put_flags(member, flags)
  elseif member.is_bent then
    put_flags(member, member.flags_before)
  end
  member.flags_bent = flags
  member.is_bent = not is_quiet
  if #map == 0 then
    if member.before_flex and member.scale ~= 1 then
      follow.move_original(member.before_flex, 1 / member.scale, 0)
    end
    member.scale = 1
  end
end

-- Writes the plan. True; false when there is nothing to do; false and a sentence when it is not
-- possible
function write.write(doc, plan)
  local why = document.blocked(doc)
  if why then
    return false, why
  end
  local lists, quiet = {}, {}
  local is_new, is_idle = memory.state_text(doc) ~= doc.asked, true
  for i, member in ipairs(doc.members) do
    lists[i], quiet[i] = markers.of_plan(member, plan)
    is_new = is_new or not markers.is_there(member, lists[i])
    is_idle = is_idle and quiet[i]
  end
  if not is_new then
    return false
  end
  -- they do already what is wanted
  for i, member in ipairs(doc.members) do
    if not quiet[i] and markers.is_there(member, lists[i], true) then
      lists[i] = member.now
    end
  end

  local id, heard = new_id(), plan.heard
  if not is_idle and doc.ring == nil then
    doc.ring = find_ring(doc, heard.list)
  end
  for i, member in ipairs(doc.members) do
    write_member(doc, member, lists[i], quiet[i], is_idle)
    remember(doc, member, id, heard, plan.part)
    r.UpdateItemInProject(member.it)
  end
  doc.foreign, doc.mixed = false, false
  doc.asked, doc.sound = memory.state_text(doc), doc.set.sound
  doc.id, doc.part = id, plan.part
  doc.heard = { list = heard.list, sense = doc.set.sense, ends = heard.ends }
  write.forget_answers()
  return true
end

-- ---------------- Removing Flex ----------------
local function clear_member(member)
  local before = follow.original(member.base, member.off, member.scale, member.before_flex)
  put_markers(member, before.map, before.off, before.speed)
  put_flags(member, member.flags_before)
  put_fade(member, member.fade_before)
  member.fade_before, member.fade_is_chosen = member.fade, false
  members.forget(member)
  member.before_flex = nil
  member.base, member.off = maps.copy(before.map), before.off
  member.scale, member.rate = 1, member.speed
  member.is_bent = false
  member.flags_bent = members.has_stretch_mode(member) and member.flags or nil
  r.UpdateItemInProject(member.it)
end

-- As it was before Flex ever touched it, whatever was done to the markers since. Only where none of
-- the markers of Flex was left when somebody changed them, the region stays as he made it: there is
-- nothing of Flex to remove any more. False when Flex was never here, false and why when it is not
-- possible
function write.clear(doc)
  local any = false
  for _, member in ipairs(doc.members) do
    any = any or member.text ~= ""
  end
  if not any then
    return false
  end
  local why = document.blocked(doc)
  if why then
    return false, why
  end
  for _, member in ipairs(doc.members) do
    if member.text ~= "" then
      clear_member(member)
    end
  end
  doc.hand, doc.pins = {}, {}
  doc.heard, doc.last, doc.part, doc.id, doc.ring = nil, nil, nil, nil, nil
  doc.gap = plans.GAP
  doc.foreign, doc.mixed = false, false
  doc.edges, doc.cut = { doc.pos, doc.pos, doc.stop, doc.stop }, { false, false }
  doc.set = memory.defaults()
  doc.set.sound = document.sound_of(doc.order)
  doc.sound = doc.set.sound
  doc.asked = memory.state_text(doc)
  write.forget_answers()
  return true
end

-- ---------------- One take, or several players? ----------------
-- the word of the user, see reapertino_flex_sets.lua
local function say(doc, word)
  local name = members.item_guid(doc.lead.it)
  for _, member in ipairs(doc.members) do
    sets.say(member.it, word, name)
  end
end

-- reads a group, {doc, hits}. nil and why when it cannot be written
local function read_groups(groups, lists)
  local found = {}
  for i, group in ipairs(groups) do
    local doc = document.read(type(group) == "table" and group or { group })
    if doc then
      local why = document.blocked(doc)
      if why then
        return nil, why
      end
      found[#found + 1] = { doc = doc, hits = lists and lists[i] }
    end
  end
  return found
end

-- where the sets that were flexed begin and end now: [id] = {first, last}
local function find_wholes(groups)
  local wholes = {}
  for _, group in ipairs(groups) do
    for _, member in ipairs(group.doc.members) do
      local id = member.memory and member.memory.id
      if id then
        local first, last = member.pos, member.pos + member.len
        local whole = wholes[id] or { first, last }
        wholes[id] = { min(whole[1], first), max(whole[2], last) }
      end
    end
  end
  return wholes
end

-- of what was done by hand, that at these hits and the added places
local function hand_at(doc, hits)
  local mine = {}
  for _, entry in ipairs(doc.hand) do
    local is_mine = entry.own
    for _, hit in ipairs(hits) do
      is_mine = is_mine or abs(hit.t - doc.pos - entry.t) < plans.HAND
    end
    if is_mine then
      mine[#mine + 1] = entry
    end
  end
  return mine
end

-- gives a group that was flexed with others a memory of its own. whole: {first, last} of all of them
local function part_from(doc, hits, whole)
  -- an edge that was only an edge of the others is no edge of the group
  local edges = doc.edges
  if abs(doc.pos - whole[1]) > SAME then
    edges[1], edges[2], doc.cut[1] = doc.pos, doc.pos, false
  end
  if abs(doc.stop - whole[2]) > SAME then
    edges[3], edges[4], doc.cut[2] = doc.stop, doc.stop, false
  end
  if hits then
    doc.hand = hand_at(doc, hits)
  end
  local id = new_id()
  for _, member in ipairs(doc.members) do
    if member.memory then
      remember(doc, member, id, { list = {}, ends = { table.unpack(edges) } })
    end
  end
end

-- Each of these groups is a player of his own, nobody else belongs to him: see F.apart
function write.apart(groups, lists)
  local found, why = read_groups(groups, lists)
  if not found then
    return false, why
  end
  local wholes = find_wholes(found)
  for _, group in ipairs(found) do
    local id
    for _, member in ipairs(group.doc.order) do
      id = id or member.memory and member.memory.id
    end
    if id then
      part_from(group.doc, group.hits, wholes[id])
    end
    say(group.doc, "apart")
  end
  write.forget_answers()
  return #found > 0
end

-- All of them are one take: they get one time map from now on
function write.together(items)
  local doc, why = document.read(items)
  if not doc then
    return false, why
  end
  why = document.blocked(doc)
  if why then
    return false, why
  end
  say(doc, "with")
  write.forget_answers()
  return true
end

return write
