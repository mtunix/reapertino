-- "Set Hits Where Notes Begin": who sings from note to note without a break makes no hits there. The
-- ear of Flex Pitch knows where the notes begin, and these places become points, as if they were set
-- by hand. Only on demand: nobody's finished timing changes by itself. A part of
-- reapertino_panel_flex.lua.
--
-- panel.note_search is there while Flex listens to the notes:
--   sounds    which recordings are selected, see listen.all_sounds
--   jobs      of the ear, one for each member
--   at        the number of the job that is worked on
--   job_of    [take of a member] = its job
--   percent   how far it is
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local floor, max = math.floor, math.max

-- seconds beside the region that are heard as well
local HEARD_BESIDE = 1

return function(panel)
  local U, F, M = panel.ui, panel.engine, panel.ui.mouse
  local listen, changes = panel.Listen, panel.Changes
  local notes = {}

  -- one ear for Time and Pitch: what was heard is heard only once
  local ear
  function notes.ear()
    ear = ear or dofile(HERE .. "reapertino_pitch_ear.lua")
    return ear
  end

  function notes.stop()
    panel.note_search = nil
    U.dirty = true
  end

  -- another project is in front, or the other view
  function notes.drop(reason)
    if panel.note_search then
      local text = "Not done: the hits of the notes. " .. reason .. " while Flex was listening."
      U.say(text, true, 10)
    end
    panel.note_search = nil
  end

  -- ---------------- Listening ----------------
  local function job_for(member)
    local from, to = F.src(member, member.pos), F.src(member, member.pos + member.len)
    -- of a loop that goes round all is heard
    if listen.goes_round(member, from, to) then
      return notes.ear().job(member.src, nil, nil, nil, member.channels)
    end
    return notes
      .ear()
      .job(member.src, max(0, from - HEARD_BESIDE), to + HEARD_BESIDE, nil, member.channels)
  end

  -- begins to listen, or stops it
  function notes.toggle()
    changes.look_now()
    if panel.note_search then
      notes.stop()
      return
    end
    local must_wait = changes.must_wait_for_ear("notes", "the hits of the notes", notes.toggle)
    if must_wait or panel.is_empty() then
      return
    end
    local search = { sounds = listen.all_sounds(), jobs = {}, at = 1, job_of = {}, percent = 0 }
    for _, entry in ipairs(panel.entries) do
      if entry.doc and not entry.no and not F.blocked(entry.doc) then
        for _, member in ipairs(entry.doc.members) do
          local job = job_for(member)
          search.jobs[#search.jobs + 1] = job
          search.job_of[member.tk] = job
        end
      end
    end
    if #search.jobs == 0 then
      local why = F.blocked(panel.doc)
      if why then
        U.say(why, true, 6)
      end
      return
    end
    panel.note_search = search
    U.dirty = true
  end

  -- lets the ear work for so many seconds
  local function hear(search, seconds)
    local jobs, till = search.jobs, r.time_precise() + seconds
    while jobs[search.at] and r.time_precise() < till do
      local job = jobs[search.at]
      if job.done or job:step(till - r.time_precise()) then
        search.at = search.at + 1
      end
    end
    local job = jobs[search.at]
    local percent = floor(100 * (search.at - 1 + (job and job.progress or 0)) / #jobs)
    if percent ~= search.percent then
      search.percent, U.dirty = percent, true
    end
  end

  -- ---------------- Setting the points ----------------
  -- where the notes begin in the project, as the microphone heard it that found most of them; nil:
  -- there is no voice
  local function beginnings(doc, job_of)
    local best
    for _, member in ipairs(doc.members) do
      local job = job_of[member.tk]
      if job and not job.fault and #job.notes > 0 then
        local found = {}
        for i, note in ipairs(job.notes) do
          found[i] = { s = note.s0, v = 1 }
        end
        local hits = F.hits(doc, member, found)
        if not best or #hits > #best then
          best = hits
        end
      end
    end
    if not best or #best == 0 then
      return nil
    end
    local times = {}
    for i, hit in ipairs(best) do
      times[i] = hit.t
    end
    return times
  end

  -- why one of these jobs has heard nothing, or nil
  local function fault_of(job_of)
    for _, job in pairs(job_of) do
      if job.fault then
        return job.fault .. "."
      end
    end
  end

  local function result_text(count, is_voice)
    if count == 1 then
      return "1 note had no hit. It has one now."
    elseif count > 0 then
      return count .. " notes had no hit. They have one now."
    end
    return is_voice and "Every note has a hit already." or "No single voice was heard here."
  end

  local function set_points(job_of)
    local count, is_voice = 0, false
    local is_complete = changes.each("Hits from notes", function(doc, plan, entry)
      local times = beginnings(doc, job_of)
      if not times then
        return false
      end
      is_voice = true
      plan = plan or F.plan(doc, listen.hits_of(doc, entry.lanes))
      local added = F.mark(doc, plan, times)
      if added == 0 then
        return false
      end
      doc.set.on = true
      local ok, why = F.write(doc, F.plan(doc, listen.hits_of(doc, entry.lanes)))
      if ok then
        count = count + added
      end
      return ok, why
    end)
    -- or else it was said which ones were left out
    if is_complete then
      local fault = fault_of(job_of)
      if fault and not is_voice then
        U.say(fault, true, 6)
      else
        U.say(result_text(count, is_voice), false, 6)
      end
    end
  end

  -- each round: goes on listening, and sets the points when all is heard
  function notes.work(seconds)
    local search = panel.note_search
    if not search then
      return
    end
    if search.sounds ~= listen.all_sounds() then
      notes.stop()
      return
    end
    hear(search, seconds)
    if search.jobs[search.at] or M.down or panel.work or panel.drag then
      return
    end
    panel.note_search = nil
    changes.look_now()
    if panel.doc and listen.read_others() and search.sounds == listen.all_sounds() then
      set_points(search.job_of)
    end
  end

  return notes
end
