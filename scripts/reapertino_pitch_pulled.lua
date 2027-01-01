-- Regions with Flex Pitch that were made longer without its panel, for example with the mouse: the new
-- part gets its corrections. The helper reapertino_control_bar_state.lua calls both functions all the
-- time:
--
--   pulled.look()    has the project changed, and is there a region that goes on behind its corrections?
--                    In a loop they are repeated at once (tune.fill_rounds)
--   pulled.work()    else the ear has to hear the new part first. It does so a little in each round, then
--                    the corrections are written
--
-- The take remembers the notes and the settings, so it is known what the new part needs. When somebody
-- else has changed the corrections, nothing is written: the panel tells it and offers to do so.
--
-- No undo step of its own: Undo makes the region short again. REAPER has kept the step before this was
-- done, so it is done again when Undo or Redo come back to it.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local tune = dofile(HERE .. "reapertino_pitch_tune.lua")
local effect = dofile(HERE .. "reapertino_pitch_effect.lua")
local max, min = math.max, math.min
local pulled = {}

-- seconds of a round for the ear: less while REAPER plays or records
local LISTEN, LISTEN_LESS = 0.02, 0.01
-- seconds beside the region that are heard as well, as in the panel
local HEARD_BESIDE = 2

-- the engine, the regions and the ear of Flex Pitch: only loaded when a region needs them
local E, R, ear
local function load_all()
  if not ear then
    E = dofile(HERE .. "reapertino_pitch_engine.lua")
    R =
      dofile(HERE .. "reapertino_pitch_region.lua")(E, dofile(HERE .. "reapertino_flex_engine.lua"))
    ear = dofile(HERE .. "reapertino_pitch_ear.lua")
  end
end

-- ---------------- Which regions ----------------
-- the items that wait for the ear, and their project
local waiting, project = {}, nil
-- what was found out about each region: [item] = {signature, is_short}
local known = {}

-- a text that changes when the answer may be another one
local function signature_of(item)
  local take = r.GetActiveTake(item)
  local fx = take and effect.find(take)
  if not fx then
    return ""
  end
  local envelope = effect.envelope(take, fx, effect.PITCH)
  return ("%s %s %.9f %.9f %.9f %d %d %d"):format(
    tostring(take),
    tostring(r.GetMediaItemTake_Source(take)),
    r.GetMediaItemInfo_Value(item, "D_LENGTH"),
    r.GetMediaItemTakeInfo_Value(take, "D_STARTOFFS"),
    r.GetMediaItemTakeInfo_Value(take, "D_PLAYRATE"),
    r.GetMediaItemInfo_Value(item, "B_LOOPSRC"),
    r.GetTakeNumStretchMarkers(take),
    envelope and r.CountEnvelopePoints(envelope) or 0
  )
end

-- the region as a doc (see reapertino_pitch_region.lua) when it goes on behind its corrections, or nil
local function read_short(item)
  load_all()
  local doc = R.read(item)
  if doc and doc.notes and not doc.strange and R.is_short(doc) then
    return doc
  end
end

local function needs_the_ear(item)
  local signature, before = signature_of(item), known[item]
  if not before or before.signature ~= signature then
    before = { signature = signature, is_short = read_short(item) ~= nil }
  end
  return before
end

function pulled.look()
  local items = tune.changed_items()
  if not items then
    return
  end
  local found = {}
  project, waiting = r.EnumProjects(-1), {}
  for _, item in ipairs(items) do
    found[item] = needs_the_ear(item)
    if found[item].is_short then
      waiting[#waiting + 1] = item
    else
      tune.fill_rounds(item)
    end
  end
  known = found
end

-- ---------------- Hearing and writing ----------------
-- what the ear works on: {item, signature, job = see reapertino_pitch_ear.lua}
local heard

local function begin(item)
  local doc = read_short(item)
  -- a locked region is asked again after the next change of the project
  if not doc or R.blocked(doc) then
    return nil
  end
  local from, to
  if not doc.loop then
    from, to = max(0, doc.from - HEARD_BESIDE), min(doc.size, doc.to + HEARD_BESIDE)
  end
  -- its notes are known, so somebody has said that this is one voice
  local IS_ONE_VOICE = true
  return {
    item = item,
    signature = known[item].signature,
    job = ear.job(doc.src, from, to, IS_ONE_VOICE, doc.channels),
  }
end

local function write(item, job)
  local doc = read_short(item)
  if not doc or job.fault then
    return
  end
  local found = {}
  for i, note in ipairs(job.notes) do
    found[i] = { a = note.s0, b = note.s1, p = note.p + doc.tune }
  end
  R.fill(doc, found, R.track(doc, job.track))
end

function pulled.work()
  local item = waiting[1]
  if not item then
    heard = nil
    return
  end
  -- another project is in front: pulled.look will see it
  if r.EnumProjects(-1) ~= project then
    return
  end
  -- it was changed once more, or is just being dragged: pulled.look sees that when it is done
  local is_as_seen = r.ValidatePtr2(0, item, "MediaItem*")
    and signature_of(item) == known[item].signature
  if
    is_as_seen and (not heard or heard.item ~= item or heard.signature ~= known[item].signature)
  then
    heard = begin(item)
  end
  if not is_as_seen or not heard then
    table.remove(waiting, 1)
    return
  end
  local is_running = r.GetPlayState() ~= 0
  if heard.job:step(is_running and LISTEN_LESS or LISTEN) then
    local job = heard.job
    table.remove(waiting, 1)
    heard = nil
    write(item, job)
    -- whatever came out of it, this region is not heard again before it changes
    known[item] = { signature = signature_of(item), is_short = false }
    tune.fill_rounds(item)
  end
end

return pulled
