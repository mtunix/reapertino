#!/usr/bin/env python3
"""Show Other Regions in the View menu of the piano roll: the other regions of the track are visible, faded, and nothing that is done in the piano roll changes their notes.
python3 tests/test_other_regions.py [PART] [classic|dark13] [--pictures FOLDER]    a part: a function PART below"""

import random
from common import *
from PIL import Image

VAR = "classic" if "classic" in sys.argv else "dark13"
PICTURES = sys.argv[sys.argv.index("--pictures") + 1] if "--pictures" in sys.argv else None
# the note area at 1920 x 1080 with a docker of 398 px: see test_piano.py
Y0, Y1 = 793, 1006
OTHERS_ON, OTHERS_BITS = 0x4410, 0x4610
OPACITY = 0xF << 24
SPLIT, UNDO, REDO, OPEN, NEW_TAB = 40012, 40029, 40030, 40153, 41929
NEXT_TAB, CLOSE_TAB = 40861, 40860
# of the piano roll
SELECT_ALL, DELETE, COPY, PASTE, CLOSE, SCORE, PIANO, DRUM, EVENT_LIST = (
    *(40006, 40667, 40010, 40011, 2, 40954, 40042, 40043, 40056),
)

# Regions are known by the name of their take: "1.2" is the third one on the second track
KIT = """r=reaper function T(i) return r.GetTrack(0,i) end function E() return r.MIDIEditor_GetActive() end
function NAME(t) return t and (select(2,r.GetSetMediaItemTakeInfo_String(t,"P_NAME","",false))) or "-" end
function REGION(track,name,from,length,pitch,count) local it=r.CreateNewMIDIItemInProj(T(track),from,from+length) local t=r.GetActiveTake(it) r.GetSetMediaItemTakeInfo_String(t,"P_NAME",name,true)
  for i=0,(count or 4)-1 do r.MIDI_InsertNote(t,false,false,i*960,i*960+480,0,pitch+i%5,80,true) end r.MIDI_InsertCC(t,false,false,480,176,0,1,64) r.MIDI_Sort(t) return it end
function FIND(name) for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) if NAME(r.GetActiveTake(it))==name then return it end end end
function SELECT(...) r.SelectAllMediaItems(0,false) for _,n in ipairs{...} do r.SetMediaItemSelected(FIND(n),true) end r.UpdateArrange() end
function DO(...) for _,a in ipairs{...} do r.MIDIEditor_OnCommand(E(),a) end end
function SHOWN(editable) local o={} local i=0 while E() do local t=r.MIDIEditor_EnumTakes(E(),i,editable) if not t then break end o[#o+1]=NAME(t) i=i+1 end table.sort(o) return table.concat(o," ") end
function ACTIVE() local t=E() and r.MIDIEditor_GetTake(E()) return t and r.ValidatePtr(t,"MediaItem_Take*") and NAME(t) or "none" end
function SWITCH() DO(r.NamedCommandLookup("_RSREAPERTINO_MIDI_OTHER_REGIONS_MIDI")) end
function TICK() return r.GetToggleCommandStateEx(32060,r.NamedCommandLookup("_RSREAPERTINO_MIDI_OTHER_REGIONS_MIDI")) end
function EVENTS() local o={} for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) local t=r.GetActiveTake(it) local _,g=r.GetSetMediaItemInfo_String(it,"GUID","",false) o[#o+1]=g.." "..NAME(t).." "..NOTES(t) end return table.concat(o,"\\n") end
function NOTES(t) if not t then return "-" end local _,s=r.MIDI_GetAllEvts(t,"") local o,at={},1 while at<#s do local d,f,m d,f,m,at=("i4Bs4"):unpack(s,at) o[#o+1]=d..":"..(f&~1)..":"..m:gsub(".",function(c) return ("%02x"):format(c:byte()) end) end return table.concat(o,",") end
function INSIDE(t) local it=r.GetMediaItemTake_Item(t) local at=r.GetMediaItemInfo_Value(it,"D_POSITION") local from=r.MIDI_GetPPQPosFromProjTime(t,at) local to=r.MIDI_GetPPQPosFromProjTime(t,at+r.GetMediaItemInfo_Value(it,"D_LENGTH")) for i=0,select(2,r.MIDI_CountEvts(t))-1 do local _,_,_,a=r.MIDI_GetNote(t,i) if a>=from-1 and a<to-1 then return end end return from,to end
function STEPS() return tostring(r.Undo_CanUndo2(0)).."/"..tostring(r.Undo_CanRedo2(0)).."/"..r.GetProjectStateChangeCount(0) end
function VIEW() local t=r.MIDIEditor_GetTake(E()) local it=r.GetMediaItemTake_Item(t) local _,c=r.GetItemStateChunk(it,"",false) local l,z,k,h=c:match("CFGEDITVIEW (%S+) (%S+) (%S+) (%S+)") return ("%.6f %s %s %s"):format(l+r.GetMediaItemInfo_Value(it,"D_POSITION")*1920-r.GetMediaItemTakeInfo_Value(t,"D_STARTOFFS")*1920,z,k,h) end
function BITS(name) return math.tointeger(tonumber((select(2,r.get_config_var_string(name))))) end
function STEP(name) r.Undo_BeginBlock2(0) r.SetMediaTrackInfo_Value(T(0),"D_VOL",r.time_precise()%1) r.Undo_EndBlock2(0,name,-1) end
"""
SONG = """while r.CountTracks(0)>0 do r.DeleteTrack(T(0)) end r.InsertTrackAtIndex(0,false) r.InsertTrackAtIndex(1,false)
for i=0,2 do REGION(0,"0."..i,i*2,2,60+i*2) end REGION(1,"1.0",0,2,65) REGION(1,"1.1",6,2,62) SELECT("0.1") r.Undo_OnStateChangeEx2(0,"song",-1,-1) """


class Roll:
    """a REAPER with the song and the open piano roll, and what can be asked of it"""

    def __init__(s, r, T):
        s.r, s.T = r, T
        r.close_about()
        s.k = Keys(r.d, r)
        s.kit()
        s.lua(SONG)
        s.x0 = edges(r)[0] - 8 + 171

    def kit(s):
        s.r.lua(f'{KIT} dofile("{ROOT}/scripts/reapertino_compat.lua") return 1')

    def lua(s, code):
        return s.r.lua(code)

    def open(s):
        s.lua(f"r.Main_OnCommand({OPEN},0)")
        wait(lambda: s.lua("return tostring(E()~=nil)") == "true")
        time.sleep(1)

    def switch(s, on):
        if (s.lua('return r.GetExtState("ReaPertino","other_regions")') != "") != on:
            s.lua("SWITCH()")
        s.r.rounds(10)

    def select(s, *names):
        """as a click in the arrange window"""
        s.lua("SELECT(" + ",".join(f'"{n}"' for n in names) + ")")
        time.sleep(0.3)
        s.r.rounds(12)

    def shown(s):
        """(active, all that are visible, those that can be edited)"""
        return tuple(s.lua('return ACTIVE().."|"..SHOWN(false).."|"..SHOWN(true)').split("|"))

    def shows(s, what, active, others):
        want = (active, " ".join(sorted([active, *others.split()])), active)
        s.T.until(what, lambda: s.shown() == want, lambda: f"{s.shown()}, not {want}")

    def events(s):
        """{GUID: (name, all events, without what is selected)}"""
        rows = [line.split(" ") for line in s.lua("return EVENTS()").split("\n")]
        return {row[0]: (row[1], row[-1]) for row in rows}

    def changed(s, before):
        """names of the regions with other events than before, also new and lost ones"""
        now = s.events()
        both = {**before, **now}
        return sorted(v[0] for g, v in both.items() if before.get(g) != now.get(g))

    def attack(s, what, active, act, needs_change=True):
        """act() may change the active region only, Undo brings that back"""
        before = s.events()
        act()
        time.sleep(0.2)
        s.r.rounds(8)
        changed = s.changed(before)
        allowed = [[active]] if needs_change else [[active], []]
        s.T.check(f"{what}: only the active region changes", changed in allowed, changed)

    def place(s, beat, pitch):
        """where a note is on the screen. beat: quarters from the start of the project, 960 ppq"""
        left, zoom, key, height = (float(v) for v in s.lua("return VIEW()").split())
        return (
            s.x0 + (beat * 960 - left) * zoom,
            Y0 + (127 - key - pitch) * height + height / 2,
        )

    def frame_right(s, x, y, x2, y2):
        """a selection frame: the right button in REAPER"""
        s.k.move(x, y)
        time.sleep(0.2)
        s.k.button(3, 1)
        for i in range(1, 11):
            s.k.move(x + (x2 - x) * i / 10, y + (y2 - y) * i / 10)
            time.sleep(0.04)
        s.k.button(3, 0)
        time.sleep(0.4)

    def picture(s, name):
        s.k.move(1500, 2)
        path = f"{PICTURES or s.r.dir}/other-regions-{VAR}-{name}.png"
        s.r.shot(path)
        return Image.open(path).convert("RGB")


def start(T, offset=0, **k):
    return installed(
        offset, variant=VAR, ini={"dockheight": 398, **k.pop("ini", {})}, size=(1920, 1080), **k
    )


def switch(T):
    """on and off, with the piano roll open: what is seen, the settings, the tick, no undo step"""
    # a user with settings of their own beside ours: 0x1000 of midieditor, the opacity of editable
    # regions, and 50 % for the others
    own = {"midieditor": 197121 | 0x1000, "midivu": 0x3 | 5 << 20 | 4 << 24}
    with start(T) as r:
        ini = lambda name: next(
            int(l.split("=")[1]) for l in open(r.dir + "/reaper.ini") if l.startswith(name + "=")
        )
        s = Roll(r, T)
        for name, value in own.items():
            s.lua(f'r.set_config_var_string("{name}","{value}",1)')
        s.lua('STEP("one") STEP("two") r.Undo_DoUndo2(0) SELECT("0.1")')
        s.open()
        s.shows("off at first: one region", "0.1", "")
        s.lua("DO(1012,1012,40141)")
        T.check("no tick", s.lua("return TICK()") in ("0", "-1"), s.lua("return TICK()"))
        view, steps, focus = (
            s.lua(f"return {f}") for f in ("VIEW()", "STEPS()", "tostring(r.BR_Win32_GetFocus())")
        )
        before = s.events()
        s.switch(True)
        s.shows("on: the others of the track", "0.1", "0.0 0.2")
        T.until("the tick", lambda: s.lua("return TICK()") == "1")
        T.check("the view stays", s.lua("return VIEW()") == view, (view, s.lua("return VIEW()")))
        T.check(
            "no undo step, Redo is still there, the project is unchanged",
            s.lua("return STEPS()") == steps,
            (steps, s.lua("return STEPS()")),
        )
        T.check(
            "the keys stay where they were",
            s.lua("return tostring(r.BR_Win32_GetFocus())") == focus,
        )
        now = {name: int(s.lua(f'return BITS("{name}")')) for name in own}
        T.check(
            "only its own bits change",
            now["midieditor"] ^ own["midieditor"] == 0x4610
            and (now["midivu"] ^ own["midivu"]) & ~OPACITY == 0
            and now["midivu"] & OPACITY == 2 << 24,
            now,
        )
        T.check(
            "the file keeps the values of the user",
            {n: ini(n) for n in own} == own,
            {n: ini(n) for n in own},
        )
        s.lua("SWITCH()")
        s.shows("off: one region again", "0.1", "")
        T.until("no tick", lambda: s.lua("return TICK()") == "0")
        T.check(
            "off: the view stays", s.lua("return VIEW()") == view, (view, s.lua("return VIEW()"))
        )
        T.check(
            "off: no undo step", s.lua("return STEPS()") == steps, (steps, s.lua("return STEPS()"))
        )
        now = {name: int(s.lua(f'return BITS("{name}")')) for name in own}
        T.check("off: all old values are back", now == own and {n: ini(n) for n in own} == own, now)
        T.check("no note was changed", s.events() == before)
        # off with several selected regions, from the score, with a closed editor
        s.switch(True)
        s.select("0.0", "0.1", "0.2")
        s.lua("SWITCH()")
        s.shows("off with three selected regions: one is left", s.shown()[0], "")
        T.check("... and they stay selected", s.lua("return r.CountSelectedMediaItems(0)") == "3")
        # an option of the piano roll makes REAPER write its settings, also those of the switch
        s.switch(True)
        for name, action in (("unlocks the others", 40891), ("has nothing to do with it", 40826)):
            s.lua(f"DO({action}) return 1")
            r.rounds(10)
            bits = int(s.lua('return BITS("midieditor")')) & OTHERS_BITS
            T.check(f"an option that {name}: the others are locked", bits == OTHERS_ON, hex(bits))
            bits = ini("midieditor") & OTHERS_BITS
            T.check(
                "... and the file has the values of the user",
                bits == own["midieditor"] & OTHERS_BITS,
                hex(bits),
            )
        T.check("... with that option", ini("midieditor") & 0x80 == 0x80, hex(ini("midieditor")))
        s.lua("DO(40826) SWITCH()")
        T.check(
            "off: the file is clean", ini("midieditor") == own["midieditor"], hex(ini("midieditor"))
        )


def restarted(T):
    """the switch after a restart of REAPER, and the file of the settings"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.switch(True)
        s.shows("on", "0.1", "0.0 0.2")
        # REAPER writes the settings of the switch too
        s.lua("DO(1017,1017,40891,40891)")
        for turn in ("first", "second"):
            restart(r)
            s.kit()
            s.lua(SONG)
            s.open()
            s.shows(f"after the {turn} restart: still on", "0.1", "0.0 0.2")
            T.until("... with its tick", lambda: s.lua("return TICK()") == "1")
        s.lua("SWITCH()")
        T.check(
            "off: the values of the installation",
            (int(s.lua('return BITS("midieditor")')), int(s.lua('return BITS("midivu")')) & OPACITY)
            == (197121, 0),
            (s.lua('return BITS("midieditor")'), s.lua('return BITS("midivu")')),
        )
        restart(r)
        s.kit()
        s.lua(SONG)
        s.open()
        r.rounds(20)
        s.shows("off stays off after a restart", "0.1", "")

        # Taken out while it was on, another opacity chosen, installed again: the new one counts
        s.switch(True)
        chosen = 5 << 24

        def other_opacity():
            with open(r.dir + "/reaper.ini") as f:
                text = f.read()
            bits = int(re.search(r"(?m)^midivu=(\d+)", text)[1]) & ~OPACITY | chosen
            with open(r.dir + "/reaper.ini", "w") as f:
                f.write(re.sub(r"(?m)^midivu=.*", f"midivu={bits}", text))

        restart(r, other_opacity)
        s.kit()
        s.lua(SONG)
        s.open()
        s.shows("on, after a change in the file", "0.1", "0.0 0.2")
        s.switch(False)
        got = int(s.lua('return BITS("midivu")')) & OPACITY
        T.check("off: the opacity that the user has chosen since", got == chosen, got)


def mouse(T):
    """real mouse and keys in the piano roll, on the faded notes"""
    with start(T) as r:
        s = Roll(r, T)
        k = s.k
        s.open()
        s.switch(True)
        s.lua("DO(1011,1011)")  # all three regions are visible
        s.shows("three regions", "0.1", "0.0 0.2")
        # the last note of 0.0 and the second one of 0.2
        note = {0: s.place(3.2, 63), 2: s.place(9.2, 65)}
        end = {0: s.place(3.49, 63), 2: s.place(9.49, 65)}
        im = s.picture("mouse")
        own = im.getpixel(tuple(map(int, s.place(5.2, 63))))
        for i, (x, y) in note.items():
            faded, row = im.getpixel((int(x), int(y))), im.getpixel((int(x), int(y) - 45))
            green = lambda p: p[1] - (p[0] + p[2]) / 2
            T.check(
                f"a note of 0.{i} is there, fainter than those of the active region",
                6 < green(faded) < green(own) * 0.6,
                (faded, own, row),
            )
        for i, (x, y) in note.items():
            quiet = lambda what, act: s.attack(f"{what}, 0.{i}", "0.1", act, False)
            quiet("click on a note", lambda: k.click(x, y))
            quiet("drag a note", lambda: k.drag(x, y, x + 60, y + 24))
            quiet(
                "drag the end of a note",
                lambda: k.drag(*end[i], x + 90, y),
            )
            quiet("drag its velocity", lambda: k.drag(x, y, x, y - 40, ("cmd",)))
            quiet("copy a note with the mouse", lambda: k.drag(x, y, x + 60, y + 24, ("alt",)))
            quiet("draw a note there", lambda: k.click(x + 60, y - 30, ("cmd",)))
            quiet("click and Delete", lambda: (k.click(x, y), k.press("delete")))
            s.shows("still the same region", "0.1", "0.0 0.2")
        s.lua("while r.Undo_DoUndo2(0)~=0 do end " + SONG)
        s.r.rounds(12)
        s.lua("if not E() then r.Main_OnCommand(40153,0) end")
        time.sleep(1)
        s.lua("DO(1011,1011)")
        s.attack(
            "a frame around all regions, then Delete",
            "0.1",
            lambda: (s.frame_right(s.x0 + 5, Y0 + 3, s.x0 + 1400, Y1), k.press("delete")),
        )
        s.lua(f"r.Main_OnCommand({UNDO},0)")
        r.rounds(12)
        k.click(s.x0 + 1450, Y0 + 5)
        s.attack("Ctrl+A and Delete", "0.1", lambda: (k.press("cmd+a"), k.press("delete")))
        s.lua(f"r.Main_OnCommand({UNDO},0)")
        r.rounds(12)
        # the lane for velocity and controllers
        s.lua('DO(r.NamedCommandLookup("_RSREAPERTINO_MIDI_DRAW_MIDI"))')
        time.sleep(1.2)
        s.shows("with MIDI Draw", "0.1", "0.0 0.2")
        s.attack(
            "a line through the velocities of all regions",
            "0.1",
            lambda: k.drag(s.x0 + 5, 985, s.x0 + 1300, 960, ("cmd",)),
            False,
        )
        s.attack(
            "a drag through the velocities of all regions",
            "0.1",
            lambda: k.drag(s.x0 + 5, 985, s.x0 + 1300, 960),
            False,
        )
        s.lua('DO(r.NamedCommandLookup("_RSREAPERTINO_MIDI_DRAW_MIDI"))')
        time.sleep(1.2)
        # a double click makes it the active one
        before = s.events()
        double(k, *s.place(9.2, 65))
        s.shows("a double click on a faded note: that region is the active one", "0.2", "0.0 0.1")
        T.check("... and no note is changed", s.events() == before, s.changed(before))
        s.attack(
            "Select All and Delete there", "0.2", lambda: (k.press("cmd+a"), k.press("delete"))
        )


# commands of the piano roll that change notes, after Select All
COMMANDS = {
    "Delete": "40667",
    "Cut": "40012",
    "Transpose": "40177",
    "Quantize to Grid": "40469",
    "Velocity": "40463",
    "Reverse": "40902",
    "Invert": "40906",
    "Mute": "40055",
    "Force Legato": "40765",
    "Copy and Paste at a place in the next region": "40010,40011",
    "Repeat": "40882",
    "Split at the playhead": "40046",
}


def commands(T):
    """commands of the piano roll, and what happens in the arrange window meanwhile"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.switch(True)
        for name, actions in COMMANDS.items():
            s.lua(SONG + "r.SetEditCurPos(4.3,false,false)")
            r.rounds(8)
            s.lua("if not E() then r.Main_OnCommand(40153,0) end")
            s.shows(f"before {name}", "0.1", "0.0 0.2")
            s.attack(name, "0.1", lambda: s.lua(f"DO({SELECT_ALL},{actions})"), False)
        fresh = SONG + "if not E() then r.Main_OnCommand(40153,0) end"

        def begin():
            s.lua(fresh)
            s.shows("a new song", "0.1", "0.0 0.2")

        # at once: REAPER itself has to protect the others, before the helper has had its turn
        begin()
        before = s.events()
        s.lua(
            f"r.SetEditCurPos(3,false,false) r.Main_OnCommand({SPLIT},0) DO({SELECT_ALL},{DELETE})"
        )
        after = s.events()
        others = [g for g, v in before.items() if v[0] != "0.1" and after.get(g) != v]
        halves = [v for v in after.values() if v[0] == "0.1"]
        T.check(
            "split, and Select All + Delete at once: the others keep their notes",
            not others and len(halves) == 2,
            (others, halves),
        )
        T.check(
            "... one half is empty, the other is not",
            sorted(":90" in v[1] for v in halves) == [False, True],
            halves,
        )
        s.shows("both halves are shown", "0.1", "0.0 0.1 0.2")
        s.lua('for i=1,9 do if r.Undo_CanUndo2(0)~="song" then r.Undo_DoUndo2(0) end end')
        r.rounds(12)
        T.check(
            "Undo brings back every note", sorted(s.events().values()) == sorted(before.values())
        )
        s.shows("Undo: one region again, the others are there", "0.1", "0.0 0.2")

        # a region that is not active: split, delete, undo, redo
        begin()
        s.lua(
            'STEP("x") r.SplitMediaItem(FIND("0.2"),5) r.Undo_OnStateChangeEx2(0,"split",-1,-1) r.UpdateArrange()'
        )
        s.shows("the halves of another region appear", "0.1", "0.0 0.2 0.2")
        s.attack(
            "Select All and Delete after that", "0.1", lambda: s.lua(f"DO({SELECT_ALL},{DELETE})")
        )
        s.lua(f"r.Main_OnCommand({UNDO},0)")
        s.shows("Undo", "0.1", "0.0 0.2 0.2")
        redo = s.lua("return tostring(r.Undo_CanRedo2(0))")
        r.rounds(20)
        T.check(
            "Redo is still possible after the regions were shown",
            redo != "nil" and s.lua("return tostring(r.Undo_CanRedo2(0))") == redo,
            redo,
        )
        s.lua(f"r.Main_OnCommand({REDO},0)")
        r.rounds(12)
        s.shows("Redo", "0.1", "0.0 0.2 0.2")

        # deleted, pasted, moved to another track
        begin()
        s.lua('r.DeleteTrackMediaItem(T(0),FIND("0.0")) r.UpdateArrange()')
        s.shows("a deleted region goes", "0.1", "0.2")
        s.lua('REGION(0,"new",8,2,70)')
        s.shows("a new region appears", "0.1", "0.2 new")
        s.lua('r.MoveMediaItemToTrack(FIND("1.0"),T(0)) r.UpdateArrange()')
        s.shows("a region from another track appears", "0.1", "0.2 1.0 new")
        s.lua('r.MoveMediaItemToTrack(FIND("new"),T(1)) r.UpdateArrange()')
        s.shows("one that leaves the track goes", "0.1", "0.2 1.0")
        s.lua(
            'SELECT("0.2") r.Main_OnCommand(40698,0) r.SetEditCurPos(12,false,false) r.SetOnlyTrackSelected(T(0)) r.Main_OnCommand(40914,0) r.Main_OnCommand(42398,0)'
        )
        time.sleep(0.5)
        r.rounds(12)
        active, shown, editable = s.shown()
        T.check(
            "a pasted region appears", shown == "0.1 0.2 0.2 1.0" and editable == active, s.shown()
        )
        s.attack(
            "Select All and Delete after pasting",
            active,
            lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
        )

        # the active region is deleted
        begin()
        before = s.events()
        s.lua('r.DeleteTrackMediaItem(T(0),FIND("0.1")) r.UpdateArrange()')
        r.rounds(12)
        s.lua(f"if E() then DO({SELECT_ALL}) end")
        T.check(
            "the active region is deleted: the others keep their notes",
            s.changed(before) == ["0.1"],
            s.changed(before),
        )


def tracks(T):
    """another track, the view, several selected regions, no link, twenty regions"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.switch(True)
        s.lua(
            'for i=2,30 do r.InsertTrackAtIndex(i,false) end r.SetEditCurPos(1,false,false) STEP("one") STEP("two") r.Undo_DoUndo2(0) SELECT("0.1")'
        )
        s.lua("DO(1012,1012,40111)")
        # the same place without the switch: what REAPER does itself when a region is picked
        views = {}
        for on in (False, True):
            s.switch(on)
            s.select("0.1")
            s.lua("DO(40141)")
            for name in ("1.1", "0.0", "1.0", "0.2"):
                s.select(name)
                views[on, name] = s.lua("return VIEW()")
                if on:
                    track = name[0]
                    others = {"0": "0.0 0.1 0.2", "1": "1.0 1.1"}[track].replace(name, "")
                    s.shows(f"{name} is picked: only its track", name, others)
                    s.attack(
                        f"Select All and Transpose, {name}",
                        name,
                        lambda: s.lua(f"DO({SELECT_ALL},40177)"),
                    )
                    s.lua(f"r.Main_OnCommand({UNDO},0)")
                    r.rounds(8)
        for name in ("1.1", "0.0", "1.0", "0.2"):
            a, b = views[False, name].split(), views[True, name].split()
            T.check(
                f"{name}: zoom and place as without the switch",
                abs(float(a[0]) - float(b[0])) * float(a[1]) < 1
                and abs(float(a[1]) / float(b[1]) - 1) < 1e-3
                and a[2:] == b[2:],
                (a, b),
            )
        s.select("1.0")
        s.lua(
            'r.GetSet_ArrangeView2(0,true,0,0,3,9) STEP("one") STEP("two") r.Undo_DoUndo2(0) r.GetSet_LoopTimeRange2(0,true,true,1,3,false) r.GetSetRepeat(1)'
        )
        r.rounds(8)
        whole = 'local a,b=r.GetSet_ArrangeView2(0,false,0,0,0,0) local c,d=r.GetSet_LoopTimeRange2(0,false,true,0,0,false) local e,f=r.GetSet_LoopTimeRange2(0,false,false,0,0,false) return table.concat({a,b,c,d,e,f,r.GetSetRepeat(-1),r.GetToggleCommandState(40621),r.GetCursorPosition(),r.CountSelectedMediaItems(0),r.CountSelectedTracks(0),STEPS():match("(.*)/")}," ")'
        old = s.lua(whole)
        s.lua('REGION(1,"new",8,2,60) ')
        s.shows("a new region", "1.0", "1.1 new")
        T.check(
            "arrange window, locators, cycle, playhead, selection and undo are as before",
            s.lua(whole) == old,
            (old, s.lua(whole)),
        )
        s.lua("r.GetSetRepeat(0) r.GetSet_LoopTimeRange2(0,true,true,0,0,false)")

        # several selected regions
        s.select("0.0", "0.1", "0.2", "1.0")
        active = s.shown()[0]
        s.attack(
            "four selected regions, Select All and Delete",
            active,
            lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
        )
        T.check("... they stay selected", s.lua("return r.CountSelectedMediaItems(0)") == "4")
        s.lua(f"r.Main_OnCommand({UNDO},0)")
        s.select()
        s.lua('REGION(0,"late",10,2,60) r.UpdateArrange()')
        s.select()
        T.check(
            "nothing is selected: that stays so",
            s.lua("return r.CountSelectedMediaItems(0)") == "0",
        )
        # without the link the piano roll stays with its region. (After a time without any selected
        # region REAPER follows only the second one that is picked, also without the switch)
        s.select("1.0")
        s.select("0.1")
        s.lua("DO(40826)")
        s.select("1.0")
        s.shows("without the link: the region stays", "0.1", "0.0 0.2 late")
        s.lua('REGION(0,"later",12,2,60) r.UpdateArrange()')
        s.shows("... and a new one of its track appears", "0.1", "0.0 0.2 late later")
        T.check(
            "... the selection stays",
            s.lua(
                'return tostring(r.IsMediaItemSelected(FIND("1.0")))..r.CountSelectedMediaItems(0)'
            )
            == "true1",
        )
        s.lua("DO(40826)")

        # twenty and three hundred regions
        for count in (20, 300):
            s.lua(
                f'{SONG} r.PreventUIRefresh(1) for i=3,{count - 1} do REGION(0,"0."..i,i*2,2,50+i%20) end r.PreventUIRefresh(-1) SELECT("0.1")'
            )
            s.lua("if not E() then r.Main_OnCommand(40153,0) end")
            r.rounds(20)
            others = " ".join(f"0.{i}" for i in range(count) if i != 1)
            s.shows(f"{count} regions", "0.1", others)
            s.attack(
                f"{count} regions, Select All and Delete",
                "0.1",
                lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
            )
        cost = float(
            s.lua(
                f'local o=dofile("{ROOT}/scripts/reapertino_other_regions.lua") o.refresh() local t=r.time_precise() for i=1,20 do o.refresh() end return (r.time_precise()-t)/20*1000'
            )
        )
        print(f"  one look at 300 regions: {cost:.2f} ms")
        T.check("300 regions: a look takes less than 3 ms", cost < 3, cost)


def views(T):
    """score, event list, drum editor, another take, fixed lanes, audio regions, a closed and a hidden editor"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.switch(True)
        # in the score REAPER lets all visible regions be edited
        for name, action, others in (
            ("score", SCORE, ""),
            ("drum editor", DRUM, "0.0 0.2"),
            ("event list", EVENT_LIST, ""),
            ("piano roll", PIANO, "0.0 0.2"),
        ):
            s.lua(f"DO({action})")
            s.shows(f"in the {name}", "0.1", others)
            s.attack(
                f"Select All and Transpose in the {name}",
                "0.1",
                lambda: s.lua(f"DO({SELECT_ALL},40177)"),
                False,
            )
        s.lua(f"DO({SCORE})")
        s.select("0.0", "0.1", "0.2")
        active = s.shown()[0]
        s.shows("in the score with three selected regions", active, "")
        s.attack(
            "Select All and Delete in the score",
            active,
            lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
            False,
        )
        s.lua(f"DO({PIANO})")
        s.lua(SONG + "if not E() then r.Main_OnCommand(40153,0) end")
        s.shows("the piano roll again", "0.1", "0.0 0.2")
        # REAPER's own command unlocks all
        s.lua("DO(40799)")
        r.rounds(12)
        active, shown, editable = s.shown()
        T.check(
            "Display all MIDI media items on this track: they are locked again",
            editable == active and shown == "0.0 0.1 0.2",
            s.shown(),
        )
        # closed and opened
        for i in range(2):
            s.select("0.2")
            s.lua(f"DO({CLOSE})")
            r.rounds(8)
            s.lua('SELECT("1.1")')
            s.open()
            s.shows("opened again on another track", "1.1", "1.0")
            s.lua(f"DO({CLOSE}) SELECT('0.0','0.2')")
            s.open()
            active = s.shown()[0]
            s.attack(
                "opened with two selected regions, Select All and Delete at once",
                active,
                lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
            )
            s.lua(f"r.Main_OnCommand({UNDO},0)")
        # audio regions and empty ones do not count, a second take neither
        s.lua(
            SONG
            + 'r.AddMediaItemToTrack(T(0)) local it=FIND("0.2") local t=r.AddTakeToMediaItem(it) r.GetSetMediaItemTakeInfo_String(t,"P_NAME","empty",true) r.UpdateArrange() if not E() then r.Main_OnCommand(40153,0) end'
        )
        s.shows("an empty region and a second take", "0.1", "0.0 0.2")
        # behind the mixer it waits
        s.select("0.1")
        s.lua("r.Main_OnCommand(40078,0)")
        time.sleep(0.8)
        hidden = s.lua("return tostring(r.BR_Win32_IsWindowVisible(E()))")
        s.lua('REGION(0,"new",8,2,60) r.UpdateArrange()')
        r.rounds(20)
        T.check(
            "behind the mixer it stays there",
            hidden == "false"
            and s.lua("return tostring(r.BR_Win32_IsWindowVisible(E()))") == "false",
            hidden,
        )
        s.lua("r.DockWindowActivate(E())")
        s.shows("in front again it shows the new region", "0.1", "0.0 0.2 new")
        # REAPER's fixed lanes: only what is heard
        s.lua(
            'r.SetMediaTrackInfo_Value(T(0),"I_FREEMODE",2) r.SetMediaItemInfo_Value(FIND("0.2"),"I_FIXEDLANE",1) r.UpdateTimeline() r.SetMediaTrackInfo_Value(T(0),"C_LANEPLAYS:0",1) r.UpdateArrange()'
        )
        r.rounds(20)
        active, shown, editable = s.shown()
        T.check("fixed lanes: one can be edited", editable == active, s.shown())
        T.check("... and the one that is not heard is not shown", "0.2" not in shown.split(), shown)
        T.check("... and the others are", shown == "0.0 0.1 new", shown)
        # REAPER before 7.23 opens it too, and it is taken out again: nobody may notice
        s.lua(
            'STEP("one") STEP("two") r.Undo_DoUndo2(0) SELECT("0.0","0.1","1.0") r.SetMediaItemInfo_Value(REGION(0,"late",10,2,60),"I_FIXEDLANE",0) r.UpdateArrange()'
        )
        picked = 'local o={} for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) if r.IsMediaItemSelected(it) then o[#o+1]=NAME(r.GetActiveTake(it)) end end return table.concat(o," ")'
        active = s.shown()[0]
        s.shows(
            "a new region in the lane that is heard", active, "0.0 0.1 late new".replace(active, "")
        )
        T.check("... the selection stays", s.lua(picked) == "0.0 0.1 1.0", s.lua(picked))

        def quiet():
            return s.lua('return STEPS().." "..VIEW().." "..BITS("midieditor")')

        before = quiet()
        r.rounds(60)
        T.check("... then it is quiet, and Redo is there", quiet() == before, (before, quiet()))
        T.check("... with Redo", "/two/" in before, before)
        s.attack(
            "fixed lanes, Select All and Delete",
            active,
            lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
        )
        # Undo brings as many regions as there were, but not the same ones. A moment before, the helper has found the old ones
        s.lua(f"{SONG} if not E() then r.Main_OnCommand({OPEN},0) end")
        s.shows("the song again", "0.1", "0.0 0.2")
        kept = []
        for i in range(8):
            s.lua(
                'SELECT("0.1","1.0") r.Undo_OnStateChangeEx2(0,"selected",-1,-1) r.Undo_BeginBlock2(0) r.DeleteTrackMediaItem(T(0),FIND("0.0")) REGION(0,"0.0",0,2,60) r.Undo_EndBlock2(0,"another region",-1)'
            )
            time.sleep(0.5 + i * 0.017)
            s.lua("r.Undo_DoUndo2(0)")
            time.sleep(0.5)
            kept.append((s.lua(picked), s.shown()))
        want = ("0.1 1.0", ("0.1", "0.0 0.1 0.2", "0.1"))
        T.check("Undo of another region: the selection stays", kept == [want] * 8, kept)


def score(T):
    """the score, and a region of another track is selected and divided: REAPER 7.18 would end, so there the score stays with its region"""
    FOLLOW_BIT = (
        0x80  # of "midieditor", it is set when the active region does not follow the selection
    )
    stays = VERSION < 7019
    with start(T) as r:
        s = Roll(r, T)
        s.open()

        def setting_in_file():
            with open(r.dir + "/reaper.ini") as f:
                return int(re.search(r"(?m)^midieditor=(\d+)", f.read())[1])

        def in_file():
            return setting_in_file() & FOLLOW_BIT

        for on, others in ((False, ""), (True, "0.0 0.2")):
            what = f"Show Other Regions {'on' if on else 'off'}"
            s.lua(SONG + f"if not E() then r.Main_OnCommand({OPEN},0) end DO({PIANO})")
            s.switch(on)
            s.shows(f"{what}: the piano roll", "0.1", others)
            s.lua(f"DO({SCORE})")
            r.rounds(4)
            s.select("1.0")
            s.shows(f"{what}: another region is selected", "0.1" if stays else "1.0", "")
            s.lua(f"r.SetEditCurPos(1,false,false) r.Main_OnCommand({SPLIT},0)")
            r.rounds(10)
            T.check("... and divided", s.lua("return r.CountMediaItems(0)") == "6")
            s.lua(f"r.Main_OnCommand({OPEN},0)")
            s.shows("... and opened", "1.0", "")
            s.switch(not on)
            s.switch(on)
            T.check("... the file has the user's own setting", not in_file(), in_file())
            # an option of the score makes REAPER write its settings, also what is held. The first one is
            # the option of that bit
            own = setting_in_file()
            for action in (40826, 40891) if stays else ():
                s.lua(f"DO({action})")
                r.rounds(10)
                T.check(f"... option {action}: not in the file", not in_file(), in_file())
                s.lua(f"DO({action})")
                r.rounds(10)
                now = setting_in_file()
                T.check("... and back: the file is as before", now == own, (hex(now), hex(own)))
            if stays:
                s.lua("DO(40891,40891)")  # too quick for the helper: it is noticed after the score
            # switching off writes the settings: the score has to stay with its region in this moment too
            s.switch(True)
            s.lua('SWITCH() SELECT("0.0")')
            r.rounds(10)
            s.shows("... switched off while another is selected", "1.0" if stays else "0.0", "")
            s.switch(on)
            s.lua(f"DO({PIANO})")
            r.rounds(10)
            s.select("0.0")
            s.shows("... the piano roll follows the selection", "0.0", others.replace("0.0", "0.1"))
            T.check(
                "... with the user's setting",
                not int(s.lua('return BITS("midieditor")')) & FOLLOW_BIT,
            )
            now = setting_in_file()
            T.check("... the file has it too", now == own, (hex(now), hex(own)))


def tabs(T):
    """two project tabs"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.switch(True)
        s.shows("first tab", "0.1", "0.0 0.2")
        first = s.events()
        s.lua(f"r.Main_OnCommand({NEW_TAB},0)")
        time.sleep(0.5)
        s.lua('r.InsertTrackAtIndex(0,false) REGION(0,"a",0,2,60) REGION(0,"b",2,2,62) SELECT("a")')
        s.open()
        s.shows("second tab", "a", "b")
        s.attack(
            "Select All and Delete in the second tab",
            "a",
            lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"),
        )
        for i in range(3):
            s.lua(f"r.Main_OnCommand({NEXT_TAB},0)")
            time.sleep(0.5)
            r.rounds(12)
            if s.lua('return tostring(FIND("0.1")~=nil)') == "true":
                T.check(
                    "back in the first tab: no note is changed",
                    s.events() == first,
                    s.changed(first),
                )
                s.lua("if not E() then r.Main_OnCommand(40153,0) end")
                r.rounds(12)
                active = s.shown()[0]
                s.shows("... and its regions are shown", active, "0.0 0.1 0.2".replace(active, ""))
                s.attack(
                    "Select All and Transpose there",
                    active,
                    lambda: s.lua(f"DO({SELECT_ALL},40177)"),
                )
                first = s.events()
            else:
                T.check(
                    "the second tab: b has its notes",
                    ":90" in [v[1] for v in s.events().values() if v[0] == "b"][0],
                )


# "0.1" twice more as copies that share its notes: "0.1p" on its track, "1.1p" on the second one, and
# "0.0" once more: "0.0p". Then the helper's openings of a region are counted
POOL_KIT = """function COPY(name,new,track,at) SELECT(name) r.SetOnlyTrackSelected(T(0)) r.Main_OnCommand(40698,0) r.SetOnlyTrackSelected(T(track)) r.SetEditCurPos(at,false,false) r.Main_OnCommand(41072,0)
  r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),"P_NAME",new,true) end
function POOLS() local ids,o={},{} for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) local id=select(2,r.GetItemStateChunk(it,"",false)):match("POOLEDEVTS (%S+)") ids[id]=ids[id] or {} table.insert(ids[id],NAME(r.GetActiveTake(it))) end
  for _,names in pairs(ids) do if names[2] then table.sort(names) o[#o+1]=table.concat(names,"=") end end table.sort(o) return table.concat(o," ") end
Openings=0 local run=r.Main_OnCommand r.Main_OnCommand=function(action,...) if action==40153 then Openings=Openings+1 end return run(action,...) end return 1"""
POOL_SONG = (
    SONG
    + 'COPY("0.1","0.1p",0,8) COPY("0.1","1.1p",1,10) COPY("0.0","0.0p",0,12) r.SetEditCurPos(0,false,false) SELECT("0.1") r.Undo_OnStateChangeEx2(0,"copies",-1,-1) '
)


def pooled(T):
    """regions that share their notes: a change of the active one is in all its copies, as always, and in nothing else"""
    all_pools = "0.0=0.0p 0.1=0.1p=1.1p"
    family = ["0.1", "0.1p", "1.1p"]
    others = "0.0 0.0p 0.1p 0.2"
    with start(T) as r:
        s = Roll(r, T)
        s.lua(POOL_KIT)

        def begin():
            s.lua(POOL_SONG + "if not E() then r.Main_OnCommand(40153,0) end")
            s.shows("the song with its copies", "0.1", others)

        def pools_are(what, want=all_pools):
            got = s.lua("return POOLS()")
            T.check(f"{what}: the same regions share their notes", got == want, got)

        def rests(what):
            """nothing is opened again and again, the project does not change by itself"""
            look = lambda: s.lua('return Openings.." "..STEPS().." "..VIEW()')
            r.rounds(12)
            before = look()
            r.rounds(60)
            T.check(f"{what}: then it is quiet", look() == before, (before, look()))

        def change(what, act, names):
            before = s.events()
            act()
            time.sleep(0.2)
            s.r.rounds(12)
            changed = s.changed(before)
            T.check(f"{what}: changes {' '.join(names) or 'nothing'}", changed == names, changed)

        s.lua(POOL_SONG)
        s.open()
        steps, notes = s.lua("return STEPS()"), s.events()
        s.switch(True)
        s.shows("on", "0.1", others)
        T.check(
            "no step, no change",
            s.lua("return STEPS()") == steps and s.events() == notes,
            (steps, s.lua("return STEPS()"), s.changed(notes)),
        )
        pools_are("on")
        rests("on")

        for name, actions in COMMANDS.items():
            begin()
            s.lua("r.SetEditCurPos(2.3,false,false)")
            before = s.events()
            s.lua(f"DO({SELECT_ALL},{actions})")
            r.rounds(12)
            changed = s.changed(before)
            T.check(f"{name}: all copies change or none", changed in (family, []), changed)
            if name in ("Delete", "Transpose"):
                T.check("... all", changed == family, changed)
            pools_are(name)
            s.shows(f"{name}: still shown and locked", "0.1", others)
        rests("after the commands")

        # Undo and Redo, with the helper's turns between them
        begin()
        first = s.events()
        # our command: the undo step of REAPER's own transposing comes only 0.75 seconds later. An Undo
        # before that is right too, but in pooled regions Redo is gone then
        transpose = 'r.NamedCommandLookup("_RSREAPERTINO_MIDI_TRANSPOSE_UP_MIDI")'
        change("Transpose", lambda: s.lua(f"DO({SELECT_ALL},{transpose})"), family)
        second = s.events()
        time.sleep(0.8)
        s.lua(f"r.Main_OnCommand({UNDO},0)")
        s.shows("Undo", "0.1", others)
        T.check("... the notes are back", s.events() == first, s.changed(first))
        pools_are("Undo")
        s.lua(f"r.Main_OnCommand({REDO},0)")
        s.shows("Redo", "0.1", others)
        T.check("... the change is back", s.events() == second, s.changed(second))
        pools_are("Redo")
        rests("Redo")

        # the copies as the active region, and one on another track
        for active, rest in (
            ("0.1p", "0.0 0.0p 0.1 0.2"),
            ("1.1p", "1.0 1.1"),
            ("0.1", others),
        ):
            s.select(active)
            s.shows(f"{active} picked", active, rest)
            change(f"Transpose in {active}", lambda: s.lua(f"DO({SELECT_ALL},40177)"), family)
            pools_are(active)
            rests(active)
        s.select("0.0p")
        s.shows("a copy of another region", "0.0p", "0.0 0.1 0.1p 0.2")
        change("Transpose there", lambda: s.lua(f"DO({SELECT_ALL},40177)"), ["0.0", "0.0p"])

        # with the mouse: a faded copy is as safe as any other region, the active one takes it along
        begin()
        s.lua("DO(1011,1011,1011,1011,1011)")
        r.rounds(12)
        faded, own = s.place(9.2 + 8, 63), s.place(4.2, 62)
        T.check("(both are in the picture)", s.x0 < own[0] < faded[0] < 1900, (own, faded))
        change("a drag of a faded note", lambda: s.k.drag(*faded, faded[0], faded[1] + 24), [])
        change("a click on it and Delete", lambda: (s.k.click(*faded), s.k.press("delete")), [])
        change("a drag of an own note", lambda: s.k.drag(*own, own[0], own[1] - 24), family)
        s.shows("after the mouse", "0.1", others)
        pools_are("after the mouse")

        # several selected regions, among them copies of one another
        begin()
        s.lua("DO(2)")
        s.lua('SELECT("0.1","0.1p","1.1p","0.0") r.Main_OnCommand(40153,0)')
        T.until(
            "opened with four selected regions: one can be edited",
            lambda: len(s.shown()[2].split()) == 1,
            s.shown,
        )
        rests("four selected regions")
        active = s.shown()[0]
        mine = family if active in family else ["0.0", "0.0p"]
        change("Delete there", lambda: s.lua(f"DO({SELECT_ALL},{DELETE})"), mine)
        pools_are("four selected regions")

        # what is done with the regions themselves
        begin()
        s.lua('r.DeleteTrackMediaItem(T(0),FIND("0.1p")) r.UpdateArrange()')
        s.shows("a copy is deleted", "0.1", "0.0 0.0p 0.2")
        pools_are("a copy is deleted", "0.0=0.0p 0.1=1.1p")
        s.lua('COPY("0.1","0.1q",0,16) SELECT("0.1")')
        s.shows("another copy is pasted", "0.1", "0.0 0.0p 0.1q 0.2")
        change(
            "Transpose with the new copy",
            lambda: s.lua(f"DO({SELECT_ALL},40177)"),
            ["0.1", "0.1q", "1.1p"],
        )
        rests("at the end")
        s.lua("SWITCH()")
        s.shows("off", "0.1", "")
        pools_are("off", "0.0=0.0p 0.1=0.1q=1.1p")


def at_random(T, seeds=(1, 2, 3), steps=70):
    """anything in any order, often without a pause: an editing command changes the active region only, and there is always exactly one that can be edited after a moment"""
    edits = [
        f"{SELECT_ALL},{DELETE}",
        f"{SELECT_ALL},40177",
        f"{SELECT_ALL},40463",
        f"{SELECT_ALL},{COPY},{PASTE}",
        f"{SELECT_ALL},40902",
    ]
    arrange = [
        "local n=r.CountMediaItems(0) SELECT(NAME(r.GetActiveTake(r.GetMediaItem(0,RND%n))))",
        "r.SelectAllMediaItems(0,true) r.UpdateArrange()",
        f"r.SetEditCurPos(RND%80/10,false,false) r.Main_OnCommand({SPLIT},0)",
        'if r.CountMediaItems(0)>4 then local it=r.GetMediaItem(0,RND%r.CountMediaItems(0)) r.Undo_BeginBlock2(0) r.DeleteTrackMediaItem(r.GetMediaItem_Track(it),it) r.Undo_EndBlock2(0,"delete",-1) r.UpdateArrange() end',
        'r.Undo_BeginBlock2(0) REGION(RND%2,"n"..RND,RND%9,1,50+RND%20) r.Undo_EndBlock2(0,"new",-1) r.UpdateArrange()',
        f"r.Main_OnCommand({UNDO},0)",
        f"r.Main_OnCommand({REDO},0)",
        "DO(1011)",
        "DO(1012)",
        "SWITCH()",
        f"DO({CLOSE})",
        f"DO({SCORE})",
        f"DO({PIANO})",
    ]
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        for seed in seeds:
            rnd = random.Random(seed)
            s.lua(f"{SONG} if not E() then r.Main_OnCommand(40153,0) end DO({PIANO})")
            s.switch(True)
            bad, edited, done = [], 0, []
            for step in range(steps):
                for _ in range(rnd.randint(1, 3)):
                    code = rnd.choice(arrange)
                    done.append(code[:40])
                    # REAPER 7.18 ends when it goes on to another region while the score opens. That
                    # takes a selection less than a tenth of a second before, which no hand can do
                    is_old_score = VERSION < 7019 and str(SCORE) in code
                    if is_old_score:
                        r.rounds(3)
                    s.lua(
                        f"RND={rnd.randrange(10000)} if E() or not ([[{code}]]):find('DO') and not ([[{code}]]):find('SWITCH') then {code} end"
                    )
                    # the helper needs a moment until the score stays with its region
                    if is_old_score:
                        r.rounds(2)
                if rnd.random() < 0.5:
                    r.rounds(rnd.randint(1, 12))
                s.lua(
                    "if not E() and r.CountSelectedMediaItems(0)==0 then r.SetMediaItemSelected(r.GetMediaItem(0,0),true) end if not E() then r.Main_OnCommand(40153,0) end"
                )
                r.rounds(rnd.randint(4, 12))
                if s.lua("return tostring(E()~=nil)") != "true":
                    continue
                edit = rnd.choice(edits)
                s.lua(f"r.SetEditCurPos({rnd.randrange(90) / 10},false,false)")
                # one call: nothing can come between. A region without a note that can be
                # selected gets some first: it was emptied, or all notes lie behind its end
                got = s.lua(f"""local take=r.MIDIEditor_GetTake(E()) local _,g=r.GetSetMediaItemInfo_String(r.GetMediaItemTake_Item(take),"GUID","",false) local from,to=INSIDE(take) if from then for i=0,2 do r.MIDI_InsertNote(take,false,false,from+(to-from)*i//4,from+(to-from)*(i+1)//4,0,60+i,90) end end local before=EVENTS() local on=r.GetExtState("ReaPertino","other_regions")~="" DO({edit}) local a,b={{}},{{}}
                  for x in before:gmatch("[^\\n]+") do a[x:match("%S+")]=x end for x in EVENTS():gmatch("[^\\n]+") do b[x:match("%S+")]=x end local o={{}} for k,x in pairs(a) do if k~=g and b[k]~=x then o[#o+1]=x:match("%S+ (%S+)") end end return tostring(on).." "..tostring(a[g]~=b[g]).." "..table.concat(o,",")""").split(
                    " "
                )
                edited += got[1] == "true"
                if got[0] == "true" and got[2]:
                    bad.append((step, edit, got[2], done[-4:]))
            T.check(f"seed {seed}: no region is changed by mistake", not bad, bad[:3])
            T.check(f"seed {seed}: it did edit", edited > steps / 2, edited)
            s.switch(True)
            s.lua(
                f"if not E() then r.SetMediaItemSelected(r.GetMediaItem(0,0),true) r.Main_OnCommand(40153,0) end DO({PIANO})"
            )
            r.rounds(20)
            active, shown, editable = s.shown()
            wanted = s.lua(
                "local t=r.GetMediaItemTake_Track(r.MIDIEditor_GetTake(E())) return r.CountTrackMediaItems(t)"
            )
            T.check(
                f"seed {seed}: at the end all of the track, one to be edited",
                str(len(shown.split())) == wanted and editable == active,
                (s.shown(), wanted),
            )
        T.check(
            "the locators and the cycle were left alone",
            s.lua(
                "local a,b=r.GetSet_LoopTimeRange2(0,false,true,0,0,false) return a..b..r.GetSetRepeat(-1)"
            )
            == "0.00.00",
        )


def look(T):
    """one, three and twenty regions, and the entry of the menu"""
    with start(T) as r:
        s = Roll(r, T)
        s.open()
        s.picture("off")
        s.switch(True)
        s.lua("DO(1011)")
        im = s.picture("three")
        x, y = map(int, s.place(8.2, 64))
        s.lua('SELECT("0.0","0.2") r.Main_OnCommand(40697,0) SELECT("0.1")')
        s.shows("one region", "0.1", "")
        row = s.picture("one").getpixel((x, y))
        T.check(
            "the notes of deleted regions are gone",
            im.getpixel((x, y)) != row and max(row) - min(row) < 4,
            (im.getpixel((x, y)), row),
        )
        s.lua(
            'for i=0,19 do if i~=1 then REGION(0,"0."..i,i*2,2,54+i*7%17,8) end end DO(1011,1011,1011,1011)'
        )
        s.shows("twenty regions", "0.1", " ".join(f"0.{i}" for i in range(20) if i != 1))
        s.picture("twenty")
        # the entry in the menu, clicked with the mouse
        T.check("the entry has a tick", s.lua("return TICK()") == "1")
        x = edges(r)[0] - 8 + 183
        s.k.click(x, 705)
        time.sleep(1)
        s.r.shot(f"{PICTURES or r.dir}/other-regions-{VAR}-menu.png")
        s.k.click(x + 80, 890)
        s.shows("a click on it switches it off", "0.1", "")


def many(T):
    """1000 regions on the track: the helper must not ask for all of them in every round, it once took 15 % of a processor core"""
    with start(T) as r:
        s = Roll(r, T)
        s.lua(
            'for i=3,999 do local it=r.CreateNewMIDIItemInProj(T(0),i*2,i*2+2) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it),"P_NAME","0."..i,true) end SELECT("0.1")'
        )
        s.open()
        s.switch(True)
        count = "local n=0 while r.MIDIEditor_EnumTakes(E(),n,false) do n=n+1 end return n"
        T.until("all are visible", lambda: s.lua(count) == "1000", lambda: s.lua(count))
        s.lua(
            "Asked=0 local ask=r.MIDIEditor_EnumTakes r.MIDIEditor_EnumTakes=function(...) Asked=Asked+1 return ask(...) end Since=r.time_precise()"
        )
        time.sleep(4)
        asked = float(s.lua("return Asked/(r.time_precise()-Since)"))
        T.check("it asks for less than 6000 regions in a second", asked < 6000, asked)
        s.lua('REGION(0,"0.new",2000,2,60)')
        T.until("a new region comes", lambda: s.lua(count) == "1001", lambda: s.lua(count), 2)
        s.lua('SELECT("0.7")')
        editable = 'return ACTIVE().."|"..SHOWN(true)'
        T.until(
            "another region can be edited, and only this one",
            lambda: s.lua(editable) == "0.7|0.7",
            lambda: s.lua(editable),
            2,
        )


PARTS = {
    f.__name__: f
    for f in (
        *(switch, restarted, mouse, commands, tracks),
        *(views, score, tabs, pooled, at_random, many, look),
    )
}


def main():
    names = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    T = Report("other regions " + " ".join([*names, VAR]))
    for name in names:
        PARTS[name](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
