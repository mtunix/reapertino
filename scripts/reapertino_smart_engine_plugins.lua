-- Smart Controls, part of the engine: the plug-ins of a track, and finding a parameter again.
-- Loaded by reapertino_smart_engine.lua, which also explains the words "plug-in" and "target".
--
-- A parameter is never kept by its number alone, because numbers change with new versions of a
-- plug-in. It is found by the ident that the plug-in gives it, then by its name.
local r = reaper

local MAX_CONTAINER_DEPTH = 8
-- REAPER adds up to three parameters of its own (Bypass, Wet, Delta). A plug-in with no more than
-- these has none of its own, or it could not be loaded
local REAPER_PARAMS = 3
local MAX_KEPT_SCANS = 200

return function(E)
  local Plugins = E.plugins

  function E.alive(track)
    return track and r.ValidatePtr2(0, track, "MediaTrack*")
  end

  -- a named setting of a plug-in ("fx_ident", "vst_chunk" ...), "" when it has none
  function E.config(track, fx, name)
    local ok, value = r.TrackFX_GetNamedConfigParm(track, fx, name)
    return ok and value or ""
  end
  local config = E.config

  -- ---------------- The plug-ins of a track ----------------

  -- "VST3i: TAL U-No-LX-V2 (TAL-Togu Audio Line)" -> "talunolxv2": the same for all formats of a
  -- plug-in. Settings of the user are kept under this key, so it never changes
  function E.key(full_name)
    local AS_BEFORE = true
    local key = Plugins.parse(full_name, AS_BEFORE):lower():gsub("[^%w\x80-\xFF]", "")
    if key == "" then
      return "x"
    end
    return key
  end

  -- calls fn(fx) for every plug-in inside a container, not for those deeper inside
  local function each_inside(track, container, fn)
    local count = tonumber(config(track, container, "container_count")) or 0
    for i = 0, count - 1 do
      local fx = tonumber(config(track, container, "container_item." .. i))
      if fx then
        fn(fx)
      end
    end
  end

  local function state_of(track, fx, param_count, is_container)
    if r.TrackFX_GetOffline(track, fx) then
      return "offline"
    end
    if
      not is_container
      and param_count <= REAPER_PARAMS
      and config(track, fx, "fx_ident") == ""
    then
      return "missing"
    end
    if not r.TrackFX_GetEnabled(track, fx) then
      return "bypassed"
    end
    return "ok"
  end

  -- all plug-ins of a track, also those in containers. Instruments come first, then the others in
  -- the order of the sound. The fields are explained in reapertino_smart_engine.lua
  function E.chain(track)
    local all, seen = {}, {}
    local function add(fx, depth)
      local full_name = config(track, fx, "fx_name")
      if full_name == "" then
        local _, name = r.TrackFX_GetFXName(track, fx, "")
        full_name = name
      end
      local short, _, kind, is_instrument = Plugins.parse(full_name)
      local key = E.key(full_name)
      seen[key] = (seen[key] or 0) + 1
      local is_container = tonumber(config(track, fx, "container_count")) ~= nil
      local param_count = r.TrackFX_GetNumParams(track, fx)
      all[#all + 1] = {
        fx = fx,
        guid = r.TrackFX_GetFXGUID(track, fx) or "",
        key = key,
        nth = seen[key],
        name = Plugins.slot_name(track, fx),
        short = short,
        kind = kind,
        instrument = is_instrument,
        count = param_count,
        container = is_container,
        state = state_of(track, fx, param_count, is_container),
      }
      if is_container and depth < MAX_CONTAINER_DEPTH then
        each_inside(track, fx, function(inner)
          add(inner, depth + 1)
        end)
      end
    end
    -- without those that belong to a switch of a ReaEQ and to Live Loops: they have nothing to set
    for _, fx in ipairs(Plugins.slots.that_count(track)) do
      add(fx, 0)
    end

    local sorted = {}
    for _, plugin in ipairs(all) do
      if plugin.instrument then
        sorted[#sorted + 1] = plugin
      end
    end
    for _, plugin in ipairs(all) do
      if not plugin.instrument then
        sorted[#sorted + 1] = plugin
      end
    end
    return sorted
  end

  -- the GUIDs of all plug-ins as one text, also those in containers: much faster than E.chain
  function E.guids(track)
    local guids = {}
    local function add(fx, depth)
      guids[#guids + 1] = r.TrackFX_GetFXGUID(track, fx) or ""
      if depth < MAX_CONTAINER_DEPTH then
        each_inside(track, fx, function(inner)
          add(inner, depth + 1)
        end)
      end
    end
    for fx = 0, r.TrackFX_GetCount(track) - 1 do
      add(fx, 0)
    end
    return table.concat(guids, " ")
  end

  -- is this still the plug-in it was? Asked before every change
  function E.there(track, plugin)
    return E.alive(track) and plugin and r.TrackFX_GetFXGUID(track, plugin.fx) == plugin.guid
  end

  -- can its parameters be read and turned?
  function E.is_online(plugin)
    return plugin.state == "ok" or plugin.state == "bypassed"
  end

  -- ---------------- The parameters of a plug-in ----------------

  -- "319:1945359057" -> "1945359057": the number in front is only the place in the list
  function E.stable_ident(ident)
    return ident:match("^%d+:(.*)$") or ident
  end
  local stable_ident = E.stable_ident

  -- The names and idents of all parameters, read once: some plug-ins have thousands.
  -- {name = {number -> name}, ident = {number -> ident}, by_ident = {ident -> number},
  -- by_name = {name -> list of numbers}}
  local scans, scan_count = {}, 0
  function E.scan(track, plugin)
    local id = plugin.guid .. "/" .. plugin.count
    local scan = scans[id]
    if scan then
      return scan
    end
    if scan_count > MAX_KEPT_SCANS then
      scans, scan_count = {}, 0
    end
    scan = { ident = {}, name = {}, by_ident = {}, by_name = {} }
    for param = 0, plugin.count - 1 do
      local _, ident = r.TrackFX_GetParamIdent(track, plugin.fx, param)
      local _, name = r.TrackFX_GetParamName(track, plugin.fx, param, "")
      scan.ident[param] = ident
      scan.name[param] = name
      ident = stable_ident(ident)
      if not scan.by_ident[ident] then
        scan.by_ident[ident] = param
      end
      local same_name = scan.by_name[name]
      if not same_name then
        same_name = {}
        scan.by_name[name] = same_name
      end
      same_name[#same_name + 1] = param
    end
    scans[id] = scan
    scan_count = scan_count + 1
    return scan
  end
  local scan_of = E.scan

  function E.forget(plugin)
    scans[plugin.guid .. "/" .. plugin.count] = nil
  end

  -- the number of the parameter that a target ({ident, name, nth}) means, or nil
  function E.find(track, plugin, target)
    if plugin.count <= REAPER_PARAMS and not plugin.container then
      return nil
    end
    local scan = scan_of(track, plugin)
    local ident = stable_ident(target.ident)
    local by_ident = scan.by_ident[ident]
    local same_name = scan.by_name[target.name]
    -- old formats make the ident ("_Attack") from the name, so it can come twice
    local ident_may_repeat = ident:sub(1, 1) == "_" and same_name and #same_name > 1
    if by_ident and scan.name[by_ident] == target.name and not ident_may_repeat then
      return by_ident
    end
    if same_name then
      return same_name[target.nth or 1] or same_name[1]
    end
    -- the same parameter, but it calls itself something else now
    if by_ident then
      return by_ident
    end
    -- ReaEQ and friends: the name changes with the type of the band, the place stays
    local place = tonumber(target.ident:match("^(%d+):_"))
    local first_word = target.name:match("^%a+")
    if
      place
      and first_word
      and scan.name[place]
      and scan.name[place]:match("^%a+") == first_word
    then
      return place
    end
  end

  -- which one of the parameters with the same name
  local function nth_of_name(scan, param)
    for i, other in ipairs(scan.by_name[scan.name[param]] or {}) do
      if other == param then
        return i
      end
    end
    return 1
  end

  -- the number of a parameter -> a target as it is kept, or nil
  function E.describe(track, plugin, param)
    local scan = scan_of(track, plugin)
    if not scan.ident[param] then
      return nil
    end
    return {
      ident = scan.ident[param],
      name = scan.name[param],
      nth = nth_of_name(scan, param),
      lo = 0,
      hi = 1,
    }
  end
end
