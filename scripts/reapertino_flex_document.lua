-- The document of Flex: some regions that get one plan, read from the project. A part of the Flex
-- engine (reapertino_flex_engine.lua).
--
-- What was flexed before is read back from the memory of the regions, so that everything can still
-- be changed. A document is a table:
--
--   members         the regions, see reapertino_flex_member.lua, in the order of the selection
--   order           the same ones, the most important first: the document is the same whichever
--                   region was selected first
--   lead            the first member
--   pos, stop       where the first region begins and the last one ends
--   set             the settings, see memory.defaults, and the sound. Change them as you like
--   hand            what was done by hand, see reapertino_flex_hand.lua
--   skipped, added  how many regions cannot be flexed, and how many came in by themselves
--   frozen          true: one more of them is on a frozen track
--   foreign         true: somebody else changed the markers of Flex
--   mixed           true: the regions were flexed with different settings
--
-- and for the other parts of the engine:
--
--   edges           {t0, t1 of the first edge, t0, t1 of the last one}: base and plan
--   cut             {first, last}: true for an edge where more of the same sound was cut off
--   pins            where edges were before the region was pulled out: {t0, t1, side}
--   last, part      the plan it had last, and the one of which that was a part: {edges, cut1, cut2}
--   heard           {list, sense, ends}: the hits and the edges of all that was flexed together
--   id              the name of the set of regions, when all of it was flexed together
--   gap             seconds: the smallest distance of two points
--   behind          quarters behind each hit that are not stretched
--   ring            1: a held sound like a bass, 0: not, nil: not known yet
--   asked, sound    the settings and the sound that are written already
local r = reaper
local part = ... -- gives another part of the engine, see reapertino_flex_engine.lua
local maps = part("maps")
local memory = part("memory")
local members = part("member")
local follow = part("follow")
local plans = part("plan")
local document = {}
local floor, max, min, abs = math.floor, math.max, math.min, math.abs
local SAME, NEAR = maps.SAME, maps.NEAR
local GAP, TWIN, HAND = plans.GAP, plans.TWIN, plans.HAND

local PLACE <const> = 1
local SOURCE <const> = 2
local SLOPE <const> = 3

-- ---------------- Places of a member as project times ----------------
local function time_at(member, place)
  return member.pos + place / member.rate
end

-- where a place of the memory is now: in the base, and in the region as it sounds
local function base_time(member, written_place)
  return time_at(member, member.base_place_now(written_place))
end

local function plan_time(member, written_place)
  return time_at(member, member.place_now(written_place))
end

-- four edges of the memory as project times
local function edge_times(member, edges)
  return {
    base_time(member, edges[1]),
    plan_time(member, edges[2]),
    base_time(member, edges[3]),
    plan_time(member, edges[4]),
  }
end

-- ---------------- The regions ----------------
local function is_in(list, value)
  for _, other in ipairs(list or {}) do
    if other == value then
      return true
    end
  end
  return false
end

-- loads the members. nil and why when there are none
local function load_members(doc, items)
  local seen, why = {}, nil
  for _, item in ipairs(items or {}) do
    if not seen[item] and r.ValidatePtr2(0, item, "MediaItem*") then
      seen[item] = true
      local member, reason = members.load(item)
      if member then
        doc.members[#doc.members + 1] = member
        if is_in(items.added, item) then
          member.added = true
          doc.added = doc.added + 1
        end
      else
        why = why or reason
        doc.skipped = doc.skipped + 1
      end
    end
  end
  if #doc.members == 0 then
    return false, why or "Select an audio region."
  end
  return true
end

-- the one that begins first counts, then the longer one, then the upper track
local function sort_members(doc)
  local order = {}
  for i, member in ipairs(doc.members) do
    order[i] = member
    member.track = r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(member.it), "IP_TRACKNUMBER")
    member.nth = r.GetMediaItemInfo_Value(member.it, "IP_ITEMNUMBER")
  end
  table.sort(order, function(a, b)
    if abs(a.pos - b.pos) > SAME then
      return a.pos < b.pos
    end
    if abs(a.len - b.len) > SAME then
      return a.len > b.len
    end
    if a.track ~= b.track then
      return a.track < b.track
    end
    return a.nth < b.nth
  end)
  doc.order = order
  doc.lead = doc.members[1]
  doc.pos = order[1].pos
  doc.stop = doc.pos
  for _, member in ipairs(order) do
    doc.stop = max(doc.stop, member.pos + member.len)
  end
end

-- ---------------- The bases ----------------
-- finds the base of each member, whatever happened to the regions since. Writes doc.foreign
local function find_bases(doc)
  for _, member in ipairs(doc.order) do
    if member.memory then
      if not follow.take_over(member) then
        doc.foreign = true
      end
    else
      member.base, member.off = maps.copy(member.now), member.start
    end
  end

  -- The tempo changes under one of them: then the bend counts for all, also for one that ends
  -- before it. Or the bases would not fit to each other
  local is_on_beat = false
  for _, member in ipairs(doc.order) do
    is_on_beat = is_on_beat or member.on_beat
  end
  if is_on_beat and not doc.foreign then
    for _, member in ipairs(doc.order) do
      if member.memory and member.is_bent and not member.on_beat then
        follow.take_over(member, true)
      end
    end
  end

  -- somebody else changed one of them: as they are now, all are the new base
  if doc.foreign then
    for _, member in ipairs(doc.order) do
      if member.memory and member.base_place_now then
        member.before_flex =
          follow.original(member.base, member.off, member.scale, member.before_flex)
      end
      member.base, member.off = maps.copy(member.now), member.start
      member.scale, member.rate = 1, member.speed
    end
  end
end

-- ---------------- Settings ----------------
-- The sound a set has: what the flexed ones have, or what somebody has chosen for one of them
function document.sound_of(order)
  for _, member in ipairs(order) do
    if member.memory then
      return members.sound_of_flags(member.flags_bent)
    end
  end
  for _, member in ipairs(order) do
    if member.flags_bent then
      return members.sound_of_flags(member.flags_bent)
    end
  end
  -- A bent piece: REAPER is about 33 ms behind with the bend, so an early hit is heard up to 6 ms
  -- beside its marker. In its own sound the errors nearly cancel out.
  -- More than twice as long: an attack is heard 10 ms too early as well, before the real one. In a
  -- region that is played slowly many pieces are that long
  for _, member in ipairs(order) do
    if member.speed < 0.75 then
      return "default"
    end
    for _, marker in ipairs(member.now) do
      if marker[SLOPE] ~= 0 then
        return "default"
      end
    end
  end
  return memory.BEST_SOUND
end

-- so many quarters behind each hit are not stretched. Only where the sound runs at its own speed
-- there is something to protect
local function protected_length(doc)
  for _, member in ipairs(doc.order) do
    if abs(member.speed - 1) > 1e-6 then
      return 0
    end
  end
  local half_second = r.TimeMap2_timeToQN(0, doc.pos + 0.5) - r.TimeMap2_timeToQN(0, doc.pos)
  return plans.BEHIND * 2 * half_second
end

-- ---------------- What was done by hand ----------------
local function hand_of(doc, member)
  local hand = {}
  for i, entry in ipairs(member.memory.hand) do
    hand[i] = {
      t = base_time(member, entry.t) - doc.pos,
      to = entry.to and plan_time(member, entry.to) - doc.pos,
      gone = entry.gone,
      own = entry.own,
    }
  end
  return hand
end

local function is_same_entry(a, b, near)
  local nowhere = 1e9
  return abs(a.t - b.t) <= near
    and abs((a.to or nowhere) - (b.to or nowhere)) <= near
    and a.gone == b.gone
    and a.own == b.own
end

-- was this member flexed with the same settings and the same work of the hand as the owner?
local function agrees(doc, member, owner)
  if not member.memory then
    return false
  end
  local hand = hand_of(doc, member)
  local settings = memory.settings_to_text(member.memory.set)
  if #hand ~= #doc.hand or settings ~= memory.settings_to_text(owner.memory.set) then
    return false
  end
  -- a tempo change inside of the regions bends them a little differently
  local near = member.on_beat and HAND or TWIN
  for i, entry in ipairs(hand) do
    if not is_same_entry(entry, doc.hand[i], near) then
      return false
    end
  end
  return true
end

-- ---------------- What was heard ----------------
-- is this member one of the set that the owner was flexed with, still at its place beside it?
local function is_of_set(member, owner)
  local then_ = member.memory
  return then_
    and not member.nothing_of_ours
    and then_.id == owner.memory.id
    and then_.ends
    and abs(base_time(member, then_.ends[1]) - base_time(owner, owner.memory.ends[1])) <= TWIN
end

-- takes the hits as they were heard when this was written
local function remember_hits(doc, owner)
  local then_ = owner.memory
  if not (then_.id and then_.ends and #then_.hits > 0) then
    return
  end
  for _, member in ipairs(doc.order) do
    if not is_of_set(member, owner) then
      return
    end
  end
  local list = {}
  for i, hit in ipairs(then_.hits) do
    list[i] = { t = base_time(owner, hit.t), v = hit.v, l = hit.l }
  end
  doc.id = then_.id
  doc.heard = { list = list, sense = then_.set.sense, ends = edge_times(owner, then_.ends) }
end

-- ---------------- Edges and pins ----------------
-- An edge keeps the sound it has. Normally that is the one of the base; after a split or a cut
-- between two moved hits it is a little off, and must stay so, or the two halves would not fit any
-- more. Such an edge is a cut: hits beyond it are still known.

-- which edge
local FIRST <const> = 1
local LAST <const> = 2

-- the first member with a memory that begins (or ends) at this edge
local function member_at_edge(doc, which, time)
  for _, member in ipairs(doc.order) do
    local edge = which == FIRST and member.pos or member.pos + member.len
    if member.memory and abs(edge - time) < SAME then
      return member
    end
  end
end

-- the time in the base of an edge of the document. Writes doc.cut
local function edge_in_base(doc, which)
  local time = which == FIRST and doc.pos or doc.stop
  local member = member_at_edge(doc, which, time)
  if not member then
    return time
  end
  local then_ = member.memory
  local was_in_base, was_in_plan = then_.edges[1], then_.edges[2]
  local inwards = 1
  if which == LAST then
    was_in_base, was_in_plan = then_.edges[3], then_.edges[4]
    inwards = -1
  end
  local place, old_place = (time - member.pos) * member.rate, member.place_now(was_in_plan)
  local sound_time
  if abs(old_place - place) < NEAR then
    -- the same edge as when it was written: 1 for the first one and 2 for the last one say in the
    -- memory that it is a cut
    doc.cut[which] = (then_.cut or 0) & which == which
    sound_time = base_time(member, was_in_base)
  else
    doc.cut[which] = (place - old_place) * inwards > 0
    if not member.is_bent then
      return time
    end
    local now = {}
    for i, marker in ipairs(member.now) do
      now[i] = { marker[PLACE] / member.scale, marker[SOURCE], marker[SLOPE] }
    end
    local source = maps.source_at(now, member.off, place)
    sound_time = time_at(member, maps.place_of(member.base, member.off, source))
  end
  return abs(sound_time - time) < NEAR and time or sound_time
end

local function read_edges(doc)
  local first, last = edge_in_base(doc, FIRST), edge_in_base(doc, LAST)
  -- also beyond our limits: a slower tempo stretches further than we do
  if last - first > 1e-4 then
    doc.edges = { first, doc.pos, last, doc.stop }
  end
end

-- When an edge was pulled out, the old one stays as a pin: a place that keeps the sound around it as
-- it is. It is no point, and only the hand can push it away.
-- side: where the region goes on now, -1 before the old edge, 1 behind it
local function read_pins(doc, owner)
  local function add(t0, t1, side)
    if abs(t1 - doc.pos) <= NEAR or abs(t1 - doc.stop) <= NEAR then
      return -- it is an edge still
    end
    if
      t1 <= doc.pos + NEAR and not doc.cut[FIRST] or t1 >= doc.stop - NEAR and not doc.cut[LAST]
    then
      return
    end
    doc.pins[#doc.pins + 1] = { t0 = t0, t1 = t1, side = side }
  end
  for _, pin in ipairs(owner.memory.pins) do
    add(base_time(owner, pin[1]), plan_time(owner, pin[2]), pin[3])
  end
  local edges = edge_times(owner, owner.memory.edges)
  add(edges[1], edges[2], -1)
  add(edges[3], edges[4], 1)
  table.sort(doc.pins, function(a, b)
    return a.t0 < b.t0
  end)
end

-- a plan of the past. cuts: 1 the first edge was a cut, 2 the last one, 3 both
local function past_plan(owner, edges, cuts)
  return {
    edges = edge_times(owner, edges),
    cut1 = cuts & FIRST == FIRST,
    cut2 = cuts & LAST == LAST,
  }
end

-- takes over everything that is remembered beside the settings. owner: the member it comes from. One
-- is enough: only with the same base for all they stay in phase
local function read_memory(doc, owner)
  local then_ = owner.memory
  -- when the tempo changes, the smallest distance goes along: or a hit that stands as near as it may
  -- would have to move
  doc.gap = (then_.gap or GAP) * owner.scale / then_.scale
  doc.hand = hand_of(doc, owner)
  for _, member in ipairs(doc.order) do
    if member ~= owner and not agrees(doc, member, owner) then
      doc.mixed = true
    end
  end
  remember_hits(doc, owner)
  read_edges(doc)
  if owner.is_bent then
    read_pins(doc, owner)
    doc.last = past_plan(owner, then_.edges, then_.cut or 0)
    local piece = then_.part
    if piece and piece[5] then
      doc.part = past_plan(owner, piece, piece[5])
    end
  end
end

-- ---------------- Reading ----------------
-- a list of regions as one document, or nil and why not. items may be a set of sets.find
function document.read(items)
  local doc = {
    members = {},
    hand = {},
    pins = {},
    cut = { false, false },
    gap = GAP,
    skipped = 0,
    added = 0,
    frozen = items and items.frozen or false,
    foreign = false,
    mixed = false,
  }
  local ok, why = load_members(doc, items)
  if not ok then
    return nil, why
  end
  sort_members(doc)
  doc.edges = { doc.pos, doc.pos, doc.stop, doc.stop }
  local owner
  for _, member in ipairs(doc.order) do
    if member.memory then
      owner = member
      break
    end
  end
  find_bases(doc)

  -- a table of its own, the one of the memory is shared
  doc.set = owner and memory.text_to_settings(memory.settings_to_text(owner.memory.set))
    or memory.defaults()
  doc.set.sound = document.sound_of(doc.order)
  doc.sound = doc.set.sound
  if owner and not doc.foreign then
    doc.behind = (owner.memory.behind or 0) * owner.beat_ratio
    read_memory(doc, owner)
  else
    doc.behind = protected_length(doc)
  end
  if doc.foreign then
    doc.set.quantize = false
  end

  -- Is it a held sound? Decided once, at the first write that moves something, and it stays so.
  -- Only when there are others in the set now it is asked again
  doc.ring = owner and owner.memory.ring
  for _, member in ipairs(doc.order) do
    if not member.memory or member.memory.ring ~= doc.ring then
      doc.ring = nil
    end
  end
  doc.asked = memory.state_text(doc)
  return doc
end

-- What the ear found in the source of a member, as hits {t = project time in the base, v, l}. In a
-- loop each one as often as it is heard. found: {{s = seconds in the source, v = strength, l =
-- loudness}, ...}, see reapertino_flex_ear.lua
function document.hits(doc, member, found)
  local first = max(doc.edges[1], member.pos + min(0, doc.edges[1] - doc.pos))
  local last = min(doc.edges[3], member.pos + member.len + max(0, doc.edges[3] - doc.stop))
  if last <= first then
    return {}
  end
  local source1, source2 = members.source_at(member, first), members.source_at(member, last)
  local length = member.source_length
  local round1, round2 = 0, 0
  if member.loop and length > 0 then
    round1, round2 = floor(source1 / length), floor(source2 / length)
  end
  local hits = {}
  for round = round1, round2 do
    for _, hit in ipairs(found) do
      local source = hit.s + round * length
      if source >= source1 and source <= source2 then
        hits[#hits + 1] = { t = members.time_of(member, source), v = hit.v, l = hit.l }
      end
    end
  end
  return hits
end

-- ---------------- May it be written? ----------------
-- REAPER's actions, here only to ask whether they are switched on
local LOCKING = 1135 -- Options: Toggle locking
local LOCK_ITEMS = 40576 -- Locking: Toggle full item locking mode
local LOCK_STRETCH_MARKERS = 41854 -- Locking: Toggle item stretch marker locking mode

local function is_on(action)
  return r.GetToggleCommandState(action) == 1
end

-- is something of this kind locked in REAPER's lock settings?
function document.is_locked(action)
  return is_on(LOCKING) and is_on(action)
end

local function is_region_locked(member)
  return floor(r.GetMediaItemInfo_Value(member.it, "C_LOCK")) & 1 == 1
end

-- why nothing can be written, or nil
function document.blocked(doc)
  local several = #doc.members > 1
  if doc.frozen then
    return "A track that was flexed together with this one is frozen. Unfreeze it first."
  end
  if document.is_locked(LOCK_ITEMS) then
    return "Regions are locked in REAPER's lock settings."
  end
  if document.is_locked(LOCK_STRETCH_MARKERS) then
    return "Stretch markers are locked in REAPER's lock settings."
  end
  for _, member in ipairs(doc.members) do
    local item, take = member.it, member.tk
    if
      not r.ValidatePtr2(0, item, "MediaItem*") or not r.ValidatePtr2(0, take, "MediaItem_Take*")
    then
      return "The region is not there any more."
    end
    -- asked before the lock, because REAPER locks the regions of a frozen track
    if r.GetMediaTrackInfo_Value(r.GetMediaItem_Track(item), "I_FREEZECOUNT") > 0 then
      return several and "One of these tracks is frozen. Unfreeze it first."
        or "This track is frozen. Unfreeze it first."
    end
    if is_region_locked(member) then
      if member.added then
        return "A region that was flexed together with this one is locked. Unlock it first."
      end
      return several and "One of these regions is locked. Unlock it first."
        or "This region is locked. Unlock it first."
    end
    if not members.is_unchanged(member) then
      return "The region has changed meanwhile. Try again."
    end
  end
end

return document
