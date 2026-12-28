-- Smart Controls, part of the engine: a layout for a plug-in that nobody has prepared. Takes the
-- parameters with the most telling names. Loaded by reapertino_smart_engine.lua.
local r = reaper

local MAX_CONTROLS = 16
-- so many parameters are looked at, some plug-ins have thousands
local MAX_CANDIDATES = 400

-- the more points a name gets, the sooner the parameter has a control. Every word counts that is in
-- the name
local POINTS = {
  { "cutoff", 9 },
  { "macro", 9 },
  { "mix", 6 },
  { "dry", 5 },
  { "wet", 5 },
  { "reson", 8 },
  { "attack", 7 },
  { "decay", 7 },
  { "sustain", 7 },
  { "release", 7 },
  { "drive", 7 },
  { "volume", 6 },
  { "output", 5 },
  { "gain", 5 },
  { "level", 4 },
  { "thresh", 9 },
  { "ratio", 9 },
  { "freq", 6 },
  { "feedback", 6 },
  { "time", 5 },
  { "size", 5 },
  { "depth", 5 },
  { "rate", 5 },
  { "amount", 5 },
  { "tone", 6 },
  { "detune", 5 },
  { "width", 4 },
  { "filter", 3 },
  { "env", 2 },
  { "tune", 2 },
  { "glide", 3 },
  { "portamento", 3 },
}

-- parameters that are no use on a knob, as Lua patterns
local USELESS = {
  "midi cc",
  "^midi ch",
  "^cc ?%d",
  "^controller %d",
  "^bypass",
  "^delta$",
  "^program$",
  "reserved",
  "^resvd",
  "unused",
  "deprecated",
  "^buffer size",
  "^sample rate",
  "^signin",
  "^audin",
  "metering",
  "oversampl",
  "preload",
  "freewheel",
  "aftertouch",
  "pitch ?bend",
  "^multichannel",
  -- samplers, Cardinal: settings and meters
  "^level %d+$",
  "polyphony",
  "scala",
  "quality",
  "stretched tuning",
  "cancels release",
  "rate limit",
  "^editor open",
}
-- idents of the parameters that REAPER adds to every plug-in
local FROM_REAPER = { bypass = true, wet = true, delta = true }

-- the sound file of sfizz: how long its path counts, and how much of the file is read
local SFZ_PATH_COUNTS_FOR = 2 -- seconds
local SFZ_MAX_FILES, SFZ_MAX_DEPTH, SFZ_MAX_SIZE = 40, 4, 1 << 20

return function(E)
  -- ---------------- Which parameters ----------------

  function E.useless(name)
    name = name:lower()
    if not name:find("%w") then
      return true
    end
    for _, pattern in ipairs(USELESS) do
      if name:find(pattern) then
        return true
      end
    end
    return false
  end

  -- numbers of all parameters that could stand on a knob
  function E.candidates(track, plugin)
    local scan = E.scan(track, plugin)
    if scan.candidates then
      return scan.candidates
    end
    local candidates = {}
    for param = 0, plugin.count - 1 do
      if #candidates >= MAX_CANDIDATES then
        break
      end
      local ident = E.stable_ident(scan.ident[param] or "")
      if not FROM_REAPER[ident] and not E.useless(scan.name[param] or "") then
        candidates[#candidates + 1] = param
      end
    end
    scan.candidates = candidates
    return candidates
  end

  -- the candidates, those with the most points first
  local function best_first(candidates, scan)
    local rated = {}
    for i, param in ipairs(candidates) do
      local name, points = scan.name[param]:lower(), 0
      for _, word in ipairs(POINTS) do
        if name:find(word[1], 1, true) then
          points = points + word[2]
        end
      end
      -- of two with the same points the earlier one comes first
      rated[i] = { param = param, points = points - i / 1000 }
    end
    table.sort(rated, function(a, b)
      return a.points > b.points
    end)
    local sorted = {}
    for i, one in ipairs(rated) do
      sorted[i] = one.param
    end
    return sorted
  end

  -- ---------------- sfizz ----------------
  -- sfizz calls its parameters "Controller 20" also when the sound names them. The names stand in
  -- the file of the sound: label_cc20=Brightness

  local sfz_paths = {} -- GUID of the plug-in -> {path, read_at}

  -- path of the sound, "" when there is none
  function E.sfz_path(track, plugin)
    local known, now = sfz_paths[plugin.guid], r.time_precise()
    if known and now - known.read_at < SFZ_PATH_COUNTS_FOR then
      return known.path
    end
    -- the state begins with 8 bytes, then comes its version (8 bytes), then the path
    local ok, version, path = pcall(string.unpack, "<I8s4", E.plugin_state(track, plugin), 9)
    if ok and version == 5 then
      path = path:gsub("%z", "")
    else
      path = ""
    end
    sfz_paths[plugin.guid] = { path = path, read_at = now }
    return path
  end

  -- the text of a sound file with all files that it includes, without comments
  local function read_sfz(path)
    local folder = path:match("^(.*[/\\])") or ""
    local files_read = 0
    local function read(file_path, depth)
      files_read = files_read + 1
      if files_read > SFZ_MAX_FILES then
        return ""
      end
      local file = io.open(file_path, "rb")
      if not file then
        return ""
      end
      local text = file:read(SFZ_MAX_SIZE) or ""
      file:close()
      text = text:gsub("//[^\r\n]*", "")
      if depth > SFZ_MAX_DEPTH then
        return text
      end
      text = text:gsub('#include%s*"([^"\r\n]+)"', function(included)
        return read(folder .. included:gsub("\\", "/"), depth + 1)
      end)
      return text
    end
    return read(path, 0)
  end

  -- the lines "#define $NAME value" -> list of {name, value}, long names first, because a short one
  -- can be the beginning of a long one
  local function read_defines(text)
    local defines = {}
    for name, value in text:gmatch("#define%s+(%$[%w_]+)%s+(%S+)") do
      defines[#defines + 1] = { name = name, value = value }
    end
    table.sort(defines, function(a, b)
      return #a.name > #b.name
    end)
    return defines
  end

  local last_labels = {} -- {path, labels} of the file that was read last

  -- list of {controller = number, name} in the order of the file
  local function sfz_labels(path)
    if last_labels.path == path then
      return last_labels.labels
    end
    local labels, seen = {}, {}
    local text = path ~= "" and read_sfz(path) or ""
    local defines = read_defines(text)
    for line in text:gmatch("[^\r\n]+") do
      if line:find("label_cc", 1, true) then
        for _, define in ipairs(defines) do
          local pattern = define.name:gsub("%$", "%%$")
          local value = define.value:gsub("%%", "%%%%")
          line = line:gsub(pattern, value)
        end
        -- a label ends in front of the next word with "="
        line = line .. " x="
        local from = 1
        while true do
          local start, stop, controller = line:find("label_cc(%d+)=", from)
          if not start then
            break
          end
          local name = line:sub(stop + 1):match("^(.-)%s+[%w_]+=") or ""
          name = name:gsub("%s*<.*$", "")
          controller = tonumber(controller)
          if name ~= "" and not seen[controller] then
            seen[controller] = true
            labels[#labels + 1] = { controller = controller, name = name }
          end
          from = stop + 1
        end
      end
    end
    last_labels = { path = path, labels = labels }
    return labels
  end

  local function sfizz_controls(track, plugin)
    local scan = E.scan(track, plugin)
    local controls = {}
    for _, label in ipairs(sfz_labels(E.sfz_path(track, plugin))) do
      local params = scan.by_name["Controller " .. label.controller]
      if params and #controls < MAX_CONTROLS then
        controls[#controls + 1] =
          { label = label.name, curve = 1, maps = { E.describe(track, plugin, params[1]) } }
      end
    end
    return controls
  end

  -- ---------------- The layout ----------------

  local function telling_controls(track, plugin)
    local scan, candidates = E.scan(track, plugin), E.candidates(track, plugin)
    if #candidates > MAX_CONTROLS then
      candidates = best_first(candidates, scan)
    end
    local chosen = {}
    for _, param in ipairs(candidates) do
      if #chosen >= MAX_CONTROLS then
        break
      end
      local _, _, is_dead = E.kind(track, plugin, param)
      if not is_dead then
        chosen[#chosen + 1] = param
      end
    end
    table.sort(chosen)
    local controls = {}
    for i, param in ipairs(chosen) do
      controls[i] =
        { label = scan.name[param], curve = 1, maps = { E.describe(track, plugin, param) } }
    end
    return controls
  end

  -- -> list with one group, or an empty one
  function E.automatic(track, plugin)
    local controls = {}
    if plugin.key == "sfizz" then
      controls = sfizz_controls(track, plugin)
    end
    if #controls == 0 then
      controls = telling_controls(track, plugin)
    end
    if #controls == 0 then
      return {}
    end
    controls.title = "Controls"
    return { controls }
  end
end
