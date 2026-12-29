-- Smart Controls, part of the engine: the layouts for a plug-in in all projects. Those that come with
-- ReaPertino and the user's own standards, and whether a control can be heard now. Loaded by
-- reapertino_smart_engine.lua.
--
-- The prepared layouts: reapertino_smart_sets.lua. How to add one is explained there.
-- The standards: one file per plug-in, Data/ReaPertinoSmartControls/<plug-in>.txt in REAPER's folder,
-- in the format of reapertino_smart_engine_format.lua.
local r = reaper
local HERE = debug.getinfo(1, "S").source:match("^@(.*[/\\])")
local SETS = dofile(HERE .. "reapertino_smart_sets.lua")
local abs = math.abs

-- a value counts as above, below or not equal when it differs by more than this
local TOLERANCE = 1e-3

local FOLDER = r.GetResourcePath() .. "/Data/ReaPertinoSmartControls/"
local MAX_FILE_SIZE = 1 << 20
-- this value changes with every standard that is saved or removed, so other copies of the engine
-- read them again
local LIVE_SECTION, LIVE_KEY = "ReaPertinoLive", "SmartStandards"

return function(E)
  -- ---------------- The prepared layouts ----------------

  E.prepared = {} -- key of the plug-in -> list of groups, in the form of an own layout
  -- What the sets say about when a parameter is heard, and which one wakes a filter. It counts for
  -- every layout with this parameter, also the user's own. Key -> ident -> "needs" or "wake" of the
  -- set
  local needs, wakes = {}, {}

  -- one entry of a set -> a control
  local function control_of(entry)
    local label, ident, name, default = entry[1], entry[2], entry[3], entry[4]
    local targets = {
      { ident = ident, name = name, nth = entry.nth or 1, lo = 0, hi = 1, def = default },
    }
    for _, switch in ipairs(entry.more or {}) do
      local value = switch[3]
      targets[#targets + 1] = {
        ident = switch[1],
        name = switch[2],
        nth = 1,
        lo = value,
        hi = value,
        def = value,
        on = true, -- only set when it is off, see E.set
      }
    end
    return {
      label = label,
      kind = entry.kind,
      curve = entry.curve or 1,
      live = entry.live,
      maps = targets,
    }
  end

  for _, set in ipairs(SETS) do
    local groups, set_needs, set_wakes = {}, {}, {}
    for i, entries in ipairs(set.groups) do
      groups[i] = { title = entries[1] }
      for j = 2, #entries do
        local entry = entries[j]
        local ident = entry[2]
        groups[i][j - 1] = control_of(entry)
        set_needs[ident], set_wakes[ident] = entry.needs, entry.wake
      end
    end
    for key in set.keys:gmatch("%S+") do
      E.prepared[key], needs[key], wakes[key] = groups, set_needs, set_wakes
    end
  end

  -- ---------------- Can a control be heard? ----------------

  -- the name of the filter that this parameter wakes, when it is asleep now. Else nil
  function E.sleeping_filter(track, target)
    local filters = wakes[target.f.key]
    local filter = filters and filters[E.stable_ident(target.ident)]
    if filter and E.is_sleeping(track, target.f, filter) then
      return filter
    end
  end

  local function is_any_filter_asleep(track, plugin)
    for _, filter in pairs(wakes[plugin.key]) do
      if E.is_sleeping(track, plugin, filter) then
        return true
      end
    end
    return false
  end

  -- is {ident, ">", "<" or "~", limit} or {"awake"} true? A parameter that is not there does not
  -- count against it
  local function is_met(track, plugin, condition)
    local ident, comparison, limit = condition[1], condition[2], condition[3]
    if ident == "awake" then
      return not is_any_filter_asleep(track, plugin)
    end
    local param = E.scan(track, plugin).by_ident[ident]
    if not param then
      return true
    end
    local value = E.value_now(track, plugin, param)
    if comparison == ">" then
      return value > limit + TOLERANCE
    elseif comparison == "<" then
      return value < limit - TOLERANCE
    end
    return abs(value - limit) > TOLERANCE
  end

  -- Why nobody hears this control now, because another parameter is off. nil: it is heard, as far as
  -- is known
  function E.asleep(track, control)
    local main = control.main
    local requirements = main and needs[main.f.key]
    requirements = requirements and requirements[E.stable_ident(main.ident)]
    if not requirements or not E.there(track, main.f) then
      return nil
    end
    for _, requirement in ipairs(requirements) do
      local reason = requirement[1]
      local met = false
      for i = 2, #requirement do
        met = met or is_met(track, main.f, requirement[i])
      end
      if not met then
        return reason
      end
    end
    return nil
  end

  -- ---------------- The user's standards ----------------

  E.data = FOLDER

  function E.version()
    return r.GetExtState(LIVE_SECTION, LIVE_KEY)
  end
  local function set_new_version()
    r.SetExtState(LIVE_SECTION, LIVE_KEY, tostring(r.time_precise()), false)
  end

  local function path_of(key)
    local file_name = key:gsub("[^%w]", function(char)
      return ("_%02x"):format(char:byte())
    end)
    return FOLDER .. file_name:sub(1, 120) .. ".txt"
  end

  local function read_standard(key)
    local file = io.open(path_of(key), "rb")
    if not file then
      return nil
    end
    local text = file:read(MAX_FILE_SIZE) or ""
    file:close()
    local record = E.read_text(text)[1]
    if record and record.key == key and #record.groups > 0 then
      return record.groups
    end
  end

  -- the user's layout for the plug-in with this key (E.key), or nil
  local standards, version_read = {}, nil
  function E.standard(key)
    if version_read ~= E.version() then
      standards, version_read = {}, E.version()
    end
    if standards[key] == nil then
      standards[key] = read_standard(key) or false
    end
    return standards[key] or nil
  end

  -- a copy of a layout without what only this track has: parameters in other plug-ins
  local function without_other_plugins(groups)
    groups = E.copy(groups)
    for i = #groups, 1, -1 do
      local group = groups[i]
      for j = #group, 1, -1 do
        local targets = group[j].maps
        for k = #targets, 1, -1 do
          if targets[k].guid then
            table.remove(targets, k)
          end
        end
        if #targets == 0 then
          table.remove(group, j)
        end
      end
      if #group == 0 then
        table.remove(groups, i)
      end
    end
    return groups
  end

  -- makes the layout of a block the standard for its plug-in. -> true, or false and why
  function E.save_standard(block)
    local groups = without_other_plugins(block.def)
    if #groups == 0 then
      return false, "There are no controls to keep."
    end
    local text = E.write_text({ { guid = "", key = block.key, groups = groups } }, nil, nil, ";\n")
    r.RecursiveCreateDirectory(FOLDER:sub(1, -2), 0)
    local path = path_of(block.key)
    local new_path = path .. ".tmp"
    local file, why = io.open(new_path, "wb")
    if not file then
      return false, "The file cannot be written: " .. tostring(why)
    end
    -- the new file takes the place of the old one when it is complete
    local written = file:write(text .. "\n")
    local closed = file:close()
    if not written or not closed or not os.rename(new_path, path) then
      os.remove(new_path)
      return false, "The file cannot be written: " .. path
    end
    set_new_version()
    return true
  end

  -- -> true, or false and why
  function E.remove_standard(key)
    local ok, why = os.remove(path_of(key))
    set_new_version()
    if ok then
      return true
    end
    return false, "The file cannot be removed: " .. tostring(why)
  end
end
