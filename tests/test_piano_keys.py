#!/usr/bin/env python3
"""Keys that go between the tracks and the piano roll, pressed as a user does.
python3 tests/test_piano_keys.py [undo] [soon] [same] [transpose] [nudge] [quick] [unquantize] [follow] [others]    without a name: all"""

from common import *

OPEN = 40153  # "Open in built-in MIDI editor"
# two tracks, three regions on the first one. Regions are known by the name of their take
SONG = (
    """r=reaper function T(i) return r.GetTrack(0,i) end function E() return r.MIDIEditor_GetActive() end
function NAME(t) return t and (select(2,r.GetSetMediaItemTakeInfo_String(t,"P_NAME","",false))) or "-" end
function FIND(name) for i=0,r.CountMediaItems(0)-1 do local it=r.GetMediaItem(0,i) if NAME(r.GetActiveTake(it))==name then return it end end end
function REGION(name,at) local t=r.GetActiveTake(r.CreateNewMIDIItemInProj(T(0),at,at+2)) r.GetSetMediaItemTakeInfo_String(t,"P_NAME",name,true) r.MIDI_InsertNote(t,false,false,0,480,0,60,80) end
function ACTIVE() return E() and NAME(r.MIDIEditor_GetTake(E())) or "none" end
function SELECTED() local o={} for i=0,r.CountSelectedMediaItems(0)-1 do o[#o+1]=NAME(r.GetActiveTake(r.GetSelectedMediaItem(0,i))) end return table.concat(o," ") end
function HISTORY() return tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0)) end
for i=0,1 do r.InsertTrackAtIndex(i,false) end REGION("a",0) REGION("b",2) REGION("c",4) r.SetOnlyTrackSelected(T(0)) r.SetMediaItemSelected(FIND("b"),true)
r.GetSet_ArrangeView2(0,true,0,0,0,30) r.Main_OnCommand(%d,0) r.Undo_OnStateChangeEx2(0,"song",-1,-1) return 1"""
    % OPEN
)


class Stage:
    def __init__(s, r):
        s.r, s.lua = r, r.lua
        r.close_about()
        s.k = Keys(r.d, r)
        s.lua(SONG)
        wait(lambda: s.lua("return ACTIVE()") == "b")
        time.sleep(1)
        _, s.left, s.top = edges(r)

    def click(s, seconds):
        """into the first track, at this time"""
        x, y = s.lua(
            f'local from=r.GetSet_ArrangeView2(0,false,0,0,0,0) local t=T(0) return ({seconds}-from)*r.GetHZoomLevel().." "..r.GetMediaTrackInfo_Value(t,"I_TCPY")+r.GetMediaTrackInfo_Value(t,"I_TCPH")*0.6'
        ).split()
        s.k.click(s.left + float(x), s.top + float(y))
        s.r.rounds(6)


def undo(T):
    """Tab leaves Undo and Redo alone, also when a script changed something without an undo step before"""
    with installed(0, size=(1920, 1080)) as r:
        s = Stage(r)
        in_roll = lambda: s.lua(
            "local w=r.BR_Win32_GetFocus() while w do if w==E() then return 'true' end w=r.BR_Win32_GetParent(w) end return 'false'"
        )
        for before in ("nothing", "notes selected by a script"):
            s.click(3)
            s.lua(
                'r.SetMediaTrackInfo_Value(T(1),"D_VOL",0.5) r.Undo_OnStateChangeEx2(0,"volume",-1,-1) r.Undo_DoUndo2(0)'
            )
            r.rounds(6)
            history = s.lua("return HISTORY()")
            T.check(f"{before}: there is a Redo", history.endswith("|volume"), history)
            for there in ("true", "false"):
                if before != "nothing":
                    s.lua(
                        'local t=r.GetActiveTake(FIND("a")) local _,on=r.MIDI_GetNote(t,0) r.MIDI_SelectAll(t,not on)'
                    )
                s.k.press("tab")
                where = "to the piano roll" if there == "true" else "back to the tracks"
                T.until(f"{before}: Tab {where}", lambda: in_roll() == there, in_roll)
                r.rounds(6)
                now = s.lua("return HISTORY()")
                T.check("... Undo and Redo stay", now == history, f"{now}, before {history}")


def soon(T):
    """Undo and Redo right after transposing: REAPER's own action writes its undo step only 0.75 seconds later, an Undo before that took back two steps and Redo brought nothing"""
    with installed(2, size=(1920, 1080)) as r:
        s = Stage(r)
        pitch = lambda: s.lua(
            'return math.floor((select(7,r.MIDI_GetNote(r.GetActiveTake(FIND("b")),0))))'
        )
        state = lambda: pitch() + " " + s.lua("return tostring(r.Undo_CanUndo2(0))")
        s.click(3)  # the keys go to the tracks
        s.k.press("tab")
        r.rounds(6)
        s.lua(
            'r.MIDI_SelectAll(r.GetActiveTake(FIND("b")),true) r.Undo_OnStateChangeEx2(0,"the step before",-1,-1)'
        )
        before = "60 the step before"
        keys = {"alt+up": "61", "alt+down": "59", "alt+shift+up": "72", "alt+shift+down": "48"}
        for key, moved in keys.items():
            for pause in (0, 0.2, 0.4, 0.6, 0.9):  # around the 0.75 seconds
                what = f"{key}, {pause} s, "
                s.k.press(key)
                T.until(f"{what}transposed", lambda: pitch() == moved, pitch, 1)
                time.sleep(pause)
                s.k.press("cmd+z")
                T.until(f"{what}Undo takes back one step", lambda: state() == before, state, 1)
                # REAPER's late step would come now; before 7.40 it does, and Redo is gone
                time.sleep(0.9 if pause == 0.2 and VERSION >= 7040 else 0.1)
                s.k.press("shift+cmd+z")
                T.until(f"{what}Redo brings the notes back", lambda: pitch() == moved, state, 1)
                s.k.press("cmd+z")
                T.until(f"{what}Undo again", lambda: state() == before, state, 1)
        s.lua(
            'r.MIDI_SelectAll(r.GetActiveTake(FIND("b")),false) r.Undo_OnStateChangeEx2(0,"none",-1,-1)'
        )
        s.k.press("alt+up")
        time.sleep(1)
        T.check("no note is selected: no undo step", state() == "60 none", state())


# what is in the region before transposing. N(from, to, pitch, is it selected), A(place, pitch): aftertouch
CONTENTS = {
    "one of three notes at the top": "N(0,480,126,true) N(480,960,127,true) N(960,1400,120,true)",
    "one of two notes at the bottom": "N(0,480,0,true) N(480,960,5,true)",
    "a note onto others": "N(0,960,60,true) N(480,1200,61,false) N(0,900,72,false) N(0,900,48,false) N(0,900,59,false)",
    "octaves of different length": "N(0,480,48,true) N(0,960,60,true) N(0,240,72,true)",
    "a chord": "N(0,960,60,true) N(0,960,61,true) N(0,960,62,true)",
    "marks of the score": 'N(0,960,60,true) N(960,1500,64,false) r.MIDI_InsertTextSysexEvt(t,false,false,0,15,"NOTE 0 60 articulation staccato") r.MIDI_InsertTextSysexEvt(t,false,false,960,15,"NOTE 0 64 text x")',
    "aftertouch": "N(0,960,60,true) N(960,1500,60,false) N(0,960,64,false) A(100,60,true) A(500,60,false) A(1100,60,false) A(200,64,false)",
    "nothing selected": "N(0,960,60,false)",
}
TRANSPOSING = {"UP": 40177, "DOWN": 40178, "OCTAVE_UP": 40179, "OCTAVE_DOWN": 40180}


def same(T):
    """our transposing gives the same region as REAPER's own"""
    with installed(3, size=(1920, 1080)) as r:
        s = Stage(r)

        def after(content, action):
            s.lua(
                'local t=r.GetActiveTake(FIND("b")) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) '
                "local function N(from,to,pitch,on) r.MIDI_InsertNote(t,on,false,from,to,0,pitch,90,true) end local function A(at,pitch,on) r.MIDI_InsertCC(t,on,false,at,160,0,pitch,50) end "
                f"{content} r.MIDI_Sort(t) return 1"
            )
            r.rounds(3)
            s.lua(f"r.MIDIEditor_OnCommand(E(),{action}) return 1")
            r.rounds(3)
            # notes and other events as they are, in an order of their own
            return s.lua(
                'local t=r.GetActiveTake(FIND("b")) local o,_,notes,ccs,texts={},r.MIDI_CountEvts(t) for i=0,notes-1 do o[#o+1]="note "..table.concat({select(4,r.MIDI_GetNote(t,i))}," ")..tostring(select(2,r.MIDI_GetNote(t,i))) end '
                'for i=0,ccs-1 do o[#o+1]="cc "..table.concat({select(4,r.MIDI_GetCC(t,i))}," ") end for i=0,texts-1 do o[#o+1]="text "..table.concat({select(4,r.MIDI_GetTextSysexEvt(t,i))}," ") end table.sort(o) return table.concat(o,", ")'
            )

        for what, content in CONTENTS.items():
            for name, action in TRANSPOSING.items():
                want = after(content, action)
                got = after(
                    content, f'r.NamedCommandLookup("_RSREAPERTINO_MIDI_TRANSPOSE_{name}_MIDI")'
                )
                T.check(
                    f"{what}, {name}", got == want and "note" in got, f"{got}\n    REAPER: {want}"
                )


# counts the notes that reach the instrument
LISTENER = b"""desc:listener
options:gmem=reapertino_test
@block
while (midirecv(offset, kind, pitch, velocity)) (
  (kind & 0xf0) == 0x90 && velocity > 0 ? ( gmem[0] += 1; gmem[1] = pitch; );
  midisend(offset, kind, pitch, velocity);
);
"""
CORRECT_OVERLAPS = 40681  # "Options: Correct overlapping notes while editing"
CLOSE_EDITOR = 2
MANY_NOTES = 8000


def transpose(T):
    """what REAPER's own transposing does and ours has to do too: the notes are heard, notes in between stay whole, regions that share their notes go along, and thousands of notes are no problem"""
    with installed(2, size=(1920, 1080), files={"Effects/listener.jsfx": LISTENER}) as r:
        s = Stage(r)
        up = 'r.NamedCommandLookup("_RSREAPERTINO_MIDI_TRANSPOSE_UP_MIDI")'
        s.lua(
            'function N(from,to,pitch,on) r.MIDI_InsertNote(t,on,false,from,to,0,pitch,90,true) end function NOTES(name) local o,t={},r.GetActiveTake(FIND(name)) for i=0,select(2,r.MIDI_CountEvts(t))-1 do local _,_,_,from,to,_,pitch=r.MIDI_GetNote(t,i) o[#o+1]=string.format("%d-%d:%d",from,to,pitch) end table.sort(o) return table.concat(o," ") end '
            f"function SHOW(name) if E() then r.MIDIEditor_OnCommand(E(),{CLOSE_EDITOR}) end r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(FIND(name),true) r.Main_OnCommand({OPEN},0) end "
            'r.gmem_attach("reapertino_test") r.TrackFX_AddByName(T(0),"listener.jsfx",false,-1) return 1'
        )

        s.lua('r.MIDI_SelectAll(r.GetActiveTake(FIND("b")),true) return 1')
        heard = lambda: s.lua("return math.floor(r.gmem_read(0))..' '..math.floor(r.gmem_read(1))")
        time.sleep(1)
        s.lua(f"r.gmem_write(0,0) r.MIDIEditor_OnCommand(E(),{up}) return 1")
        T.until("the transposed note is heard", lambda: heard() == "1 61", heard)

        # the second region has the notes of the first one, on another track
        s.lua(
            'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(FIND("a"),true) r.MIDI_SelectAll(r.GetActiveTake(FIND("a")),true) r.Main_OnCommand(40698,0) r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(10,false,false) r.Main_OnCommand(41072,0) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(r.GetSelectedMediaItem(0,0)),"P_NAME","twin",true) SHOW("twin") r.Undo_OnStateChangeEx2(0,"twin",-1,-1) return 1'
        )
        r.rounds(6)
        both = lambda: s.lua('return NOTES("a").." / "..NOTES("twin")')
        T.check("two regions with the same notes", both() == "0-480:60 / 0-480:60", both())
        for turn in ("first", "second"):
            s.lua(f"r.MIDIEditor_OnCommand(E(),{up}) return 1")
            T.until(f"both go up, {turn} time", lambda: both() == "0-480:61 / 0-480:61", both, 1)
            r.rounds(3)
            # as Cmd+Z in the tracks
            s.lua("r.Main_OnCommand(40029,0) return 1")
            T.until("... Undo brings both back", lambda: both() == "0-480:60 / 0-480:60", both, 1)
            time.sleep(1)

        # three quick presses, on the way the note lies over two others
        content = 't=r.GetActiveTake(FIND("c")) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) N(0,960,60,true) N(480,1200,61,false) N(240,480,62,false) N(600,1200,63,false) r.MIDI_Sort(t) r.Undo_OnStateChangeEx2(0,"content",-1,-1) return 1'
        s.lua('SHOW("c") return 1')
        r.rounds(6)
        s.lua(f"r.MIDIEditor_OnCommand(E(),{CORRECT_OVERLAPS}) return 1")
        after = {}
        for action in ("40177", up):
            s.lua(content)
            r.rounds(6)
            for _ in range(3):
                s.lua(f"r.MIDIEditor_OnCommand(E(),{action}) return 1")
            time.sleep(1)  # REAPER corrects them after 0.75 seconds
            after[action] = s.lua('return NOTES("c")')
        want = "0-600:63 240-480:62 480-1200:61 600-1200:63"
        T.check("with corrected overlaps", after["40177"] == after[up] == want, after)
        s.lua(f"r.MIDIEditor_OnCommand(E(),{CORRECT_OVERLAPS}) return 1")

        # a held key repeats 25 times a second or more
        s.lua(
            f't=r.GetActiveTake(FIND("c")) r.MIDI_SetAllEvts(t,"") for i=0,{MANY_NOTES - 1} do N(i*120,i*120+119,40+i%40,true) end r.MIDI_Sort(t) return 1'
        )
        r.rounds(6)
        seconds = [
            float(
                s.lua(
                    f"local start=r.time_precise() r.MIDIEditor_OnCommand(E(),{up}) return tostring(r.time_precise()-start)"
                )
            )
            for _ in range(5)
        ]
        T.check(f"{MANY_NOTES} notes are quick", sorted(seconds)[2] < 0.3, seconds)
        first = s.lua('return NOTES("c"):match("^0%-119:%d+")')
        T.check("... and all presses count", first == "0-119:45", first)


def nudge(T):
    """notes nudged onto others of the same pitch and back are as before, and so are those others"""
    with installed(3, size=(1920, 1080)) as r:
        s = Stage(r)
        s.lua(
            't=r.GetActiveTake(FIND("b")) r.MIDIEditor_OnCommand(E(),41013) '  # grid: 1/4
            "function N(from,to,pitch,on) r.MIDI_InsertNote(t,on,false,from,to,0,pitch,90,true) end function EVENTS() local o,at,tick,_,all={},1,0,r.MIDI_GetAllEvts(t,'') while at<=#all do local step,flags,message step,flags,message,at=string.unpack('i4Bs4',all,at) tick=tick+step o[#o+1]=tick..' '..flags..' '..message end table.sort(o) return table.concat(o,'|') end "
            'function START() local o={} for i=0,select(2,r.MIDI_CountEvts(t))-1 do local _,_,_,from,to=r.MIDI_GetNote(t,i) o[#o+1]=string.format("%d-%d",from,to) end return table.concat(o," ") end '
            'function DO(name) r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_"..name.."_MIDI")) end '
            'function FILL(fill) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) fill() r.MIDI_Sort(t) before=EVENTS() end return 1'
        )
        r.rounds(6)
        contents = {
            "onto the next": "N(960,1920,60,true) N(1920,2880,60,false) N(1920,2880,62,false)",
            "two in a row": "N(960,1920,60,true) N(1920,2880,60,true)",
            "with marks of the score and a curve": 'N(960,1920,60,true) N(1920,3000,60,false) r.MIDI_InsertTextSysexEvt(t,false,false,960,15,"NOTE 0 60 articulation staccato") r.MIDI_InsertCC(t,false,false,1920,0xB0,0,1,50) r.MIDI_SetCCShape(t,0,5,0.5)',
        }
        ways = (("NUDGE_RIGHT", "NUDGE_LEFT"), ("NUDGE_LONGER", "NUDGE_SHORTER"))
        for what, content in contents.items():
            for there, back in ways:
                s.lua(f"FILL(function() {content} end) return 1")
                changed = s.lua(f'DO("{there}") return tostring(EVENTS()~=before)')
                result = s.lua(f'DO("{back}") return tostring(EVENTS()==before).." "..START()')
                T.check(
                    f"{what}: {there} and {back}",
                    changed == "true" and result.startswith("true"),
                    result,
                )
        s.lua("FILL(function() N(960,1920,60,true) N(0,480,50,false) end) return 1")
        moved = s.lua('for _=1,3 do DO("NUDGE_RIGHT") end return START()')
        T.check("behind the end of the source", moved == "0-480 3840-4800", moved)

        # the region begins before its source: there is no place for notes
        s.lua(
            'FILL(function() N(240,1440,60,true) end) r.SetMediaItemTakeInfo_Value(t,"D_STARTOFFS",-1) return 1'
        )
        for name in ("NUDGE_LEFT", "QUANTIZE_HALF"):
            s.lua(f'DO("{name}") return 1')
            length = s.lua(
                "local _,_,_,from,to=r.MIDI_GetNote(t,0) return math.floor(to-from)..(from>=0 and '' or ' in front')"
            )
            T.check(f"{name} at the start of the source keeps the length", length == "1200", length)


def quick(T):
    """correcting overlaps can be taken back alone, and no command stands still with thousands of notes"""
    with installed(2, size=(1920, 1080)) as r:
        s = Stage(r)
        s.lua(
            't=r.GetActiveTake(FIND("b")) function N(from,to,pitch,on) r.MIDI_InsertNote(t,on,false,from,to,0,pitch,90,true) end '
            'function NOTES() local o={} for i=0,select(2,r.MIDI_CountEvts(t))-1 do local _,on,_,from,to=r.MIDI_GetNote(t,i) o[#o+1]=string.format("%d-%d%s",from,to,on and "*" or "") end return table.concat(o," ") end '
            'function DO(name) local start=r.time_precise() r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_"..name.."_MIDI")) return tostring(r.time_precise()-start) end '
            'r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) N(0,960,60,true) N(480,1200,60,true) r.MIDI_Sort(t) r.Undo_OnStateChangeEx2(0,"the step before",-1,-1) return 1'
        )
        s.click(3)
        s.k.press("tab")
        before, corrected = "0-960* 480-960*", "0-480* 480-1200*"
        state = lambda: s.lua('t=r.GetActiveTake(FIND("b")) return NOTES().."|"..HISTORY()')
        s.k.press("backslash")
        step = "ReaPertino: Correct overlapping notes"
        T.until("the overlap is gone", lambda: state() == f"{corrected}|{step}|nil", state)
        s.k.press("cmd+z")
        T.until("Undo", lambda: state() == f"{before}|the step before|{step}", state)
        s.k.press("shift+cmd+z")
        T.until("Redo", lambda: state() == f"{corrected}|{step}|nil", state)
        s.k.press("backslash")
        r.rounds(4)
        T.check("nothing to correct: no step", state() == f"{corrected}|{step}|nil", state())

        s.lua(
            f'r.MIDI_SetAllEvts(t,"") for i=0,{MANY_NOTES - 1} do N(i*120,i*120+119,40+i%40,true) end r.MIDI_Sort(t) many=select(2,r.MIDI_GetAllEvts(t,"")) return 1'
        )
        for name in ("FIRST", "OVERLAPPED", "REPEAT", "NUDGE_RIGHT", "SPLIT_LOCATORS"):
            seconds = float(
                s.lua(
                    f'r.MIDI_SetAllEvts(t,many) r.GetSet_LoopTimeRange2(0,true,true,2.1,2.7,false) return DO("{name}")'
                )
            )
            count = int(s.lua("return select(2,r.MIDI_CountEvts(t))"))
            want = MANY_NOTES * 2 if name == "REPEAT" else MANY_NOTES
            T.check(
                f"{name} with {MANY_NOTES} notes",
                seconds < 1.5 and want <= count <= want + 2,
                (seconds, count),
            )

        # quantized notes are written one by one, but only as long as that is quick
        s.lua(
            "r.MIDI_SetAllEvts(t,many) r.MIDIEditor_OnCommand(E(),40469) r.MIDI_SelectAll(t,false) r.MIDI_SetNote(t,0,true) return 1"
        )
        for name in ("FOLLOWING", "TRANSPOSE_UP", "NUDGE_RIGHT"):
            seconds = float(s.lua(f'return DO("{name}")'))
            T.check(f"{name} with {MANY_NOTES} quantized notes", seconds < 1.5, seconds)


def unquantize(T):
    """after quantizing REAPER knows where the notes were. Our commands keep that for all notes that they do not move"""
    with installed(2, size=(1920, 1080)) as r:
        s = Stage(r)
        s.lua(
            't=r.GetActiveTake(FIND("b")) function NOTES() local o={} for i=0,select(2,r.MIDI_CountEvts(t))-1 do local _,_,_,from,to=r.MIDI_GetNote(t,i) o[#o+1]=string.format("%d-%d",from,to) end return table.concat(o," ") end return 1'
        )
        s.click(3)
        s.k.press("tab")
        played, quantized = "20-130 250-400 700-990", "0-110 240-390 720-1010"
        for name, want in (
            ("FIRST", played),
            ("LAST", played),
            ("TRANSPOSE_UP", played),
            ("NUDGE_RIGHT", "240-350 250-400 700-990"),
            ("REPEAT", "20-130 240-350 250-400 700-990"),
        ):
            s.lua(
                't=r.GetActiveTake(FIND("b")) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) for i,n in ipairs{{20,130},{250,400},{700,990}} do r.MIDI_InsertNote(t,true,false,n[1],n[2],0,58+2*i,90,true) end r.MIDI_Sort(t) r.MIDIEditor_OnCommand(E(),40469) return 1'
            )
            r.rounds(3)
            T.check(
                f"{name}: quantized", s.lua("return NOTES()") == quantized, s.lua("return NOTES()")
            )
            only_first = name in ("NUDGE_RIGHT", "REPEAT")
            if only_first:
                s.lua("for i=1,2 do r.MIDI_SetNote(t,i,false) end return 1")
            s.lua(
                f'r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_{name}_MIDI")) return 1'
            )
            r.rounds(3)
            s.lua("r.MIDI_SelectAll(t,true) r.MIDIEditor_OnCommand(E(),40402) return 1")
            r.rounds(3)
            T.check(
                "... and back at their old places",
                s.lua("return NOTES()") == want,
                s.lua("return NOTES()"),
            )

        # over another one of its pitch and back: all have their length again, as in a region without quantized notes
        s.lua(
            't=r.GetActiveTake(FIND("b")) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) for i,n in ipairs{{20,400},{490,700}} do r.MIDI_InsertNote(t,true,false,n[1],n[2],0,60,90,true) end r.MIDI_Sort(t) r.MIDIEditor_OnCommand(E(),40469) r.MIDI_SetNote(t,1,false) return 1'
        )
        r.rounds(3)
        quantized = s.lua("return NOTES()")
        for name in ("RIGHT", "RIGHT", "LEFT", "LEFT"):
            s.lua(
                f'r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_NUDGE_{name}_MIDI")) return 1'
            )
            r.rounds(3)
        T.check(
            "a quantized note nudged over another one and back",
            s.lua("return NOTES()") == quantized and quantized.startswith("0-"),
            (quantized, s.lua("return NOTES()")),
        )

        # a controller with a bent curve is two events in the text of the notes, but one for MIDI_SetEvt
        s.lua(
            't=r.GetActiveTake(FIND("b")) r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) r.MIDI_InsertCC(t,false,false,0,0xB0,0,1,55) r.MIDI_InsertCC(t,false,false,120,0xB0,0,1,95) r.MIDI_SetCCShape(t,0,5,.4,false) for i,n in ipairs{{250,400},{700,990}} do r.MIDI_InsertNote(t,true,false,n[1],n[2],0,60+2*i,90,true) end r.MIDI_Sort(t) r.MIDIEditor_OnCommand(E(),40469) r.MIDI_SetNote(t,1,false) return 1'
        )
        r.rounds(3)
        s.lua(
            'r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_NUDGE_RIGHT_MIDI")) return 1'
        )
        r.rounds(3)
        controllers = s.lua(
            'local o={} for i=0,select(3,r.MIDI_CountEvts(t))-1 do local _,_,_,at,_,_,_,v=r.MIDI_GetCC(t,i) o[#o+1]=string.format("%d:%d",at,v) end return table.concat(o," ")'
        )
        T.check(
            "a quantized note nudged behind a bent controller: only the note moves",
            s.lua("return NOTES()") == "480-630 720-1010" and controllers == "0:55 120:95",
            (s.lua("return NOTES()"), controllers),
        )

        # legato moves only the ends
        s.lua(
            'r.MIDI_SetAllEvts(t,string.pack("i4Bs4",3840,0,"\\xB0\\x7B\\x00")) for i=0,2 do r.MIDI_InsertNote(t,true,false,i*240,i*240+100,0,60+i,90,true) end r.MIDI_Sort(t) r.MIDIEditor_OnCommand(E(),40765) return 1'
        )
        r.rounds(3)
        legato = s.lua("return NOTES()")
        s.lua(
            'r.MIDIEditor_OnCommand(E(),r.NamedCommandLookup("_RSREAPERTINO_MIDI_FIRST_MIDI")) r.MIDI_SelectAll(t,true) r.MIDIEditor_OnCommand(E(),40402) return 1'
        )
        r.rounds(3)
        T.check(
            "FIRST after legato: and back at their old length",
            legato.startswith("0-240 240-480")
            and s.lua("return NOTES()") == "0-100 240-340 480-580",
            (legato, s.lua("return NOTES()")),
        )


def follow(T):
    """the piano roll shows the region that the arrow keys pick, also after a click on an empty place"""
    with installed(1, size=(1920, 1080)) as r:
        s = Stage(r)
        state = lambda: s.lua('return SELECTED().."|"..ACTIVE()')
        # playhead: where the arrow keys begin when nothing is selected
        for what, key, playhead, want in (
            ("Right", "right", 4.5, "c"),
            ("Left", "left", 1, "a"),
            ("Shift+Right, which adds a region", "shift+right", 4.5, "c"),
            ("Shift+Left, which adds a region", "shift+left", 1, "a"),
        ):
            s.click(3)
            T.until(f"{what}: b is clicked and shown", lambda: state() == "b|b", state)
            s.click(20)
            T.until("... an empty place is clicked", lambda: state() == "|b", state)
            s.lua(f"r.SetEditCurPos({playhead},false,false)")
            history = s.lua("return HISTORY()")
            s.k.press(key)
            T.until(
                f"... the key: {want} is selected and shown",
                lambda: state() == f"{want}|{want}",
                state,
            )
            T.check("... no undo step", s.lua("return HISTORY()") == history)
        for command, want in (("SELECT_INSIDE", "c"), ("SELECT_LAST", "c"), ("SELECT_FIRST", "a")):
            s.click(3)
            s.click(20)
            s.lua("r.GetSet_LoopTimeRange2(0,true,true,4.5,5.5,false) return 1")
            s.lua(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{command}"),0)')
            T.until(f"{command}: selected and shown", lambda: state() == f"{want}|{want}", state)
        # one after the other, without an empty moment
        s.k.press("right")
        T.until("Right again: the next one", lambda: state() == "b|b", state)

        # The region of the piano roll lies on a track that is hidden now: it stays unselected
        s.lua(
            'local item=r.CreateNewMIDIItemInProj(T(1),0,2) r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(item),"P_NAME","hidden",true) return 1'
        )
        for what, start, want in (
            ("Right", lambda: s.k.press("right"), "c"),
            (
                "Select First",
                lambda: s.lua(
                    'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_SELECT_FIRST"),0)'
                ),
                "a",
            ),
        ):
            s.lua(
                f'r.SetMediaTrackInfo_Value(T(1),"B_SHOWINTCP",1) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(FIND("hidden"),true) r.Main_OnCommand({OPEN},0) return 1'
            )
            T.until("the piano roll is on track 2", lambda: state() == "hidden|hidden", state)
            s.click(20)
            s.lua(
                'r.SetMediaTrackInfo_Value(T(1),"B_SHOWINTCP",0) r.TrackList_AdjustWindows(false) r.SetEditCurPos(4.5,false,false) return 1'
            )
            r.rounds(6)
            T.check("... and hidden", state() == "|hidden", state())
            start()
            T.until(f"{what}: only {want}", lambda: state() == f"{want}|{want}", state)


# the List Editors at the right side of the screen: the first region there, and from one to the next
ROW_X, FIRST_ROW, ROW_HEIGHT = 1720, 280, 20


def others(T):
    """the same for everything else of ours that selects a region when none was selected"""
    with installed(1, size=(1920, 1080), ini={"toolbars_inspector": 0}) as r:
        s = Stage(r)
        state = lambda: s.lua('return SELECTED().."|"..ACTIVE()')

        def nothing_selected():
            s.click(3)
            T.until("the piano roll is on b", lambda: state() == "b|b", state)
            s.click(20)
            T.until("... and nothing is selected", lambda: state() == "|b", state)

        run = lambda name: s.lua(
            f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{name}"),0)'
        )
        s.lua('r.SetMediaItemInfo_Value(FIND("c"),"B_MUTE",1)')
        nothing_selected()
        history = s.lua("return HISTORY()")
        run("SELECT_MUTED")
        T.until("Select Muted Regions: shown", lambda: state() == "c|c", state)
        T.check("... no undo step", s.lua("return HISTORY()") == history)
        s.lua('r.SetMediaItemInfo_Value(FIND("c"),"B_MUTE",0)')
        nothing_selected()
        run("SELECT_MUTED")
        s.r.rounds(6)
        T.check("no region is muted: nothing changes", state() == "|b", state())

        # two regions over each other, away from the one in the piano roll
        s.lua('REGION("d",8) REGION("e",9) r.UpdateArrange()')
        nothing_selected()
        run("SELECT_OVERLAPPED")
        T.until(
            "Select Overlapped Regions: one is shown", lambda: state() in ("d e|d", "d e|e"), state
        )
        # REAPER closes the piano roll when its region is deleted
        nothing_selected()
        s.lua('for _,n in ipairs{"d","e"} do r.DeleteTrackMediaItem(T(0),FIND(n)) end')

        s.lua(
            'if r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LISTS"))~=1 then r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LISTS"),0) end r.SetExtState("ReaPertinoLive","ListsPage","event",false)'
        )
        wait(
            lambda: (
                s.lua('return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LISTS"))')
                == "1"
            )
        )
        for row, want in ((2, "c"), (0, "a")):
            nothing_selected()
            r.rounds(12)  # the list shows the regions again
            history = s.lua("return HISTORY()")
            s.k.click(ROW_X, FIRST_ROW + ROW_HEIGHT * row)
            T.until(
                f"a click on {want} in the List Editors: shown",
                lambda: state() == f"{want}|{want}",
                state,
            )
            T.check("... no undo step", s.lua("return HISTORY()") == history)


PARTS = {
    f.__name__: f for f in (undo, soon, same, transpose, nudge, quick, unquantize, follow, others)
}


def main():
    names = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    T = Report("piano keys " + " ".join(names))
    for name in names:
        PARTS[name](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
