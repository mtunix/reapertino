-- The recorder of tests/coverage.py: writes down which lines of our Lua files run, also inside
-- coroutines. It only gets into the copy that coverage.py makes.
-- One text file per running script in the folder $REAPERTINO_COV_DIR, a line "file.lua:number" at
-- the first run of each line. The first line of a function already runs
-- when the file is loaded; when the function itself runs there, that is written as "file.lua:number+".
if REAPERTINO_COV then
  return
end
local dir = os.getenv("REAPERTINO_COV_DIR")
if not dir or dir == "" then
  return
end
local f = io.open(
  dir .. "/" .. tostring({}):sub(8) .. "-" .. string.format("%.6f", reaper.time_precise()),
  "w"
)
if not f then
  return
end
-- a stopped REAPER must not lose lines
f:setvbuf("line")
REAPERTINO_COV = f
local seen, info = {}, debug.getinfo
local function hook(_, l)
  local i = info(2, "S")
  local s = i.source
  local t = seen[s]
  if t == nil then
    t = not s:find("reapertino_cov%.lua$")
        and s:match("^@.*reapertino_[%w_]+%.lua$")
        and { name = s:match("reapertino_[%w_]+%.lua$") }
      or false
    seen[s] = t
  end
  if not t then
    return
  end
  -- the file itself has linedefined 0
  local own = i.linedefined == l
  local k = own and -l or l
  if not t[k] then
    t[k] = true
    f:write(t.name, ":", l, own and "+\n" or "\n")
  end
end
debug.sethook(hook, "l")
local create = coroutine.create -- a hook belongs to one coroutine
coroutine.create = function(fn)
  local c = create(fn)
  debug.sethook(c, hook, "l")
  return c
end
coroutine.wrap = function(fn)
  local c = coroutine.create(fn)
  return function(...)
    local t = table.pack(coroutine.resume(c, ...))
    if not t[1] then
      error(t[2], 0)
    end
    return table.unpack(t, 2, t.n)
  end
end
