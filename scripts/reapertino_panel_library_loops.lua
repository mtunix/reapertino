-- Loops in the library panel: searches for them, plays them and puts them into the project.
-- How that is done is in reapertino_loop_browser.lua and its parts.
local Library = ...
local r = reaper
local ui, Loops = Library.ui, Library.Loops
local say = ui.say
local floor, abs = math.floor, math.abs

-- A held key or a quick row of clicks is one wish: the same loop is not placed again at the same
-- place within these seconds.
local REPEAT_TIME = 0.8

-- bits of GetPlayState
local PLAYING, RECORDING = 1, 4

-- ---------------- Search ----------------

local has_searched = false
-- the folder that the last search also looked into, or nil
local extra_folder

function Library.look_for_loops(folder)
  has_searched, extra_folder = true, folder
  Loops.scan(true, folder)
end

function Library.look_for_loops_again()
  Library.look_for_loops(extra_folder)
end

function Library.has_searched_loops()
  return has_searched
end

-- ---------------- Listening ----------------

-- {loop, time}: is played then, so that a quick run through the list plays the last loop only
local play_soon

-- from: where to begin, 0 to 1
function Library.play(loop, from)
  play_soon = nil
  local ok, why = Loops.play(loop, from)
  if not ok then
    say(why, true)
  elseif ui.said() then
    say()
  end
  ui.dirty = true
end

function Library.play_after(loop, delay)
  play_soon = { loop = loop, time = r.time_precise() + delay }
end

function Library.stop_playing()
  play_soon = nil
  Loops.stop()
  ui.dirty = true
end

-- Plays the loop that waits when it is time.
function Library.step_waiting_loop(now)
  if play_soon and now >= play_soon.time then
    Library.play(play_soon.loop)
  end
end

function Library.is_playing_or_waiting()
  return Loops.playing() or play_soon
end

-- "124 bpm", "4 Bars", "Am"
function Library.loop_facts(loop)
  local facts = {}
  if loop.tempo then
    local bars = Loops.bars_text(loop)
    facts[1] = Loops.tempo_text(loop) .. " bpm"
    facts[2] = bars .. (bars == "1" and " Bar" or " Bars")
  elseif loop.len and loop.len < 1 then
    facts[1] = ("%.0f ms"):format(loop.len * 1000)
  elseif loop.len then
    facts[1] = ("%.1f s"):format(loop.len)
  end
  if loop.key then
    facts[#facts + 1] = Loops.key_name(loop.key)
  end
  return facts
end

-- ---------------- Into the project ----------------

function Library.is_recording()
  return r.GetPlayState() & RECORDING ~= 0
end

-- "Drums, bar 5", counted as in the ruler: a project may begin with another bar than 1.
local function place_text(track, position)
  local JUST_AFTER = 1e-6 -- a place on a bar line belongs to the bar that begins there
  local BARS_AND_BEATS = 1
  local time = position + JUST_AFTER
  local beat = r.TimeMap2_timeToBeats(0, time)
  local bar = r.format_timestr_pos(time, "", BARS_AND_BEATS):match("^%-?%d+")
  local text = (track and Library.track_name(track) or "New track") .. ", bar " .. bar
  if beat >= 0.01 then
    text = text .. (" beat %.4g"):format(floor((beat + 1) * 100 + 0.5) / 100)
  end
  return text
end
Library.place_text = place_text

-- Puts a loop into the project in one undo step. track nil: onto a new track at new_track_place;
-- last_of_stack: see Loops.behind. Returns true if it worked.
local function drop_loop(loop, track, position, new_track_place, last_of_stack)
  Library.stop_playing()
  if Library.is_recording() then
    say("Not while recording.", true)
    return false
  end
  local why_not = track and Loops.why_not(track, loop)
  if why_not then
    say(why_not, true)
    return false
  end
  local item, on_track, is_new
  ui.change("Add " .. (loop.loop and "loop " or "") .. loop.name, function()
    item, on_track, is_new = Loops.place(loop, track, position, new_track_place, last_of_stack)
    return item ~= nil
  end)
  if not item then
    local why = on_track
    say(why, true)
    return false
  end
  if is_new then
    r.TrackList_AdjustWindows(false)
  end
  if is_new and loop.midi then
    say(loop.name .. " is on a new track. Choose an instrument for it.", false, 6)
  else
    say(loop.name .. ": " .. place_text(on_track, position), false, 4)
  end
  return true
end
Library.drop_loop = drop_loop

-- the loop that was placed last: {id, position, time}
local last_placed = { time = 0 }

-- Puts a loop at the playhead: on the selected track if that is right for it, else, or with
-- on_new_track, on a new one below it.
function Library.put_loop(loop, on_new_track)
  local position, now = Loops.here(), r.time_precise()
  if last_placed.id == loop.id and now - last_placed.time < REPEAT_TIME then
    local is_playing = r.GetPlayState() & PLAYING ~= 0
    if is_playing or abs(last_placed.position - position) < 1e-6 then
      last_placed.time = now
      return
    end
  end
  local track = not on_new_track and Loops.track_for(loop) or nil
  if track and Loops.is_there(track, loop, position) then
    last_placed = { id = loop.id, position = position, time = now }
    say(loop.name .. " is here already.", false, 4)
    return
  end
  local new_track_place, last_of_stack
  if not track then
    new_track_place, last_of_stack = Loops.behind()
  end
  if drop_loop(loop, track, position, new_track_place, last_of_stack) then
    last_placed = { id = loop.id, position = position, time = r.time_precise() }
  end
end
