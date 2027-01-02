#!/usr/bin/env python3
"""What the scripts tell the theme: control bar, track icons, letters of the track alternatives, names in the mixer, levels. The helper runs in an
installed REAPER, but the theme that it sees is a table of this test: with the parameters at other places, with another theme, with values that somebody
else has changed.
  python3 tests/test_theme_parameters.py"""

from common import *

# tracks for which every group of parameters has something to tell
SONG = """
local r = reaper
for i, name in ipairs({ "Kick", "Lead Vocal", "Bass", "Piano" }) do
  r.InsertTrackAtIndex(i - 1, true)
  r.GetSetMediaTrackInfo_String(r.GetTrack(0, i - 1), "P_NAME", name, true)
end
r.SetMediaTrackInfo_Value(r.GetTrack(0, 2), "I_RECINPUT", 4096 | 63 << 5) -- a track for MIDI has empty slots
r.SetOnlyTrackSelected(r.GetTrack(0, 0))
r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_ALTERNATIVE_NEW"), 0)
"""
# All scripts that REAPER starts by itself share one table "reaper", so the helper sees this theme
FAKE = """
local r = reaper
real = real or { get = r.ThemeLayout_GetParameter, file = r.GetLastColorThemeFile() }
theme = { file = real.file, list = {}, written = 0, redrawn = 0 }
function real_values()
  local list = {}
  while true do
    local name, _, value = real.get(#list)
    if not name then return list end
    list[#list + 1] = { name = name, value = value }
  end
end
-- what is not 0: "lgIcon0=513 lgMixer=1 ...", sorted
function told(list)
  local texts = {}
  for _, parameter in ipairs(list or theme.list) do
    if parameter.value ~= 0 and parameter.name:find("^lg") then
      texts[#texts + 1] = parameter.name .. "=" .. math.floor(parameter.value)
    end
  end
  table.sort(texts)
  return table.concat(texts, " ")
end
function find(name)
  for _, parameter in ipairs(theme.list) do
    if parameter.name == name then return parameter end
  end
end
-- the parameters of the real theme without values, all at other places
function other_places()
  local real_list = real_values()
  local list = {}
  for _, is_wanted in ipairs({ false, true }) do
    for i = #real_list, 1, -1 do
      local name = real_list[i].name
      local is_slot_or_level = name:find("^lgSlots") or name:find("^lgLevel") or name:find("^lgPeak")
      if (is_slot_or_level ~= nil) == is_wanted then
        list[#list + 1] = { name = name, value = 0 }
      end
    end
  end
  return list
end
-- a theme of somebody else has as many, but with other names
function other_names()
  local list = other_places()
  for _, parameter in ipairs(list) do
    parameter.name = "x" .. parameter.name
  end
  return list
end
function use_fake_theme()
  r.ThemeLayout_GetParameter = function(index)
    local parameter = theme.list[index + 1]
    if not parameter then return nil end
    return parameter.name, "", parameter.value, 0, 0, 16777215
  end
  r.ThemeLayout_SetParameter = function(index, value)
    theme.written = theme.written + 1
    theme.list[index + 1].value = value
  end
  r.GetLastColorThemeFile = function() return theme.file end
end
"""
# The module alone. Its names are not ours, so the helper leaves them in peace
MODULE = f"""
local r = reaper
local function list(...)
  local parameters = {{}}
  for i, name in ipairs({{ ... }}) do parameters[i] = {{ name = name, value = 7 }} end
  return parameters
end
local function value(name) return math.floor(find(name).value) end
local function answers(...)
  local texts = {{}}
  for i = 1, select("#", ...) do texts[i] = tostring((select(i, ...))) end
  return table.concat(texts, " ")
end
theme.list, theme.file, theme.written = list("other", "bar", "row0", "row12", "rows", "arrow1", "row"), "/one", 0
local parameters = dofile([[{ROOT}/scripts/reapertino_theme_parameters.lua]])
local T = parameters.of({{ "bar", "row#", "missing" }})
"""
# what is asked, code, expected
QUESTIONS = (
    (
        "nothing is told before the first look",
        'return answers(T.tell("bar", 1), theme.written)',
        "false 0",
    ),
    (
        "find: ours and new, then ours",
        "local a, b = T.find() return answers(a, b, T.find())",
        "true true true false",
    ),
    (
        "tell: true for a new value only",
        'T.find() return answers(T.tell("bar", 1), T.tell("bar", 1), T.tell("row#", 7, 12), T.tell("row#", 2, 12), value("bar"), value("row12"), theme.written)',
        "true false false true 1 2 2",
    ),
    (
        "tell: what the theme does not have is no error, and names that are only alike are left alone",
        """T.find() local told = answers(T.tell("missing", 1), T.tell("row#", 1, 1), T.tell("row#", 1))
        T.tell("row#", 1, 0) return answers(told, theme.written, value("rows"), value("arrow1"), value("row"), value("other"))""",
        "false false false 1 7 7 7 7",
    ),
    (
        "another theme without ours, and back",
        """T.find() local before = theme.list
        theme.list, theme.file = list("other"), "/two" local a, b = T.find() local told = T.tell("bar", 1)
        theme.list, theme.file = before, "/one" return answers(a, b, told, T.find())""",
        "false true false true true",
    ),
    (
        "the same file, and something new in front",
        """T.find() table.insert(theme.list, 1, { name = "new", value = 7 })
        local a, b = T.find() return answers(a, b, T.tell("bar", 1), value("bar"), value("other"), value("row0"))""",
        "true true true 1 7 7",
    ),
    (
        "the places change after find: nothing is written, and the next find looks again",
        """T.find() table.insert(theme.list, 1, { name = "new", value = 7 })
        local told = answers(T.tell("bar", 1), T.tell("row#", 1, 0), theme.written) return told .. " " .. answers(T.find())""",
        "false false 0 true true",
    ),
    (
        "two change places, the last one stays: nothing is written at a wrong one",
        """T.find() theme.list[2], theme.list[3] = theme.list[3], theme.list[2]
        local told = T.tell("bar", 1) T.find() return answers(told, T.tell("bar", 2), value("bar"), value("row0"))""",
        "false true 2 7",
    ),
    (
        "a value that somebody else has changed is told again",
        'T.find() T.tell("bar", 1) find("bar").value = 5 return answers(T.tell("bar", 1), value("bar"))',
        "true 1",
    ),
)
GROUPS = ("lgMixer", "lgIcon0", "lgLetter0", "lgSlots3", "lgLevel0", "lgLevelMaster", "lgPeak31")


def check_module(report, reaper):
    reaper.lua(FAKE)
    reaper.lua("use_fake_theme()")
    for what, code, expected in QUESTIONS:
        found = reaper.lua(MODULE + code)
        report.check(what, found == expected, (found, expected))


# The colours of the cycle strip and of the area that Skip Cycle leaves out. The cycle is off at first
COLOURS = """local r = reaper
return r.GetThemeColor("col_tl_bgsel2", 0) .. " " .. r.GetThemeColor("col_tl_bgsel", 0)"""
COUNT_COLOURS = """
local r = reaper
local set = r.SetThemeColor
colours_set = 0
r.SetThemeColor = function(...) colours_set = colours_set + 1 return set(...) end
"""
SKIP = """
local r = reaper
r.GetSet_LoopTimeRange2(0, true, true, 4, 8, false)
r.GetSetRepeat(1)
r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SKIP_CYCLE"), 0)
"""
GAMMA = -1000  # the place of one of REAPER's own colour controls, which work for every theme


def check_same_theme(report, reaper):
    """loading the theme that is in use sets its parameters to 0 and brings its colours back"""

    def state():
        return reaper.lua("return told(real_values())") + " " + reaper.lua(COLOURS)

    load = "reaper.OpenColorThemeFile(reaper.GetLastColorThemeFile())"
    lost = "return told(real_values()) .. ' ' .. reaper.GetThemeColor('col_tl_bgsel2', 0)"

    def check(what):
        before = state()
        # in one go, so that the helper cannot repair it in between
        right_after = reaper.lua(f"{load} {lost}")
        report.check(f"{what}: REAPER forgets the values", "=" not in right_after, right_after)
        good = wait(lambda: state() == before, 3)
        differ = sorted(set(before.split()) ^ set(state().split()))[:12]
        report.check(f"{what}: all is as before", good, differ)

    reaper.lua("reaper.GetSetRepeat(0)")
    time.sleep(0.5)
    check("the same theme again")
    reaper.lua(SKIP)
    time.sleep(1)
    check("... with Skip Cycle")
    # REAPER answers with other numbers than it got
    reaper.lua(
        f"reaper.ThemeLayout_SetParameter({GAMMA}, 1500, false) reaper.ThemeLayout_RefreshAll()"
    )
    time.sleep(1)
    reaper.lua(COUNT_COLOURS)
    time.sleep(1.5)
    times = reaper.lua("return colours_set")
    report.check(
        "with a gamma of its own the colours are not set again and again", times == "0", times
    )
    reaper.lua(
        f"reaper.ThemeLayout_SetParameter({GAMMA}, 1000, false) reaper.ThemeLayout_RefreshAll()"
    )
    reaper.lua("reaper.GetSetRepeat(0)")
    time.sleep(0.5)


def check_helper(report, reaper):
    def values():
        return reaper.lua("return told()")

    def differ():
        return sorted(set(values().split()) ^ set(expected.split()))[:12]

    reaper.lua(FAKE)
    reaper.lua(SONG)
    time.sleep(3)
    expected = reaper.lua("return told(real_values())")
    for name in GROUPS:
        if name == "lgSlots3" and VERSION < 7075:
            report.skip(
                f"{name} is told", "no options for empty slots in the lists of plug-ins and sends"
            )
            continue
        report.check(f"{name} is told", f"{name}=" in expected, expected[:300])
    check_same_theme(report, reaper)
    expected = reaper.lua("return told(real_values())")

    reaper.lua("theme.list = other_places() use_fake_theme()")
    good = wait(lambda: values() == expected, 5)
    report.check("the same file with other places: every value is there", good, differ())
    time.sleep(2.5)  # all of them look again every two seconds
    report.check("... and nothing is at a wrong place", values() == expected, differ())
    reaper.lua("theme.written = 0")
    time.sleep(2.5)
    written = reaper.lua("return theme.written")
    report.check("nothing is written while nothing changes", written == "0", written)

    for name in GROUPS:
        reaper.lua(f'find("{name}").value = 0')
    good = wait(lambda: values() == expected, 5)
    report.check("values that somebody else has changed come back", good, differ())

    reaper.lua('theme.list = other_names() theme.file = "/other.ReaperTheme" theme.written = 0')
    time.sleep(2.5)
    written = reaper.lua("return theme.written")
    report.check("another theme: nothing is written", written == "0", written)
    reaper.lua("theme.list = other_places() theme.file = real.file")
    good = wait(lambda: values() == expected, 5)
    report.check("... and back: every value is there", good, differ())

    reaper.lua("""theme.list = other_places()
        for i = 1, 600 do table.insert(theme.list, 1, { name = "other" .. i, value = 0 }) end""")
    good = wait(lambda: values() == expected, 5)
    report.check("behind 600 others: every value is there", good, differ())

    # the levels end after some errors, and REAPER's own meters stand there again
    reaper.lua('reaper.Track_GetPeakInfo = function() error("broken by the test") end')

    def left():
        return [v for v in values().split() if re.match(r"lg(Level|Peak)(\d|Master)", v)]

    report.check("the levels have ended: no value is left", wait(lambda: not left(), 5), left())


def main():
    report = Report("theme parameters")
    with installed() as reaper:
        reaper.close_about()
        check_helper(report, reaper)
        check_module(report, reaper)
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
