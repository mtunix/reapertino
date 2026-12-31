-- What the Flex panel shows: it reads the selected regions, lets the ear listen to them a little in
-- each round, sorts them by players, and makes the plan. A part of reapertino_panel_flex.lua.
--
-- For each recording there is a lane, whatever region it is heard in. So nothing is heard twice:
--
--   id           regions.sound_id
--   name         what the user calls it
--   from, to     the part of the source that the region plays, seconds
--   loop_length  seconds, nil: no loop, or one that does not go round
--   job          of the ear (ear.job)
--   hears_all    the job is for the whole file; or else for heard_from to heard_to
--   colour, ink  that of the track, and the one for drawing with it
-- and what reapertino_flex_panel_picture.lua keeps of the waveform.
local r = reaper
local floor, max, min, huge = math.floor, math.max, math.min, math.huge

-- seconds beside the region that are heard as well, for trimming
local HEARD_BESIDE = 5
-- seconds: less beyond the end of a source is not a loop that goes round
local EDGE = 0.001
local SHORTEST_LOOP = 0.01
-- regions that sound together for longer than this are played at the same time
local AT_THE_SAME_TIME = 0.1
-- the sensitivity the engine wants for sorting players, whatever the user has set
local SENSE_FOR_PLAYERS = 50
local GREY = { 150, 150, 150 }

return function(panel)
  local U, F, ear = panel.ui, panel.engine, panel.ear
  local regions = panel.Regions
  local is_alive = panel.is_alive
  local listen = {}

  local lane_of = {} -- [regions.sound_id] = lane
  local is_anything_due = false

  local function guid_of(item)
    local _, guid = r.GetSetMediaItemInfo_String(item, "GUID", "", false)
    return guid
  end

  -- the first and the last moment of a region
  local function first_and_last(item)
    local first = r.GetMediaItemInfo_Value(item, "D_POSITION")
    return first, first + r.GetMediaItemInfo_Value(item, "D_LENGTH")
  end

  -- how many regions of a set are selected. Those that came in by themselves stand behind them
  local function selected_in(set)
    return #set - #set.added
  end

  -- ---------------- The hits and the plan ----------------
  -- the hits of all members of a document, on the time line of the project
  function listen.hits_of(doc, lanes)
    local lists = {}
    for i, member in ipairs(doc.members) do
      lists[i] = F.hits(doc, member, ear.pick(lanes[i].job.hits, doc.set.sense))
    end
    if #lists == 1 then
      return lists[1]
    end
    -- the ear calls the time s, the engine t
    for _, list in ipairs(lists) do
      for _, hit in ipairs(list) do
        hit.s = hit.t
      end
    end
    local hits = ear.merge(lists)
    for _, hit in ipairs(hits) do
      hit.t = hit.s
    end
    return hits
  end

  local picked_sense -- the sensitivity panel.hits were picked with, nil: pick them again
  function listen.forget_hits()
    picked_sense = nil
  end

  -- makes the plan again, after any change of doc.set or doc.hand
  function listen.refresh()
    panel.twice = {}
    if panel.is_ready then
      local doc = panel.doc
      if picked_sense ~= doc.set.sense then
        picked_sense = doc.set.sense
        panel.hits = listen.hits_of(doc, panel.lanes)
      end
      local plan = F.plan(doc, panel.hits)
      panel.plan = plan
      if not panel.work then
        panel.is_stale = not F.same(doc, plan)
      end
      panel.number_of = {}
      for i, point in ipairs(plan.points) do
        panel.number_of[point.key] = i
        if F.twice(doc, plan, i - 1) then
          panel.twice[i] = true
        end
      end
      panel.fit, panel.feel = F.fit(doc, plan), F.feel(doc, plan)
    else
      panel.plan, panel.fit, panel.feel = nil, nil, nil
    end
    panel.serial = panel.serial + 1
    U.dirty = true
  end

  -- ---------------- Reading and hearing ----------------
  -- the name of a region, without the ending of the file, or that of its track
  local function region_name(item, take)
    local name = r.GetTakeName(take)
    if name == "" then
      local _, track_name = r.GetTrackName(r.GetMediaItemTrack(item))
      name = track_name
    end
    return (name:gsub("%.%w%w%w%w?$", ""))
  end

  -- does a looped region really go beyond the source? from, to: the part of it that is played
  function listen.goes_round(member, from, to)
    if not member.loop then
      return false
    end
    return min(from, to) < -EDGE or max(from, to) > member.source_length + EDGE
  end

  -- the lane of a member, with a job for all that must be heard
  local function lane_for(member)
    local id = regions.sound_id(member.tk)
    local lane = lane_of[id] or { id = id }
    lane_of[id] = lane
    lane.name = region_name(member.it, member.tk)
    local from, to = F.src(member, member.pos), F.src(member, member.pos + member.len)
    lane.loop_length = nil
    if member.source_length > SHORTEST_LOOP and listen.goes_round(member, from, to) then
      lane.loop_length = member.source_length
    end
    if from ~= lane.from or to ~= lane.to then
      lane.from, lane.to, lane.gain = from, to, nil
    end

    -- of a long file only the part of the region is heard, but a loop needs all of it
    local is_enough = lane.job
      and (
        lane.hears_all or not lane.loop_length and from >= lane.heard_from and to <= lane.heard_to
      )
    if not is_enough then
      lane.hears_all = lane.loop_length ~= nil
      if lane.hears_all then
        lane.job = ear.job(member.src, nil, nil, member.channels)
      else
        lane.heard_from, lane.heard_to = from - HEARD_BESIDE, to + HEARD_BESIDE
        lane.job =
          ear.job(member.src, max(0, lane.heard_from), max(0, lane.heard_to), member.channels)
      end
    end
    return lane
  end

  -- reads an entry as it stands now, and finds out what there is still to hear
  function listen.read(entry)
    local item = entry.set[1]
    local take = is_alive(item, "MediaItem*") and regions.audio_take(item)
    entry.name = take and region_name(item, take) or entry.name or "?"
    entry.is_due, entry.lanes, entry.is_ready = nil, {}, true
    entry.doc, entry.no = F.read(entry.set)
    if not entry.doc then
      return
    end
    for i, member in ipairs(entry.doc.members) do
      local lane = lane_for(member)
      entry.lanes[i] = lane
      entry.is_ready = entry.is_ready and lane.job.done
    end
    entry.shut = F.blocked(entry.doc)
  end

  -- lets the ear work for an entry until this time. Gives how far it is, 0 to 1
  function listen.hear(entry, till)
    local sum = 0
    for _, lane in ipairs(entry.lanes) do
      local job = lane.job
      while not job.done and not job.fault and r.time_precise() < till do
        job:step(till - r.time_precise())
      end
      if job.fault then
        entry.no, entry.is_ready = job.fault:gsub("%.?$", ".", 1), true
        return 1
      end
      sum = sum + (job.done and 1 or job.progress)
    end
    entry.is_ready = sum >= #entry.lanes
    return sum / max(1, #entry.lanes)
  end

  -- reads an entry again. False when it cannot be flexed: without audio, played backwards, no file
  function listen.is_usable(entry)
    listen.read(entry)
    if entry.doc then
      listen.hear(entry, 0)
    end
    return entry.doc and not entry.no
  end

  -- reads all entries but the shown one again. False: the ear still needs time for one of them
  function listen.read_others()
    if not panel.is_ready then
      return false
    end
    local waiting = 0
    for i, entry in ipairs(panel.entries) do
      if i ~= panel.shown then
        listen.read(entry)
        if entry.doc then
          listen.hear(entry, 0)
        end
        if not entry.is_ready then
          waiting = waiting + 1
        end
      end
    end
    panel.waiting = waiting
    return waiting == 0
  end

  -- the ear works for the shown entry. Gives how far it is, 0 to 1
  local function hear_shown(till)
    local entry = panel.entries[panel.shown]
    local progress = listen.hear(entry, till)
    if entry.no then
      panel.doc, panel.is_ready, panel.why, panel.signature = nil, false, entry.no, nil
      U.dirty = true
    elseif entry.is_ready then
      panel.is_ready, picked_sense = true, nil
      listen.refresh()
    else
      return progress, false
    end
    return progress, true
  end

  -- lanes nobody needs any more are forgotten
  local function forget_lanes()
    lane_of = {}
    for _, entry in ipairs(panel.entries) do
      for _, lane in ipairs(entry.lanes or {}) do
        lane_of[lane.id] = lane
      end
    end
  end

  -- Works for about so many seconds: first for the shown entry, then for the others
  function listen.work(seconds)
    local entries = panel.entries
    if #entries == 0 or panel.waiting == 0 and not is_anything_due then
      return
    end
    local till = r.time_precise() + seconds
    local sum, waiting, is_due = 1, 0, false
    if panel.doc and not panel.is_ready then
      local is_finished
      sum, is_finished = hear_shown(till)
      if not is_finished then
        waiting = 1
      end
    end
    for i, entry in ipairs(entries) do
      if i ~= panel.shown then
        if entry.is_due and waiting == 0 and r.time_precise() < till then
          listen.read(entry)
        end
        if entry.is_due then
          is_due = true
          sum = sum + (entry.is_ready and 1 or 0)
        elseif entry.is_ready then
          sum = sum + 1
        else
          sum = sum + listen.hear(entry, waiting == 0 and till or 0)
        end
        if not entry.is_ready then
          waiting = waiting + 1
        end
      end
    end
    local percent = floor(100 * sum / #entries)
    if percent ~= panel.percent or waiting ~= panel.waiting then
      panel.percent, panel.waiting, U.dirty = percent, waiting, true
    end
    is_anything_due = is_due
    if waiting == 0 and not is_due then
      forget_lanes()
    end
  end

  -- ---------------- A command that waits for the ear ----------------
  -- all recordings that are selected, as text
  function listen.all_sounds()
    local ids = {}
    for _, entry in ipairs(panel.entries) do
      for _, item in ipairs(entry.set) do
        local take = is_alive(item, "MediaItem*") and regions.audio_take(item)
        ids[#ids + 1] = take and regions.sound_id(take) or ""
      end
    end
    table.sort(ids)
    return table.concat(ids, "\n")
  end

  function listen.drop_pending(reason)
    if panel.pending then
      local text = "Not done: "
        .. panel.pending.name
        .. ". "
        .. reason
        .. " while Flex was listening."
      U.say(text, true, 10)
    end
    panel.pending = nil
  end

  -- ---------------- Several players ----------------
  -- Regions that sound together may be the microphones of one take, or several players. The engine
  -- can tell when their hits are known (F.parts). Its last answer is kept for each set, so that
  -- nothing jumps to and fro while it is asked again
  local player_of = {} -- [key of a set] = {[GUID of a region] = number of its player}
  local doubtful = {} -- [key of a set] = the groups the engine would make when it is in doubt
  local is_asked = setmetatable({}, { __mode = "k" }) -- [set of the engine] = true

  -- a text for these regions, in whatever order
  local function key_of(items)
    local guids = {}
    for i, item in ipairs(items) do
      guids[i] = guid_of(item)
    end
    table.sort(guids)
    return table.concat(guids)
  end

  -- the players of a set as far as we know, each a set of its own
  local function players_of(set)
    if #set < 2 then
      return { set }
    end
    local number_of = next(player_of) and player_of[key_of(set)]
    if not number_of then
      return F.parts(set, {}) -- without hits: what is certain, at once
    end
    local players, by_number = {}, {}
    for i, item in ipairs(set) do
      local number = number_of[guid_of(item)] or 0
      local player = by_number[number]
      if not player then
        player = { added = {}, frozen = set.frozen, whole = set }
        by_number[number] = player
        players[#players + 1] = player
      end
      player[#player + 1] = item
      if i > selected_in(set) then
        player.added[#player.added + 1] = item
      end
    end
    return players
  end

  -- [region] = {entry, member, lane} of all that was heard
  local function heard_regions()
    local heard = {}
    for _, entry in ipairs(panel.entries) do
      if entry.doc and entry.is_ready and not entry.is_due and not entry.no then
        for i, member in ipairs(entry.doc.members) do
          heard[member.it] = { entry = entry, member = member, lane = entry.lanes[i] }
        end
      end
    end
    return heard
  end

  -- keeps the answer of the engine for a set. True when it is another one than before
  local function keep_players(set, players, heard)
    local key, is_split = key_of(set), #players > 1
    local before = player_of[key]
    local now = is_split and {} or nil
    local is_same = is_split == (before ~= nil)
    for number, player in ipairs(players) do
      local player_key = key_of(player)
      if (player.maybe == nil) ~= (doubtful[player_key] == nil) then
        U.dirty = true
      end
      doubtful[player_key] = player.maybe
      if is_split then
        for _, item in ipairs(player) do
          local guid = guid_of(item)
          now[guid] = number
          is_same = is_same and before[guid] == number
          local shown_set = heard[item].entry.set
          if shown_set.whole then
            shown_set.frozen = player.frozen
          end
        end
      end
    end
    if not is_same then
      player_of[key] = now
    end
    return not is_same
  end

  -- Asks the engine for each set that was heard. True: something is sorted otherwise now, so
  -- gather must be called. panel.comparing: it still compares, the question goes on in the next
  -- round
  function listen.ask_for_players()
    if not panel.sets or panel.work or panel.drag or U.edit then
      return false
    end
    local heard, is_new = nil, false
    panel.comparing = nil
    for _, set in ipairs(panel.sets) do
      if #set > 1 and not is_asked[set] then
        heard = heard or heard_regions()
        local hits, count = {}, 0
        for i, item in ipairs(set) do
          local one = heard[item]
          if one then
            count = count + 1
            local found = ear.pick(one.lane.job.hits, SENSE_FOR_PLAYERS)
            hits[i] = F.hits(one.entry.doc, one.member, found)
          end
        end
        if count < #set then
          -- when one of them cannot be read it stays with what is certain
          if panel.waiting == 0 and not is_anything_due then
            is_asked[set] = true
          end
        else
          local players, progress = F.parts(set, hits, panel.listening_time())
          if not players then
            panel.comparing = progress or 0
            break
          end
          is_asked[set] = true
          is_new = keep_players(set, players, heard) or is_new
        end
      end
    end
    return is_new
  end

  -- the groups of the shown entry when they may be several players, or nil
  function listen.doubtful_groups()
    local groups = panel.doc and next(doubtful) and doubtful[key_of(panel.entries[panel.shown].set)]
    if not groups then
      return nil
    end
    for _, group in ipairs(groups) do
      for _, item in ipairs(group) do
        if not is_alive(item, "MediaItem*") then
          return nil
        end
      end
    end
    return groups
  end

  -- ---------------- The entries ----------------
  -- are these sets players that were told apart? They sound at the same time, on tracks of their
  -- own. Several regions in a row are none
  local function are_players(sets)
    if #sets < 2 then
      return false
    end
    local from, till, has_track = -huge, huge, {}
    for _, set in ipairs(sets) do
      local first, last = huge, 0
      for _, item in ipairs(set) do
        local item_first, item_last = first_and_last(item)
        first, last = min(first, item_first), max(last, item_last)
      end
      from, till = max(from, first), min(till, last)
      local track = r.GetMediaItemTrack(set[1])
      if has_track[track] or till - from <= AT_THE_SAME_TIME then
        return false
      end
      has_track[track] = true
    end
    return true
  end

  -- the number of the entry with a selected region under the playhead, or 1
  local function entry_at_playhead()
    local time = panel.playhead() + 1e-7
    for i, entry in ipairs(panel.entries) do
      for k = 1, selected_in(entry.set) do
        local first, last = first_and_last(entry.set[k])
        if first <= time and last > time then
          return i
        end
      end
    end
    return 1
  end

  -- The engine has sorted anew: something was selected or changed. sets: see regions.find
  function listen.gather(sets)
    local before, shown = {}, panel.entries[panel.shown]
    for _, entry in ipairs(panel.entries) do
      before[entry.lead] = entry
    end
    local players = {}
    for _, set in ipairs(sets or {}) do
      for _, player in ipairs(players_of(set)) do
        players[#players + 1] = player
      end
    end

    panel.sets, panel.entries, panel.waiting = sets, {}, 0
    local selected = {}
    for i, set in ipairs(players) do
      local lead = guid_of(set[1])
      local old = before[lead] or {}
      -- it shows what it was until it is read again
      panel.entries[i] = {
        set = set,
        lead = lead,
        doc = old.doc,
        lanes = old.lanes,
        is_ready = old.is_ready,
        no = old.no,
        shut = old.shut,
        is_due = true,
      }
      if not old.is_ready then
        panel.waiting = panel.waiting + 1
      end
      for k = 1, selected_in(set) do
        selected[#selected + 1] = guid_of(set[k])
      end
    end
    is_anything_due = true
    panel.are_players = are_players(players)

    local selection = table.concat(selected)
    if selection == panel.selection then
      for i, entry in ipairs(panel.entries) do
        if shown and entry.lead == shown.lead then
          panel.shown = i
          return
        end
      end
    end
    panel.selection, panel.pending = selection, nil
    panel.shown = entry_at_playhead()
  end

  -- nothing is shown
  local function show_nothing()
    panel.lanes, panel.plan, panel.is_ready = {}, nil, false
    panel.selected, panel.work, panel.drag = {}, nil, nil
    panel.pending, panel.sounds = nil, nil
    U.dirty = true
  end

  -- the colours of the lanes; gives a text that says which recordings they are
  local function dress_lanes()
    local ids = {}
    for i, member in ipairs(panel.doc.members) do
      local lane = panel.lanes[i]
      ids[i] = lane.id
      local native = r.GetDisplayedMediaItemColor2(member.it, member.tk) & 0xFFFFFF
      local colour = { r.ColorFromNative(native) }
      if colour[1] + colour[2] + colour[3] == 0 then
        colour = GREY
      end
      lane.colour, lane.ink = colour, U.track_ink(colour)
    end
    return table.concat(ids, " ")
  end

  -- Reads the shown entry. signature: that of its set. why: the sentence when there is none
  function listen.show(why, signature)
    local entry = panel.entries[panel.shown]
    panel.doc = nil
    -- one that cannot be flexed is not shown as long as another one can
    if entry and not listen.is_usable(entry) then
      for i, other in ipairs(panel.entries) do
        if i ~= panel.shown and listen.is_usable(other) then
          panel.shown, entry, signature = i, other, regions.signature(other.set)
          break
        end
      end
    end
    panel.signature = signature
    if not entry then
      panel.why = why
    elseif entry.no or not entry.doc then
      panel.why = entry.no or "This region cannot be shown."
    else
      panel.doc = entry.doc
    end
    if not panel.doc then
      show_nothing()
      return
    end

    panel.lanes, panel.is_ready = entry.lanes, entry.is_ready
    local sounds = dress_lanes()
    if sounds ~= panel.sounds then
      panel.sounds = sounds
      panel.selected, panel.last = {}, nil
      panel.view.shows_all = not panel.view.is_handed_over
      panel.view.is_handed_over = nil
      panel.calm, panel.percent = nil, 0
    end
    -- the next time somebody else changes the markers it is said again
    if not panel.doc.foreign then
      panel.calm = nil
    end
    if panel.pending and panel.pending.sounds ~= listen.all_sounds() then
      listen.drop_pending("The region got another sound")
    end
    picked_sense, panel.blocked = nil, entry.shut
    if panel.is_ready then
      listen.refresh()
    else
      panel.plan = nil
      panel.waiting = max(1, panel.waiting)
    end
    listen.work(panel.listening_time())
    U.dirty = true
  end

  -- another project is in front: nothing is taken along
  function listen.forget_all()
    panel.sets, panel.entries, panel.shown, panel.selection, panel.waiting = nil, {}, 1, "", 0
    panel.doc, panel.signature, panel.sounds = nil, nil, nil
  end

  return listen
end
