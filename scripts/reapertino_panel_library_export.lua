-- "Add Region to Loops" in the library panel: asks for name, instrument and key, then writes the
-- selected regions one after the other. How a region becomes a file: reapertino_loop_export.lua.
local Library = ...
local r = reaper
local ui, Loops = Library.ui, Library.Loops
local say = ui.say

local EXT_SECTION = "ReaPertino"
local BUTTON_OK = 0
-- seconds of work each time the panel runs
local STEP_TIME = 0.01

-- What is being written, or nil:
--   waiting     list of {region, name, kind, key}
--   is_writing  the first one is being written
--   done, path  how many were written, and the file of the last one
--   left, why   how many were left out, and the first or last reason
local work

-- ---------------- The questions ----------------

-- The selected regions that can become loops, how many cannot, and why the first of those cannot.
local function selected_regions()
  local regions, left, why = {}, 0, nil
  for i = 0, r.CountSelectedMediaItems(0) - 1 do
    local region, why_not = Loops.describe(r.GetSelectedMediaItem(0, i))
    if region then
      regions[#regions + 1] = region
    else
      left = left + 1
      why = why or why_not
    end
  end
  return regions, left, why
end

local function is_drums(region)
  return region.kind == "drums" or region.kind == "perc"
end

-- The title of the instrument if it is the same for all regions, else "".
local function common_instrument(regions)
  local kind = regions[1].kind
  for _, region in ipairs(regions) do
    if region.kind ~= kind then
      return ""
    end
  end
  return kind and Loops.kind[kind] or ""
end

-- The key of the project if it was set and one of the regions has a pitch, else "".
local function suggested_key(regions)
  local _, project_key = r.GetProjExtState(0, EXT_SECTION, "key")
  if project_key ~= "" then
    for _, region in ipairs(regions) do
      if not is_drums(region) then
        return Loops.key_name(Loops.project_key())
      end
    end
  end
  return ""
end

local function trim(text)
  return (text:gsub("^%s+", ""):gsub("%s+$", ""))
end

local function instrument_by_title(title)
  local found
  for _, kind in ipairs(Loops.KINDS) do
    if kind[2]:lower() == title:lower() then
      found = kind[1]
    end
  end
  return found
end

local function instrument_titles()
  local titles = {}
  for _, kind in ipairs(Loops.KINDS) do
    titles[#titles + 1] = kind[2]
  end
  return table.concat(titles, ", ")
end

-- Shows the window. name nil: does not ask for it. Returns nil when it was cancelled.
local function ask(title, name, instrument, key)
  local captions = "Instrument:,Key (like Am or F#):"
  local values = instrument .. "\n" .. key
  local count = 2
  if name then
    captions, values, count = "Name:," .. captions, name .. "\n" .. values, 3
  end
  -- a line for each value: a name may hold commas. REAPER adds empty ones behind a name with a
  -- single quote
  captions = captions .. ",extrawidth=180,separator=\n"
  local ok, answer = r.GetUserInputs(title, count, captions, values)
  if not ok then
    return nil
  end
  local lines = {}
  for line in (answer .. "\n"):gmatch("([^\n]*)\n") do
    lines[#lines + 1] = line
  end
  if name then
    name = Loops.file_name(table.remove(lines, 1) or "")
  end
  return { name = name, instrument = trim(lines[1] or ""), key = lines[2] or "" }
end

-- ---------------- The work ----------------

-- Asks until the answers can be used, then the regions wait for Library.step_export.
function Library.export_regions()
  if Library.is_recording() then
    say("Not while recording.", true)
    return
  elseif work then
    say("The last loops are still being written.", true)
    return
  end
  local regions, left, why = selected_regions()
  if #regions == 0 then
    say(why or "Select a region first.", true)
    return
  end
  -- several regions keep their names, only a single one is asked for
  local is_single = #regions == 1
  local title = is_single and "Add Region to Loops" or ("Add %d Regions to Loops"):format(#regions)
  local answers = {
    name = is_single and regions[1].name or nil,
    instrument = common_instrument(regions),
    key = suggested_key(regions),
  }
  local kind, key
  repeat
    answers = ask(title, answers.name, answers.instrument, answers.key)
    if not answers then
      return
    end
    local has_key = answers.key:find("%S")
    kind = instrument_by_title(answers.instrument)
    key = has_key and Loops.key_of(answers.key, true) or nil
    local problem
    if is_single and (not answers.name:find("%S") or answers.name:sub(1, 1) == ".") then
      problem = "The loop needs a name."
      answers.name = regions[1].name
    elseif answers.instrument ~= "" and not kind then
      problem = "This instrument is not known. There are:\n"
        .. instrument_titles()
        .. "\n\nLeave it empty if none fits."
    elseif has_key and not key then
      problem = "Write the key like C, F#, Bb or Am."
    end
    if problem then
      r.MB(problem, title, BUTTON_OK)
    end
  until not problem

  work = { waiting = {}, done = 0, left = left, why = why }
  for i, region in ipairs(regions) do
    if is_single then
      work.waiting[i] = { region, answers.name, kind, key }
    else
      -- drums have no key
      local own_key = not is_drums(region) and key or nil
      work.waiting[i] = { region, region.name, kind or region.kind, own_key }
    end
  end
  if is_single then
    say("Writing " .. answers.name .. " …")
  else
    say(("Writing %d loops …"):format(#regions))
  end
end

local function say_result(result)
  if result.left == 0 and result.done == 1 then
    local name = result.path:match("([^/]+)%.%w+$") or result.path
    say("Saved in My Loops: " .. name, false, 6)
  elseif result.done == 0 then
    say(result.why, true)
  else
    local text = ("Saved in My Loops: %d. "):format(result.done)
    if result.left > 0 then
      text = text .. ("Left out: %d. "):format(result.left) .. (result.why or "")
    end
    say(text, result.left > 0, 8)
  end
end

-- Goes on writing.
function Library.step_export()
  if not work then
    return
  end
  if work.is_writing then
    if not Loops.export_step(STEP_TIME) then
      return
    end
    work.is_writing = false
    local result = Loops.exported
    if result.path then
      work.done, work.path = work.done + 1, result.path
    else
      work.left, work.why = work.left + 1, result.why
    end
  end
  local next_one = table.remove(work.waiting, 1)
  if next_one then
    local region, name, kind, key = table.unpack(next_one, 1, 4)
    if r.ValidatePtr2(0, region.item, "MediaItem*") then
      Loops.export(region, name, kind, key)
      work.is_writing = true
    else
      work.left, work.why = work.left + 1, "The region is gone."
    end
    return
  end
  local result = work
  work = nil
  if result.path then
    Library.views.loops.chosen = result.path
    Library.look_for_loops_again()
  end
  say_result(result)
end
