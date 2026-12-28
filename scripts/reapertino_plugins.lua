-- What the panels know about plug-ins: the list of what REAPER has found, sorted into Logic's
-- categories by name, menus to choose from, and channel strip
-- settings (REAPER calls them FX chains: files in the folder FXChains).
local r = reaper
dofile(debug.getinfo(1, "S").source:match("^@(.*[/\\])") .. "reapertino_compat.lua")
local P = {}

-- "VST3i: Surge XT (Surge Synth Team) (22 out)" -> "Surge XT", "Surge Synth Team", "VST3", true
function P.parse(name)
  local kind, i, rest = name:match("^(%u[%u%d]*)(i?): ?(.+)$")
  if not kind then
    return name, "", "", false
  end
  rest = rest:gsub("%s*%(%d+ ?out%)$", ""):gsub("%s*%([%d%->]+ch%)$", ""):gsub("%s*%(mono%)$", "")
  local short, vendor = rest:match("^(.-)%s*%(([^()]*)%)$")
  if kind == "JS" then -- "Volume Adjustment [utility/volume]" or a path
    short = rest:gsub("%s*%[.-%]$", "")
    vendor = "JSFX"
  end
  if not short or short == "" then
    short, vendor = rest, vendor or ""
  end
  return short, vendor, kind, i == "i"
end
-- the name on a slot: renamed by the user, or the short one
local names = {}
function P.slot_name(t, i)
  local _, n = r.TrackFX_GetFXName(t, i, "")
  local s = names[n]
  if not s then
    s = P.parse(n):gsub("^.*/", "")
    names[n] = s
  end
  return s
end

-- Logic's categories. The first line with a word in the name wins, so special words stand first.
-- Words are plain text, "^" and "$" mark the ends of a word
P.CATEGORIES = {
  "Amps and Pedals",
  "Delay",
  "Distortion",
  "Dynamics",
  "EQ",
  "Filter",
  "Imaging",
  "Metering",
  "MIDI",
  "Modulation",
  "Multi Effects",
  "Pitch",
  "Reverb",
  "Utility",
}
local WORDS = {
  { "MIDI", "midi ^arp arpegg velocit chord sequencer" },
  {
    "Metering",
    "meter analy spectrum loudness oscilloscope tuner correlat goniometer phase_detector profiler latency",
  },
  { "Reverb", "verb ^hall ^plate ^room reflection impulse convol ^shimmer" },
  { "Delay", "delay ^echo compensat ^tap calcitetap" },
  { "EQ", "^eq$ equali parametric ^x8$ ^x16$ ^x32$ ^reaeq shelf_ tilt graphic crossover" },
  {
    "Dynamics",
    "compress limit gate expand dynamic transient deess de-ess leveler leveller ^comp$ ^reacomp ^reaxcomp maximiz ducker sidechain dyna",
  },
  { "Pitch", "pitch tune harmoni octav transpos vocod formant vocal_ " },
  { "Amps and Pedals", "^amp$ ^amps$ cabinet guitar pedal stomp ampsim" },
  {
    "Distortion",
    "distort saturat overdrive ^drive fuzz crush clip tape waveshap exciter tube bitred lo-fi lofi noise_gener halite",
  },
  {
    "Modulation",
    "chorus flang phaser tremolo vibrato rotary leslie ensemble ring_mod modulat autopan auto-pan wah",
  },
  { "Filter", "filter lowpass highpass low-pass high-pass bandpass" },
  { "Imaging", "stereo width pan$ panner image mid/side m/s surround ambison binaural" },
  { "Multi Effects", "effects ^multi container glitch granular beat_ slicer ^artistic" },
}
local function has(name, words)
  for w in words:gmatch("%S+") do
    local a, b = w:sub(1, 1) == "^", w:sub(-1) == "$"
    w = w:gsub("^%^", ""):gsub("%$$", ""):gsub("_", " ")
    local p = 1
    while true do
      local s, e = name:find(w, p, true)
      if not s then
        break
      end
      if
        (not a or s == 1 or not name:sub(s - 1, s - 1):match("%a"))
        and (not b or e == #name or not name:sub(e + 1, e + 1):match("%a"))
      then
        return true
      end
      p = s + 1
    end
  end
  return false
end
function P.category(short, instrument)
  if instrument then
    return "Instrument"
  end
  local n = short:lower()
  for _, w in ipairs(WORDS) do
    if has(n, w[2]) then
      return w[1]
    end
  end
  return "Utility"
end

-- all plug-ins: {name = as REAPER adds it, short, vendor, kind, instrument, category}, sorted. The
-- same plug-in in several formats comes once: CLAP and VST3 first
local all, count
local RANK = { CLAP = 1, VST3 = 2, VST = 3, LV2 = 4, AU = 5, DX = 6, JS = 7 }
function P.all(anew)
  if all and not anew then
    return all
  end
  local best, i = {}, 0
  while true do
    local ok, name, ident = r.EnumInstalledFX(i)
    if not ok then
      break
    end
    i = i + 1
    local short, vendor, kind, inst = P.parse(name)
    if short ~= "" and kind ~= "" then
      local e = {
        name = name,
        short = short,
        vendor = vendor,
        kind = kind,
        instrument = inst,
        ident = ident,
        category = P.category(short, inst),
      }
      local key = (short .. "/" .. (kind == "JS" and ident or tostring(inst))):lower()
      local old = best[key]
      if not old or (RANK[kind] or 9) < (RANK[old.kind] or 9) then
        best[key] = e
      end
    elseif kind == "" and (name == "Container" or name == "Video processor") then
      best[name] = {
        name = name,
        short = name,
        vendor = "Cockos",
        kind = "",
        instrument = false,
        ident = ident,
        category = name == "Container" and "Multi Effects" or "Utility",
      }
    end
  end
  all, count = {}, i
  for _, e in pairs(best) do
    all[#all + 1] = e
  end
  table.sort(all, function(a, b)
    local x, y = a.short:lower(), b.short:lower()
    if x ~= y then
      return x < y
    end
    return a.name < b.name
  end)
  return all
end

-- the menu of a plug-in slot. pick(e) gets the entry. Long groups are divided by vendor
local function group(list, pick)
  local o = {}
  if #list <= 32 then
    for _, e in ipairs(list) do
      o[#o + 1] = {
        e.short,
        function()
          pick(e)
        end,
      }
    end
    return o
  end
  local by, order = {}, {}
  for _, e in ipairs(list) do
    local v = e.vendor ~= "" and e.vendor or "Other"
    if not by[v] then
      by[v] = {}
      order[#order + 1] = v
    end
    table.insert(by[v], e)
  end
  table.sort(order, function(a, b)
    return a:lower() < b:lower()
  end)
  for _, v in ipairs(order) do
    local l = by[v]
    if #l <= 32 then
      local s = {}
      for _, e in ipairs(l) do
        s[#s + 1] = {
          e.short,
          function()
            pick(e)
          end,
        }
      end
      o[#o + 1] = { v, sub = s }
    else
      for a = 1, #l, 30 do
        local s = {}
        for i = a, math.min(a + 29, #l) do
          local e = l[i]
          s[#s + 1] = {
            e.short,
            function()
              pick(e)
            end,
          }
        end
        o[#o + 1] = { v .. ": " .. l[a].short:sub(1, 12) .. " …", sub = s }
      end
    end
  end
  return o
end
function P.menu(instrument, pick)
  local o = {}
  if instrument then
    local l = {}
    for _, e in ipairs(P.all()) do
      if e.instrument then
        l[#l + 1] = e
      end
    end
    return #l > 0 and group(l, pick) or { { "No instruments found", off = true } }
  end
  for _, c in ipairs(P.CATEGORIES) do
    local l, js = {}, {}
    for _, e in ipairs(P.all()) do
      if e.category == c then
        table.insert(e.kind == "JS" and js or l, e)
      end
    end
    if #js > 0 then
      if #l == 0 then
        l = js
      else
        local s = group(l, pick)
        s[#s + 1] = { "-" }
        s[#s + 1] = { "REAPER JSFX", sub = group(js, pick) }
        o[#o + 1] = { c, sub = s }
        l = {}
      end
    end
    if #l > 0 then
      o[#o + 1] = { c, sub = group(l, pick) }
    end
  end
  return o
end

-- channel strip settings
-- ------------------------------------------------------------------------------------------------
local DIR = r.GetResourcePath() .. "/FXChains"
-- why the plug-ins of this track cannot be changed now, or nil. Unfreezing puts the frozen ones
-- back in front of whatever came since then
function P.frozen(t)
  return r.GetMediaTrackInfo_Value(t, "I_FREEZECOUNT") > 0
      and "This track is frozen. Unfreeze it first."
    or nil
end
-- {name, file (below FXChains)} and {name, sub = {...}} for folders. Links may lead back into a
-- folder above or into a whole disk: eight folders deep and 5000 entries are enough
function P.settings(path, rel, depth, above, n)
  path, rel, depth, above, n = path or DIR, rel or "", depth or 0, above or {}, n or { 0 }
  local o, dirs, files, i = {}, {}, {}, 0
  -- forget what REAPER remembers of this folder
  r.EnumerateSubdirectories(path, -1)
  r.EnumerateFiles(path, -1)
  local look = table.concat(
    {
      r.EnumerateFiles(path, 0) or "",
      r.EnumerateSubdirectories(path, 0) or "",
      r.EnumerateSubdirectories(path, 1) or "",
    },
    "\n"
  )
  -- the same as a folder above it: a link that leads back
  if depth > 8 or above[look] and #look > 2 and r.EnumerateSubdirectories(path, 0) then
    return o
  end
  above = setmetatable({ [look] = true }, { __index = above })
  while true do
    local d = r.EnumerateSubdirectories(path, i)
    if not d or n[1] > 5000 then
      break
    end
    if d:sub(1, 1) ~= "." then
      dirs[#dirs + 1] = d
    end
    i = i + 1
    n[1] = n[1] + 1
  end
  i = 0
  while true do
    local f = r.EnumerateFiles(path, i)
    if not f or n[1] > 5000 then
      break
    end
    if f:lower():match("^[^.].*%.rfxchain$") then
      files[#files + 1] = f
    end
    i = i + 1
    n[1] = n[1] + 1
  end
  local function less(a, b)
    return a:lower() < b:lower()
  end
  table.sort(dirs, less)
  table.sort(files, less)
  for _, d in ipairs(dirs) do
    local s = P.settings(path .. "/" .. d, rel .. d .. "/", depth + 1, above, n)
    if #s > 0 then
      o[#o + 1] = { name = d, sub = s }
    end
  end
  for _, f in ipairs(files) do
    o[#o + 1] = { name = f:gsub("%.[^.]*$", ""), file = rel .. f }
  end
  return o
end
-- puts the plug-ins of a setting on a track. keep: they come behind those that are there, else in
-- their place. false when REAPER cannot read it
function P.load(t, file, keep)
  if P.frozen(t) then
    return false
  end
  local n = r.TrackFX_GetCount(t)
  local at = r.TrackFX_AddByName(t, file:gsub("/", package.config:sub(1, 1)), false, -1)
  if at < 0 or r.TrackFX_GetCount(t) == n then
    return false
  end
  if not keep then
    for i = n - 1, 0, -1 do
      r.TrackFX_Delete(t, i)
    end
  end
  r.GetSetMediaTrackInfo_String(
    t,
    "P_EXT:reapertino_setting",
    file:gsub("^.*/", ""):gsub("%.[^.]*$", ""),
    true
  )
  return true
end
-- the inside of the track's FX chain as an .RfxChain file has it, without the automation of this song
local function chain(t)
  local ok, s = r.GetTrackStateChunk(t, "", false)
  if not ok then
    return nil
  end
  local o, depth, inside, curve = {}, 0, false, nil
  for l in s:gmatch("[^\n]+") do
    local first = l:match("^%s*(%S)")
    if not inside then
      if l:match("^%s*<") then
        depth = depth + 1
        if depth == 2 and l:match("^%s*<FXCHAIN%s*$") then
          inside = true
          depth = 0
        end
      elseif first == ">" then
        depth = depth - 1
      end
    else
      if first == ">" and depth == 0 then
        break
      end
      if first == "<" then
        depth = depth + 1
        if not curve and l:match("^%s*<PARMENV ") then
          curve = depth
        end
      elseif first == ">" then
        depth = depth - 1
      end
      if curve then
        if depth < curve then
          curve = nil
        end
      elseif
        depth > 0 or not l:match("^%s*[SLD][HAO][OSC]%u* ") and not l:match("^%s*WNDRECT ")
      then
        o[#o + 1] = l
      end
    end
  end
  return #o > 0 and table.concat(o, "\n") .. "\n" or nil
end
function P.valid(name)
  name = name:gsub('[/\\:*?"<>|%c]', " "):gsub("%s+", " "):gsub("^[%s.]+", ""):gsub("[%s.]+$", "")
  return name ~= "" and #name < 150 and name or nil
end
function P.exists(name)
  return r.file_exists(DIR .. "/" .. name .. ".RfxChain")
end
function P.save(t, name) -- true, or false and why
  name = P.valid(name)
  if not name then
    return false, "This name cannot be used for a file."
  end
  local s = chain(t)
  if not s then
    return false, "There are no plug-ins on this track."
  end
  r.RecursiveCreateDirectory(DIR, 0)
  local path = DIR .. "/" .. name .. ".RfxChain"
  local f, why = io.open(path .. ".tmp", "wb")
  if not f then
    return false, why
  end
  local ok = f:write(s) and f:close()
  if not ok or not os.rename(path .. ".tmp", path) then
    os.remove(path .. ".tmp")
    return false, "The file could not be written."
  end
  r.GetSetMediaTrackInfo_String(t, "P_EXT:reapertino_setting", name, true)
  -- the library reads the list again
  r.SetExtState("ReaPertinoLive", "SettingSaved", tostring(r.time_precise()), false)
  return true
end
return P
