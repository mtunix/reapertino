#!/usr/bin/env python3
"""The event text of a MIDI region (scripts/reapertino_event_text.lua): text goes in, text comes
out. REAPER only runs the Lua here. At the end it says itself what it writes for a bent controller
and for the notation of a note.
python3 tests/test_event_text.py"""

from common import *

LUA = f"""
local r = reaper
local E = dofile([[{ROOT}/scripts/reapertino_event_text.lua]])
local END = "\\xB0\\x7B\\0"
-- {{distance, flags, message}}, ... as REAPER packs them
local function text(...)
  local parts = {{}}
  for i, event in ipairs {{ ... }} do parts[i] = string.pack("<i4Bs4", table.unpack(event)) end
  return table.concat(parts)
end
local function readable(message)
  return (message:gsub("[^ -~]", function(c) return ("<%02X>"):format(c:byte()) end))
end
-- tick:flags:message, for each event of a text
local function show(t)
  local list = {{}}
  local tick, place = 0, 1
  while place <= #t do
    local distance, flags, message
    distance, flags, message, place = string.unpack("<i4Bs4", t, place)
    tick = tick + distance
    list[#list + 1] = tick .. ":" .. flags .. ":" .. readable(message)
  end
  return table.concat(list, " ")
end
local function on(pitch, velocity) return string.char(0x90, pitch, velocity or 90) end
local function off(pitch) return string.char(0x80, pitch, 0) end
"""

# message, kind, channel, pitch
KINDS = (
    (r'"\x93\60\1"', "note 3 60"),
    (r'"\x93\60\0"', "note_end 3 60"),
    (r'"\x8F\60\64"', "note_end 15 60"),
    (r'"\xA0\60\5"', "poly 0"),
    (r'"\xB2\74\5"', "ctrl 2"),
    (r'"\xC1\5"', "prog 1"),
    (r'"\xD0\5"', "touch 0"),
    (r'"\xE0\0\64"', "bend 0"),
    (r'"\xF0abc\xF7"', "sysex 0"),
    (r'"\xFF\1hello"', "text 0"),
    (r'"\xFF\14hello"', "text 0"),
    (r'"\xFF\15CCBZ \0\0\0\0\0"', "curve"),
    (r'"\xFF\15NOTE 2 61 custom x"', "notation 2 61"),
    (r'"\xFF\15TRAC custom x"', "nil"),
    (r'"\xFF\0"', "nil"),
    (r'"\xFF"', "nil"),
    (r'"CCBZ \0\0\0\0\0"', "nil"),
    ('""', "nil"),
)


def check_kinds(check, lua):
    for message, expected in KINDS:
        found = lua(
            f"""local kind, channel, pitch = E.kind({message})
            local has_pitch = kind == "note" or kind == "note_end" or kind == "notation"
            return tostring(kind) .. (channel and kind and " " .. channel or "") .. (has_pitch and " " .. pitch or "")"""
        )
        check(f"{message} is: {expected}", found == expected, found)
    found = lua("return readable(E.note_end(3, 60))")
    check("the message of the end of a note", found == "<83><<00>", found)
    found = lua(r'return readable(E.notation_for("\xFF\15NOTE 2 61 custom 7 8", 10, 127))')
    check("a notation event for another note", found == "<FF><0F>NOTE 10 127 custom 7 8", found)


def check_reading(check, lua):
    found = lua(
        """local list = {}
        for tick, flags, message, is_end_mark in E.walk(text({ 5, 1, on(60) }, { 0, 2, on(62) }, { 7, 0, END })) do
          list[#list + 1] = tick .. ":" .. flags .. ":" .. readable(message) .. ":" .. tostring(is_end_mark)
        end
        return table.concat(list, " ")"""
    )
    expected = "5:1:<90><Z:false 5:2:<90>>Z:false 12:0:<B0>{<00>:true"
    check("walk: place, flags, message, and which one is the end mark", found == expected, found)
    check("walk: nothing in an empty text", lua('return tostring(E.walk("")())') == "nil")
    # two of one pitch over each other, an end without a note, a note without an end
    found = lua(
        """local events, mark = E.read(text({ 0, 0, on(60, 1) }, { 10, 0, on(60, 2) }, { 10, 0, off(60) },
          { 10, 0, on(60, 0) }, { 10, 0, off(60) }, { 10, 0, on(61) }, { 50, 0, END }))
        local number, list = {}, {}
        for i, event in ipairs(events) do number[event] = i end
        for i, event in ipairs(events) do list[i] = event.kind .. "@" .. event.tick .. ">" .. (number[event.partner] or "-") end
        return table.concat(list, " ") .. " | " .. mark.tick"""
    )
    check(
        "read: the note that began first ends first",
        found == "note@0>3 note@10>4 note_end@20>1 note_end@30>2 note_end@40>- note@50>- | 100",
        found,
    )


def check_writing(check, lua):
    found = lua(
        """local t = text({ 0, 1, on(60) }, { 9, 80, "\\xB0\\74\\5" }, { 0, 0, "\\xFF\\15CCBZ \\0abcd" }, { 0, 3, off(60) }, { 9, 0, END })
        return tostring(E.join(E.read(t)) == t)"""
    )
    check("read and join: the same text", found == "true", found)
    found = lua(
        """return show(E.write({ { tick = 20, flags = 0, message = on(60) }, { tick = 20, flags = 1, message = "\\xB0\\7\\5" },
          { tick = 20, flags = 0, message = on(61, 0) }, { tick = 0, flags = 0, message = on(61) }, { tick = 20, flags = 2, message = off(60) } },
          { tick = 30, flags = 0, message = END }))"""
    )
    expected = (
        "0:0:<90>=Z 20:0:<90>=<00> 20:2:<80><<00> 20:0:<90><Z 20:1:<B0><07><05> 30:0:<B0>{<00>"
    )
    check("write: by place, ends first, the others as they came", found == expected, found)
    found = lua(
        """return show(E.join({ { tick = 20, flags = 0, message = on(60), followers = { { 1, "ab" }, { 2, "cd" } } },
          { tick = 50, flags = 0, message = off(60) } }, { tick = 30, flags = 0, message = END }))"""
    )
    check(
        "join: followers at the same place, and the end mark never before the last event",
        found == "20:0:<90><Z 20:1:ab 20:2:cd 50:0:<80><<00> 50:0:<B0>{<00>",
        found,
    )


def check_reaper(check, lua):
    """what REAPER writes itself is what the module looks for"""
    found = lua(
        """r.InsertTrackAtIndex(0, false)
        local take = r.GetActiveTake(r.CreateNewMIDIItemInProj(r.GetTrack(0, 0), 0, 2))
        r.MIDI_InsertNote(take, false, false, 480, 960, 1, 64, 90)
        r.MIDI_InsertTextSysexEvt(take, false, false, 480, 15, "NOTE 1 64 custom x")
        r.MIDI_InsertCC(take, false, false, 0, 0xB0, 0, 74, 5)
        r.MIDI_SetCCShape(take, 0, 5, 0.4)
        local list = {}
        for tick, _, message, is_end_mark in E.walk(select(2, r.MIDI_GetAllEvts(take, ""))) do
          list[#list + 1] = tick .. ":" .. (is_end_mark and "end mark" or E.kind(message))
        end
        return table.concat(list, " ")"""
    )
    expected = "0:ctrl 0:curve 480:note 480:notation 960:note_end 3840:end mark"
    check("a region of REAPER", found == expected, found)


def main():
    report = Report("event text")
    with lab() as reaper:
        reaper.close_about()
        for part in (check_kinds, check_reading, check_writing, check_reaper):
            part(report.check, lambda code: reaper.lua(LUA + code))
    return report.end()


if __name__ == "__main__":
    sys.exit(main())
