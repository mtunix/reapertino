-- The parameters of the theme that our scripts write (define_parameter in theme/rtconfig). A theme
-- cannot ask REAPER for much, so scripts tell it numbers. REAPER knows a parameter only by its place
-- in the theme, and with another theme the places are others: only this file knows where they are
-- and when to look again. The values live in memory, nothing is saved.
--
--   local theme = dofile(HERE .. "reapertino_theme_parameters.lua").of({ "lgBar", "lgIcon#" })
--   if theme.find() then                      -- each time before something is told
--     changed = theme.tell("lgBar", 1)        -- true when the theme did not have this value yet
--     changed = theme.tell("lgIcon#", 5, 12)  -- lgIcon12
--   end
--
-- Whoever has changed something makes REAPER draw it: what that takes is different for the track
-- list, the mixer and the control bar.
-- Used by reapertino_control_bar_state.lua, reapertino_track_icons.lua, reapertino_mixer_names.lua
-- and reapertino_header_level.lua.
local r = reaper

local ThemeParameters = {}

local WITHOUT_NUMBER = "" -- stands for the number of a single parameter

-- names: "lgBar", or "lgIcon#" for lgIcon0, lgIcon1 ...
-- trusts_memory: compares with what it has told last and does not ask REAPER. Then a value that
-- somebody else has changed stays like that until a new one is told
function ThemeParameters.of(names, trusts_memory)
  local theme_file -- the theme that was looked at
  local places = {} -- [one of names][number] = place in that theme
  local name_at = {} -- [place] = the whole name
  local told = {} -- [place] = the value, for trusts_memory
  local last_place -- the highest one
  local look_again = true

  local function forget()
    places, name_at, told, last_place = {}, {}, {}, nil
    for _, name in ipairs(names) do
      places[name] = {}
    end
  end
  forget()

  local function look_up()
    forget()
    local place = 0
    while true do
      local name, _, value = r.ThemeLayout_GetParameter(place)
      if not name then
        break
      end
      local beginning, number = name:match("^(.-)(%d+)$")
      local family = beginning and places[beginning .. "#"]
      if places[name] then
        places[name][WITHOUT_NUMBER] = place
      elseif family then
        family[tonumber(number)] = place
      end
      if places[name] or family then
        name_at[place], told[place], last_place = name, value, place
      end
      place = place + 1
    end
  end

  local theme = {}

  -- Does the present theme have parameters of ours? And true when it was looked at anew, because it
  -- is another one or has them at other places now
  function theme.find()
    local file = r.GetLastColorThemeFile()
    -- what is added or taken away in front of the last one moves it
    if last_place and r.ThemeLayout_GetParameter(last_place) ~= name_at[last_place] then
      look_again = true
    end
    local is_new = look_again or file ~= theme_file
    if is_new then
      theme_file, look_again = file, false
      look_up()
    end
    return last_place ~= nil, is_new
  end

  -- name: one of those given to of(), with its number when it has "#". True when the value is a new
  -- one. A parameter that the theme does not have is no error
  function theme.tell(name, value, number)
    local place = places[name][number or WITHOUT_NUMBER]
    if not place or look_again then
      return false
    end
    local known = told[place]
    if not trusts_memory then
      local present_name, _, present_value = r.ThemeLayout_GetParameter(place)
      if present_name ~= name_at[place] then
        look_again = true -- with the next find()
        return false
      end
      known = present_value
    end
    if known == value then
      return false
    end
    told[place] = value
    r.ThemeLayout_SetParameter(place, value, false)
    return true
  end

  return theme
end

return ThemeParameters
