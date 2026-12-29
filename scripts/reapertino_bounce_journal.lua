-- Bounce Regions in Place: writes down what is different in the project for a moment, and takes it
-- back. Used by reapertino_bounce_render.lua.
--
--   local journal = Journal.new()
--   journal:set_track(track, "B_MUTE", 1)
--   journal:take_back()
local Helpers = ...
local r = reaper

local Journal = {}
Journal.__index = Journal

-- A journal is a list of functions, each takes one change back.
function Journal.new()
  return setmetatable({}, Journal)
end

function Journal:add(take_back)
  self[#self + 1] = take_back
end

-- Takes everything back, the last change first. Goes on after an error and raises it at the end.
function Journal:take_back()
  local first_problem
  for i = #self, 1, -1 do
    local ok, problem = pcall(self[i])
    self[i] = nil
    if not ok then
      first_problem = first_problem or problem
    end
  end
  if first_problem then
    error(first_problem, 0)
  end
end

function Journal:set_track(track, name, value)
  local old = Helpers.track_value(track, name)
  if old == value then
    return
  end
  self:add(function()
    r.SetMediaTrackInfo_Value(track, name, old)
  end)
  r.SetMediaTrackInfo_Value(track, name, value)
end

function Journal:set_send(track, category, i, name, value)
  local old = Helpers.send_value(track, category, i, name)
  if old == value then
    return
  end
  self:add(function()
    r.SetTrackSendInfo_Value(track, category, i, name, old)
  end)
  r.SetTrackSendInfo_Value(track, category, i, name, value)
end

function Journal:set_project(name, value)
  local old = r.GetSetProjectInfo(0, name, 0, false)
  if old == value then
    return
  end
  self:add(function()
    r.GetSetProjectInfo(0, name, old, true)
  end)
  r.GetSetProjectInfo(0, name, value, true)
end

function Journal:set_project_text(name, text)
  local _, old = r.GetSetProjectInfo_String(0, name, "", false)
  if old == text then
    return
  end
  self:add(function()
    r.GetSetProjectInfo_String(0, name, old, true)
  end)
  r.GetSetProjectInfo_String(0, name, text, true)
end

-- Mutes a region. To set the mute button takes away the solo of a region, which comes back too.
function Journal:mute_region(item)
  local solo = Helpers.item_value(item, "C_MUTE_SOLO")
  local was_muted = Helpers.item_value(item, "B_MUTE_ACTUAL")
  if was_muted > 0 and solo >= 0 then
    return
  end
  self:add(function()
    r.SetMediaItemInfo_Value(item, "B_MUTE_ACTUAL", was_muted)
    if solo ~= 0 then
      r.SetMediaItemInfo_Value(item, "C_MUTE_SOLO", solo)
    end
  end)
  r.SetMediaItemInfo_Value(item, "B_MUTE", 1)
end

return Journal
