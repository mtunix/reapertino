#!/usr/bin/env python3
"""Presses real keys with the real key map on the demo project and checks what happened.  test_behaviour.py [main|midi|docked|dark13|wheel|safety|details|piano|area|flow|record|harm|logic|session] [-v]"""

from common import *
import re, subprocess
from test_scripts import KIT

KIT += r"""function ts(i) return r.GetToggleCommandState(i) end function its(t) local o={} for i=1,r.CountTrackMediaItems(T(t)) do o[#o+1]=string.format("%.4g+%.4g",P(I(t,i)),L(I(t,i))) end return table.concat(o," ") end
function view() return r.GetSet_ArrangeView2(0,false,0,0,0,0) end function tcp() return tv(1,"I_TCPH") end
function trk() local o={} for i=1,r.CountTracks(0) do if tv(i,"I_SELECTED")>0 then o[#o+1]=i end end return table.concat(o," ") end
function nn(i) local _,s,m,a,b,c,p,v=r.MIDI_GetNote(mt(),i) return a.." "..b.." "..p.." "..v end function ncount() local _,n=r.MIDI_CountEvts(mt()) return n end
"""
# (keys, preparation, expression, expected value). The expression is polled until it has the value.
MAIN = [
    ("space", "", "r.GetPlayState()", 1),
    ("", "", "cur()==8", True),
    ("space", "", "r.GetPlayState()", 0),
    ("kp:enter", "", "r.GetPlayState()", 1),
    ("kp:0", "", "r.GetPlayState()", 0),
    ("shift+space", "", "r.GetPlayState()", 1),
    ("space", "", "r.GetPlayState()", 0),
    ("enter", "", "cur()", 0),
    ("period", "", "cur()", 2),
    ("comma", "", "cur()", 0),
    ("alt+enter", "", "cur()", 28),
    ("kp:1", "", "cur()", 8),
    ("c", "", "r.GetSetRepeat(-1)", 0),
    ("c", "", "r.GetSetRepeat(-1)", 1),
    ("u", "", "select(1,loc())", 14),
    ("cmd+u", "", "select(2,loc())", 20),
    ("shift+cmd+period", "", "select(1,loc())", 20),
    ("k", "X=ts(40364)", "ts(40364)==1-X", True),
    ("k", "", "ts(40364)==X", True),
    ("x", "", "ts(40078)", 1),
    ("x", "", "ts(40078)", 0),
    ("down", "", "trk()", "4"),
    ("shift+down", "", "trk()", "4 5"),
    ("up", "", "trk()", "4"),
    ("up", "", "trk()", "3"),
    ("m", "", 'tv(3,"B_MUTE")', 1),
    ("m", "", 'tv(3,"B_MUTE")', 0),
    ("s", "", 'tv(3,"I_SOLO")>0', True),
    ("alt+s", "", "solos()", ""),
    ("alt+s", "", "solos()", "3"),
    ("s", "", "solos()", ""),
    ("ctrl+alt+r", "", 'tv(3,"I_RECARM")', 1),
    ("ctrl+i", 'r.SetMediaTrackInfo_Value(T(3),"I_RECMON",0)', 'tv(3,"I_RECMON")', 1),
    ("right", "sel(I(3,1))", "seltxt()", "3:14.0"),
    ("left", "", "seltxt()", "3:6.0"),
    ("shift+right", "", "seltxt()", "3:6.0 3:14.0"),
    ("cmd+t", "sel(I(3,2)) r.SetEditCurPos(16,false,false)", "its(3)", "6+6 14+2 16+4 22+6"),
    ("cmd+z", "", "its(3)", "6+6 14+6 22+6"),
    ("cmd+j", "sel(I(3,1),I(3,2))", "r.CountTrackMediaItems(T(3))", 2),
    ("cmd+z", "", "r.CountTrackMediaItems(T(3))", 3),
    ("l", "sel(I(3,1))", "its(3)", "6+8 14+6 22+6"),
    ("l", "", "its(3)", "6+6 14+6 22+6"),
    ("ctrl+m", "", 'r.GetMediaItemInfo_Value(I(3,1),"B_MUTE")', 1),
    ("ctrl+m", "", 'r.GetMediaItemInfo_Value(I(3,1),"B_MUTE")', 0),
    ("alt+right", "", "P(I(3,1))>6", True),
    ("alt+left", "", "P(I(3,1))", 6),
    ("semicolon", "r.SetEditCurPos(1,false,false)", "P(I(3,1))", 1),
    ("cmd+r", "", "its(3)", "1+6 7+6 14+6 22+6"),
    ("backspace", "sel(I(3,2))", "its(3)", "1+6 14+6 22+6"),
    ("delete", "sel(I(3,1))", "its(3)", "14+6 22+6"),
    ("cmd+a", "", "r.CountSelectedMediaItems(0)==r.CountMediaItems(0)", True),
    ("shift+d", "", "r.CountSelectedMediaItems(0)", 0),
    ("cmd+d", "tsel(3) N=r.CountTracks(0)", "r.CountTracks(0)-N", 1),
    (
        "escape",
        'r.GetSetMediaTrackInfo_String(T(1),"P_RAZOREDITS",\'3.0 5.0 ""\',true)',
        'select(2,r.GetSetMediaTrackInfo_String(T(1),"P_RAZOREDITS","",false))',
        "",
    ),
    ("", "", "select(2,loc())>0", True),
    ("a", "tsel(5)", 'env(5,"Volume")~=nil and vis(env(5,"Volume"))', "1"),
    ("a", "", 'env(5,"Volume") and vis(env(5,"Volume")) or "0"', "0"),
    ("cmd+right", "Z=r.GetHZoomLevel()", "r.GetHZoomLevel()>Z", True),
    ("cmd+left", "", "math.abs(r.GetHZoomLevel()-Z)<Z*.05", True),
    ("cmd+down", "Z=tcp()", "tcp()>Z", True),
    ("cmd+up", "", "tcp()<=Z+4", True),
    ("ctrl+alt+shift+cmd+1", "", 'select(2,r.GetProjExtState(0,"ReaPertino","zoom1"))~=""', True),
    ("alt+up", "sel(I(3,1))", 'r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,1)),"D_PITCH")', 1),
    ("shift+cmd+d", "tsel(8,9) N=r.CountTracks(0)", "r.CountTracks(0)-N", 1),
    ("shift+cmd+u", "", "r.CountTracks(0)-N", 0),
    ("alt+quote", "r.SetEditCurPos(5.1,false,false)", "select(2,r.CountProjectMarkers(0))", 2),
    ("ctrl+kp:1", 'r.AddProjectMarker2(0,false,12,0,"",11,0)', "cur()", 12),
    ("backquote", "X=ts(40036)", "ts(40036)~=X", True),
    ("kp:slash", "X=ts(41186)", "ts(41186)~=X", True),
    ("ctrl+alt+cmd+p", "", "ts(40076)", 1),
    ("ctrl+alt+cmd+p", "", "ts(40076)", 0),
    ("cmd+g", "X=ts(1157)", "ts(1157)==1-X", True),
    ("ctrl+h", "tsel(2)", 'tv(2,"B_SHOWINTCP")', 0),
    ("d", "", 'ts(r.NamedCommandLookup("_RSREAPERTINO_LISTS"))', 1),
    ("d", "", 'ts(r.NamedCommandLookup("_RSREAPERTINO_LISTS"))', 0),
    ("p", "sel(I(1,1))", "r.MIDIEditor_GetActive()~=nil", True),
]
MIDI = [
    ("right", "msel(0)", "nsel()", "1"),
    ("shift+right", "", "nsel()", "1 2"),
    (
        "cmd+bracketright",
        "msel(1) r.SetEditCurPos(14.6,false,false)",
        "nn(1)",
        "900.0 1152.0 56 56",
    ),
    ("cmd+bracketleft", "r.SetEditCurPos(14.5,false,false)", "nn(1)", "960.0 1152.0 56 56"),
    ("cmd+t", "r.SetEditCurPos(14.55,false,false)", "ncount()", 13),
    ("cmd+j", "msel(1,2)", "ncount()", 12),
    ("ctrl+m", "msel(1)", "select(3,r.MIDI_GetNote(mt(),1))", True),
    ("ctrl+m", "", "select(3,r.MIDI_GetNote(mt(),1))", False),
    (
        "alt+d",
        "r.MIDI_InsertNote(mt(),true,false,960,1152,0,56,56,false) msel(1,2)",
        "ncount()",
        12,
    ),
    ("semicolon", "msel(1) r.SetEditCurPos(14.6,false,false)", "nn(1)", "1152.0 1344.0 56 56"),
    ("alt+up", "msel(3) N={r.MIDI_GetNote(mt(),3)}", "select(7,r.MIDI_GetNote(mt(),3))-N[7]", 1),
    ("alt+shift+down", "", "select(7,r.MIDI_GetNote(mt(),3))-N[7]", -11),
    ("equal", "", "select(8,r.MIDI_GetNote(mt(),3))-N[8]", 1),
    ("shift+equal", "", "select(8,r.MIDI_GetNote(mt(),3))-N[8]", 11),
    ("minus", "", "select(8,r.MIDI_GetNote(mt(),3))-N[8]", 10),
    ("q", "", "select(4,r.MIDI_GetNote(mt(),3))%60", 0),
    ("cmd+a", "", "#nsel()>20", True),
    ("shift+d", "", "nsel()", ""),
    ("delete", "msel(11)", "ncount()", 11),
    ("backspace", "msel(10)", "ncount()", 10),
    ("cmd+z", "", "ncount()", 11),
    ("space", "", "r.GetPlayState()", 1),
    ("space", "", "r.GetPlayState()", 0),
    ("c", "X=r.GetSetRepeat(-1)", "r.GetSetRepeat(-1)~=X", True),
    ("c", "", "r.GetSetRepeat(-1)==X", True),
    ("k", "X=ts(40364)", "ts(40364)~=X", True),
    ("m", "tsel(3)", 'tv(3,"B_MUTE")', 1),
    ("down", "", "trk()", "4"),
    ("up", "", "trk()", "3"),
    ("alt+s", 'r.SetMediaTrackInfo_Value(T(3),"I_SOLO",1)', "solos()", ""),
    ("ctrl+i", 'r.SetMediaTrackInfo_Value(T(3),"I_RECMON",0)', 'tv(3,"I_RECMON")', 1),
    ("ctrl+alt+r", 'X=tv(3,"I_RECARM")', 'tv(3,"I_RECARM")~=X', True),
    ("enter", "", "cur()", 0),
    ("kp:1", "", "cur()", 8),
    ("u", "msel(1)", 'table.concat({loc()}," ")', "14.0 16.0"),
    ("cmd+u", "msel(1)", "math.abs(select(1,loc())-(14+1152/960*.5))<.001", True),
    ("p", "", "r.MIDIEditor_GetActive()", None),
]
DARK = [
    ("b", "", 'r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))', 1),
    ("b", "", 'r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"))', 0),
    ("ctrl+alt+l", "sel(I(3,1))", "its(3)", "6+8 14+6 22+6"),
    ("i", "", 'r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"))', 1),
    ("i", "", 'r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"))', 0),
    ("m", "", 'tv(3,"B_MUTE")', 1),
]


def run(rep, name, verbose):
    rows = {"main": MAIN, "midi": MIDI, "docked": MIDI, "dark13": DARK}[name]
    with lab(
        {"main": 0, "midi": 1, "docked": 2, "dark13": 3}[name],
        files=files("dark13" if name == "dark13" else "classic"),
        ini={"undomaxmem": 256},
        sws=name == "dark13",
    ) as r:
        r.scene(mixer=False)
        k = Keys(r.d, r)
        k.numlock()
        L = lambda c: r.lua(KIT + c, timeout=8)
        focus = "focus:REAPER v7"
        if name in ("midi", "docked"):
            L(
                "r.Main_OnCommand(40153,0) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40042) r.GetSetProjectGrid(0,true,1/16,0,0)"
            )
            focus = "focus:MIDI take"
            wait(lambda: "MIDI take" in r.windows())
            if name == "docked":
                L("r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40018)")
                wait(lambda: "MIDI take" not in r.windows(), 5)
                focus = "focus:REAPER v7"
                rep.check("the editor is docked", "MIDI take" not in r.windows(), r.windows())

        # the click lands in the docked piano roll
        refocus = lambda: k.click(900, 900) if name == "docked" else r.xkey(focus)
        refocus()
        for row in rows:
            ch, prep, ex, want = row[:4]
            text = (
                "nil"
                if want is None
                else str(want).lower()
                if isinstance(want, bool)
                else f"{want}.0"
                if isinstance(want, int)
                else want
            )
            if prep:
                L(prep)
            get = lambda: L(
                f'local v={ex} if type(v)=="number" then v=string.format("%.6g",v) if not v:find("%.") then v=v..".0" end end return tostring(v)'
            )
            before = get()
            if ch:
                k.press(ch)
            ok = wait(lambda: get() == text, 6, 0.1)
            # nothing happened at all: the machine may be busy, once more
            if not ok and get() == before:
                if verbose:
                    print("  again", ch, before)
                refocus()
                time.sleep(0.5)
                if ch:
                    k.press(ch)
                ok = wait(lambda: get() == text, 8, 0.1)
            rep.check(f"{ch} ({ex})", ok, f"got {get()}, expected {text}" if not ok else "")


NOTES = '(function() local o={} local _,n=r.MIDI_CountEvts(mt()) for i=0,n-1 do local _,s,m,a,b,c,p=r.MIDI_GetNote(mt(),i) o[#o+1]=(s and "*" or "")..math.floor(a).."-"..math.floor(b) end return table.concat(o," ") end)()'
ALL = 'table.concat({r.CountTracks(0),r.CountMediaItems(0)}," ")'
RZ = 'r.GetSetMediaTrackInfo_String(T(3),"P_RAZOREDITS",\'15.0 17.0 ""\',true) '
UNLINK = "if ts(40621)==1 then r.Main_OnCommand(40621,0) end r.GetSet_LoopTimeRange(true,false,1,2,false) "
TS = 'table.concat({r.GetSet_LoopTimeRange(false,false,0,0,false)}," ")'
EMPTY = "for i=5,7 do while I(i,1) do r.DeleteTrackMediaItem(T(i),I(i,1)) end end "
LOCK = 'r.SetMediaItemInfo_Value(I(3,2),"C_LOCK",1) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.1) '
GROUP = 'r.SetMediaItemInfo_Value(I(3,2),"I_GROUPID",7) r.SetMediaItemInfo_Value(I(5,2),"I_GROUPID",7) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",14.1) '
TWO = 'local it=I(12,1) sel(it) local tk=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(tk,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/tone.wav")) '
TEMPO = "r.SetTempoTimeSigMarker(0,-1,8,-1,-1,100,4,4,false) r.UpdateTimeline() "
SAME = object()  # nothing may change
# (what, preparation, clicked track header or 0, keys, expression, expected value or SAME). Every
# case starts from the saved project.
SAFETY = [
    ("Delete on a stack header whose subtracks hold regions", "sel()", 4, "delete", ALL, SAME),
    ("Backspace on it", "sel()", 4, "backspace", ALL, SAME),
    (
        "Delete on a closed stack",
        'sel() r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2)',
        4,
        "delete",
        ALL,
        SAME,
    ),
    ("Delete on an empty stack", EMPTY + "sel()", 4, "delete", "r.CountTracks(0)", 8),
    ("Ctrl+Backspace deletes the stack", "sel()", 4, "cmd+backspace", "r.CountTracks(0)", 8),
    ("Ctrl+Delete too", "sel()", 4, "cmd+delete", "r.CountTracks(0)", 8),
    (
        "Cut after a header click takes the region",
        "",
        5,
        "right cmd+x",
        'table.concat({r.CountTracks(0),r.CountTrackMediaItems(T(3))}," ")',
        "12 2",
    ),
    ("Cut with a header clicked and nothing selected", "sel()", 5, "cmd+x", ALL, SAME),
    (
        "Copy after a header click, paste on the next track",
        "",
        5,
        "right cmd+c down cmd+v",
        'table.concat({r.CountTracks(0),r.CountTrackMediaItems(T(5)),r.CountTrackMediaItems(T(6))}," ")',
        "12 3 4",
    ),
    (
        "Copy the marquee after a header click",
        RZ,
        5,
        "cmd+c cmd+v",
        'table.concat({r.CountTracks(0),r.CountTrackMediaItems(T(5))}," ")',
        "12 5",
    ),
    (
        "Cut the marquee after a header click",
        RZ,
        5,
        "cmd+x",
        'table.concat({r.CountTracks(0),r.CountTrackMediaItems(T(5)),r.CountTrackMediaItems(T(3))}," ")',
        "12 3 4",
    ),
    (
        "Delete the marquee after a header click",
        RZ,
        5,
        "delete",
        'table.concat({r.CountTracks(0),r.CountTrackMediaItems(T(5)),r.CountTrackMediaItems(T(3))}," ")',
        "12 3 4",
    ),
    ("Delete Take on a region with one take", "", 0, "alt+shift+backspace", ALL, SAME),
    (
        "Delete Take on a region with two takes",
        TWO,
        0,
        "alt+shift+backspace",
        'table.concat({r.CountTakes(I(12,1)),r.CountTrackMediaItems(T(12))}," ")',
        "1 1",
    ),
    (
        "Delete after an envelope had the focus",
        'tsel(3) r.Main_OnCommand(40406,0) local e=env(3,"Volume") r.InsertEnvelopePoint(e,10,1,0,1,true) r.SetCursorContext(2,e)',
        0,
        "right delete",
        'table.concat({r.CountTrackMediaItems(T(3)),r.CountEnvelopePoints(env(3,"Volume"))}," ")',
        "2 2",
    ),
    (
        "Delete after Select All with an envelope focus",
        'r.Main_OnCommand(40406,0) r.SetCursorContext(2,env(3,"Volume"))',
        0,
        "cmd+a delete",
        "r.CountMediaItems(0)",
        0,
    ),
    (
        "hide selects the next visible track",
        "tsel(3)",
        0,
        "ctrl+alt+h",
        'trk().." "..tv(3,"B_SHOWINTCP")',
        "4 0.0",
    ),
    (
        "Ctrl+Backspace after hiding leaves the hidden track",
        "tsel(2)",
        0,
        "ctrl+alt+h cmd+backspace",
        'table.concat({r.CountTracks(0),select(2,r.GetTrackName(T(2))),select(2,r.GetTrackName(T(3)))}," ")',
        "11 Massive 808 Bass Drum Stack",
    ),
    ("hiding the last track selects the one above", "tsel(12)", 0, "ctrl+alt+h", "trk()", "11"),
    ("split without a selection", "sel() r.SetEditCurPos(16,false,false)", 0, "cmd+t", ALL, SAME),
    (
        "split selected regions only",
        "r.SetEditCurPos(16,false,false)",
        0,
        "cmd+t",
        "r.CountMediaItems(0)",
        32,
    ),
    (
        "record without a track",
        'tsel() for i=1,12 do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end',
        0,
        "r",
        "r.GetPlayState()",
        SAME,
    ),
    (
        "record arms the selected track",
        'for i=1,12 do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end',
        0,
        "r",
        'table.concat({r.GetPlayState(),math.floor(tv(3,"I_RECARM"))}," ")',
        "5 1",
    ),
    (
        "record leaves armed tracks alone",
        "",
        0,
        "r",
        'table.concat({r.GetPlayState(),math.floor(tv(3,"I_RECARM")),math.floor(tv(12,"I_RECARM"))}," ")',
        "5 0 1",
    ),
]
SAFETY += [
    (
        f"locked region: {k}",
        LOCK + x,
        0,
        k,
        'its(3).."/"..r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,2)),"D_PLAYRATE")',
        SAME,
    )
    for k, x in (
        ("q", ""),
        ("alt+bracketleft", ""),
        ("alt+bracketright", ""),
        ("shift+backslash", ""),
        ("alt+cmd+b", 'r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",5.3)'),
        ("l", ""),
    )
]
DETAILS = [
    (
        "repeat keeps playhead and view",
        "r.GetSet_ArrangeView2(0,true,0,0,2,20)",
        0,
        "cmd+r",
        'string.format("%s %.3f %.1f %.1f",its(3),cur(),r.GetSet_ArrangeView2(0,false,0,0,0,0))',
        "6+6 14+6 20+6 22+6 4.000 2.0 20.0",
    ),
    (
        "rewind goes on while playing",
        "r.GetSetRepeat(0) r.SetEditCurPos(21,false,false) r.CSurf_OnPlayRateChange(.25) r.Main_OnCommand(1007,0)",
        0,
        "comma comma comma comma",
        "(r.GetPlayPosition()>12.5 and r.GetPlayPosition()<16)",
        True,
    ),
    ("rewind stopped", "r.SetEditCurPos(21,false,false)", 0, "comma comma comma", "cur()", 16),
    (
        "loop, split, loop the left half",
        "sel(I(3,1)) r.SetEditCurPos(11,false,false)",
        0,
        "l cmd+t",
        "its(3)",
        "6+5 11+3 14+6 22+6",
    ),
    (
        "... the left half",
        'sel(I(3,1)) run"LOOP_REGION" r.SetEditCurPos(9,false,false) run"SPLIT" sel(I(3,1)) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",11)',
        0,
        "l",
        "its(3)",
        "6+5 11+5 14+6 22+6",
    ),
    (
        "... and back",
        'sel(I(3,1)) run"LOOP_REGION" r.SetEditCurPos(9,false,false) run"SPLIT" sel(I(3,1)) r.SetMediaItemInfo_Value(I(3,2),"D_POSITION",11)',
        0,
        "l l",
        "its(3)",
        "6+3 11+5 14+6 22+6",
    ),
    (
        "loop gives back the loop setting",
        'r.SetMediaItemInfo_Value(I(3,2),"B_LOOPSRC",0)',
        0,
        "l l",
        'r.GetMediaItemInfo_Value(I(3,2),"B_LOOPSRC").." "..its(3)',
        "0.0 6+6 14+6 22+6",
    ),
    (
        "grouped regions: shuffle",
        GROUP,
        0,
        "alt+bracketleft",
        'its(3).."/"..its(5)',
        "6+6 12+6 22+6/2+6 7.9+6 18+6",
    ),
    (
        "grouped regions: trim to the next",
        GROUP,
        0,
        "shift+backslash",
        'its(3).."/"..its(5)',
        "6+6 14.1+7.9 22+6/2+6 10+7.9 18+6",
    ),
    (
        "grouped regions: stretch to the bar",
        'r.SetMediaItemInfo_Value(I(3,2),"D_LENGTH",5.3) r.SetMediaItemInfo_Value(I(5,2),"D_LENGTH",5.3) r.SetMediaItemInfo_Value(I(3,2),"I_GROUPID",7) r.SetMediaItemInfo_Value(I(5,2),"I_GROUPID",7)',
        0,
        "alt+cmd+b",
        'its(3).."/"..its(5)',
        "6+6 14+6 22+6/2+6 10+6 18+6",
    ),
    (
        "grouped regions: loop",
        GROUP,
        0,
        "l",
        'its(3).."/"..its(5)',
        "6+6 14.1+7.9 22+6/2+6 10+8 18+6",
    ),
    ("grouped regions: delete", GROUP, 0, "delete", 'its(3).."/"..its(5)', "6+6 22+6/2+6 18+6"),
    (
        "grouping switched off: delete",
        GROUP + "if ts(1156)==1 then r.Main_OnCommand(1156,0) OFF=1 end",
        0,
        "delete",
        'its(3).."/"..its(5)',
        "6+6 22+6/2+6 10+6 18+6",
    ),
    (
        "double the cycle over a tempo change",
        TEMPO + "setloc(4,8)",
        0,
        "alt+shift+cmd+period",
        'string.format("%.3f %.3f",loc())',
        "4.000 12.800",
    ),
    (
        "move the cycle right",
        "",
        0,
        "shift+cmd+period",
        'string.format("%.3f %.3f",loc())',
        "16.000 24.000",
    ),
    (
        "move the cycle left",
        "",
        0,
        "shift+cmd+comma",
        'string.format("%.3f %.3f",loc())',
        "0.000 8.000",
    ),
    (
        "... not over the start",
        "setloc(4,12)",
        0,
        "shift+cmd+comma",
        'string.format("%.3f %.3f",loc())',
        SAME,
    ),
    (
        "track zoom makes no undo step",
        'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) r.Undo_EndBlock("base",-1)',
        0,
        "KEY:Toggle Individual Track Zoom",
        'undo().." "..(tv(3,"I_TCPH")>120 and "high" or "low")',
        "base high",
    ),
    (
        "closing a stack makes no undo step",
        'tsel(4) r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) r.Undo_EndBlock("base",-1)',
        0,
        "KEY:Close Track Stack",
        'undo().." "..tv(4,"I_FOLDERCOMPACT")',
        "base 2.0",
    ),
    (
        "opening it neither",
        'tsel(4) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) r.Undo_EndBlock("base",-1)',
        0,
        "KEY:Open Track Stack",
        'undo().." "..tv(4,"I_FOLDERCOMPACT")',
        "base 0.0",
    ),
    (
        "zoom makes no undo step",
        'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) r.Undo_EndBlock("base",-1)',
        0,
        "z",
        'undo().." "..(view()>10 and "in" or "out")',
        "base in",
    ),
    (
        "zoom to the cycle, not linked",
        UNLINK
        + 'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(9),"D_PAN",.3) r.Undo_EndBlock("base",-1)',
        0,
        "KEY:Zoom to Fit Locators, Store Navigation Snapshot",
        'undo().." "..(' + TS + ').." "..(view()>5 and view()<9 and "in" or "out")',
        "base 1.0 2.0 in",
    ),
    (
        "split at locators, not linked",
        UNLINK + "setloc(16,18)",
        0,
        "KEY:Split Regions/Events at Locators or Marquee Selection",
        'its(3).."/"..(' + TS + ")",
        "6+6 14+2 16+2 18+2 22+6/1.0 2.0",
    ),
    (
        "crop to locators, not linked",
        UNLINK + "setloc(16,18)",
        0,
        "KEY:Crop Regions/Cells outside Locators/Playable Range or Marquee Selection",
        "its(3)",
        "6+6 16+2 22+6",
    ),
    (
        "select inside locators, not linked",
        UNLINK + "sel() setloc(13,21)",
        0,
        "KEY:Select All Inside Locators",
        '(seltxt():find("3:14.0")~=nil and seltxt():find("1:2.0")==nil)',
        True,
    ),
    (
        "stretch to locators, not linked",
        UNLINK + "setloc(12,20)",
        0,
        "KEY:Time Stretch Region Length to Locators",
        'its(3).."/"..(' + TS + ")",
        "6+6 12+8 22+6/1.0 2.0",
    ),
    (
        "cut the section, not linked",
        UNLINK + "setloc(12,14)",
        0,
        "KEY:Cut Section Between Locators (Global)",
        "its(3)",
        "6+6 12+6 20+6",
    ),
    (
        "cut the section keeps the locators",
        "setloc(12,14)",
        0,
        "KEY:Cut Section Between Locators (Global)",
        'its(3)..string.format(" %.0f %.0f",loc())',
        "6+6 12+6 20+6 12 14",
    ),
    (
        "insert silence, not linked",
        UNLINK + "setloc(12,14)",
        0,
        "KEY:Insert Silence Between Locators (Global)",
        "its(3)",
        "6+6 16+6 24+6",
    ),
]
MIDI_SAFETY = [
    (
        "piano roll: Ctrl+R repeats behind the notes",
        "msel(1,2)",
        0,
        "cmd+r",
        "table.concat({select(2,"
        + NOTES
        + ':gsub("%*","")),'
        + NOTES
        + ':match("%*2820%-3420")or"",'
        + NOTES
        + ':match("%*3720%-4320")or""}," ")',
        "2 *2820-3420 *3720-4320",
    ),
    (
        "piano roll: a single short note repeats by the grid",
        "r.MIDI_SetNote(mt(),0,nil,nil,0,230,nil,nil,nil,false) msel(0)",
        0,
        "cmd+r cmd+r",
        NOTES + ":sub(1,25)",
        "0-230 240-470 *480-710 90",
    ),
    ("piano roll: Ctrl+R without notes", "msel()", 0, "cmd+r", NOTES, SAME),
    (
        "piano roll: ; moves the notes together",
        "msel(1,2) r.SetEditCurPos(15,false,false)",
        0,
        "semicolon",
        NOTES + ':gsub("[^*]%f[%d]%d+%-%d+","")',
        "0-600 *1920-2520 *2820-3420",
    ),
    ("piano roll: ; with the playhead before the region", "msel(1,2)", 0, "semicolon", NOTES, SAME),
    (
        "piano roll: keys of the arrange window leave the regions alone",
        "msel(1)",
        0,
        "j ctrl+x alt+shift+backspace cmd+backspace cmd+delete l shift+backslash alt+bracketleft",
        ALL + '.." "..its(3).." "..tostring(r.ValidatePtr(I(3,2),"MediaItem*"))',
        SAME,
    ),
    ("piano roll: M still mutes the track", "", 0, "m", 'tv(3,"B_MUTE")', 1),
    ("piano roll: X still opens the mixer", "", 0, "x", "ts(40078)", 1),
    ("piano roll: ... and closes it", "", 0, "x", "ts(40078)", 0),
    ("piano roll: Space plays", "", 0, "space", "r.GetPlayState()", 1),
]


def cases(rep, name, verbose):
    """single keys that must not do harm, and the finer points: each on a fresh project"""
    rows = B.load("mapping.tsv")
    chord = lambda f: next(
        x["chord"]
        for x in rows
        if x["logic_function"] == f
        and "classic" in B.KEY_MAPS_OF[x["variant"]]
        and x["section"] == "main"
    )
    with lab(
        {"safety": 0, "details": 1, "piano": 2}[name],
        files=files("classic"),
        ini={"undomaxmem": 256},
    ) as r:
        r.scene(mixer=False)
        k = Keys(r.d, r)
        k.numlock()
        r.lua('reaper.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/demo.rpp",0)')
        L = lambda c: r.lua(KIT + c, timeout=8)
        get = lambda ex: L(
            f'local v={ex} if type(v)=="number" then v=string.format("%.6g",v) if not v:find("%.") then v=v..".0" end end return tostring(v)'
        )

        def one(what, prep, head, keys, ex, want, midi):
            L(
                'if r.GetPlayState()~=0 then r.Main_OnCommand(40667,0) end local e=r.MIDIEditor_GetActive() if e then r.MIDIEditor_OnCommand(e,2) end if ts(1156)==0 then r.Main_OnCommand(1156,0) end if ts(40621)==0 then r.Main_OnCommand(40621,0) end r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp") r.GetSet_ArrangeView2(0,true,0,0,0,26)'
            )
            if midi:
                L('run"PIANO_ROLL_OPEN" r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40042)')
                wait(lambda: "MIDI take" in r.windows())
                L("r.GetSetProjectGrid(0,true,1/16,0,0)")
            if prep:
                L(prep + " r.UpdateArrange()")
            if midi:
                r.xkey("focus:MIDI take")
            elif head:
                k.click(290, 344 + (head - 3) * 94)
            else:
                r.xkey("focus:REAPER v7")
            a = get(ex)
            K = [chord(x[4:]) for x in [keys]] if keys.startswith("KEY:") else keys.split()
            for x in K:
                k.press(x)
                get("1")
                time.sleep(0.12)
            if want is SAME:
                time.sleep(0.5)
                b = get(ex)
                ok = a == b
                text = a
            else:
                text = (
                    str(want).lower()
                    if isinstance(want, bool)
                    else f"{want}.0"
                    if isinstance(want, int)
                    else want
                )
                ok = wait(lambda: get(ex) == text, 5, 0.1)
                b = get(ex)
            w = r.windows()
            ok = ok and not any(x in w for x in ("Confirm", "Query", "rror", "Warning"))
            return ok, f"before {a}, now {b}, expected {text}; windows {w}"

        # all keys that belong to the arrange window, one after the other
        if name == "piano":
            state = lambda: (
                L('r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/now.rpp",8) return undo()')
                + open(r.dir + "/now.rpp", errors="replace").read()
            )
            L(
                'run"PIANO_ROLL_OPEN" r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40042) msel(1,2)'
            )
            wait(lambda: "MIDI take" in r.windows())
            r.xkey("focus:MIDI take")
            km = B.keymap("classic")
            off = [c for c, (x, _) in km[B.MIDI].items() if x == B.script_id("nothing", B.MIDI)]
            a = state()
            for c in off:
                k.press(c, 0.03)
                L("return 1")
            time.sleep(0.5)
            b = state()
            d = [
                x
                for x in zip(a.split("\n"), b.split("\n"))
                if x[0] != x[1] and not re.match(r".*(<REAPER_PROJECT|CFGEDIT|PEAK)", x[0])
            ]
            rep.check(
                f"{len(off)} keys of the arrange window change nothing from the piano roll",
                len(off) > 50 and not d and "MIDI take" in r.windows(),
                d[:4],
            )
        for c in {"safety": SAFETY, "details": DETAILS, "piano": MIDI_SAFETY}[name]:
            m = c in MIDI_SAFETY
            ok, info = one(*c, m)
            # the key may have been lost on a busy machine; "nothing happens" counts at once
            if not ok and c[5] is not SAME:
                ok, info = one(*c, m)
            rep.check(c[0], ok, info)
            if verbose:
                print("  ", c[0], ok, flush=True)


def wheel(rep):
    """mouse wheel in the arrange window and the piano roll"""
    with lab(4, files=files("classic")) as r:
        r.scene(mixer=False)
        k = Keys(r.d, r)
        L = lambda c: r.lua(KIT + c, timeout=8)
        L(
            "r.Main_OnCommand(40111,0) r.Main_OnCommand(40111,0) r.adjustZoom(120,1,true,-1) r.GetSet_ArrangeView2(0,true,0,0,6,18)"
        )
        g = lambda: [
            float(x)
            for x in L(
                'local a=view() return a.." "..r.GetHZoomLevel().." "..tcp().." "..tv(1,"I_TCPY")'
            ).split()
        ]
        k.move(900, 600)
        time.sleep(0.3)

        def turn(mods, button, n=3):
            for m in mods:
                k.raw(MOD[m], 1)
            # REAPER looks at the key when it handles the wheel: not before it is down, not after it
            # is up
            k.seen()
            for i in range(n):
                k.button(button, 1)
                k.button(button, 0)
                time.sleep(0.05)
            k.seen()
            for m in reversed(mods):
                k.raw(MOD[m], 0)
            time.sleep(0.6)

        # time position, horizontal zoom, track height, vertical position
        def expect(what, mods, button, i, sign):
            a = g()
            turn(mods, button)
            b = g()
            moved = [j for j in range(4) if abs(b[j] - a[j]) > 1e-3 * max(1, abs(a[j]))]
            rep.check(
                what,
                i in moved
                and (b[i] - a[i]) * sign > 0
                and (i > 1 or not (set(moved) & {2, 3}))
                and (i < 2 or not (set(moved) & {0, 1})),
                f"{a} -> {b}",
            )

        expect("wheel down scrolls down", [], 5, 3, -1)
        expect("wheel up scrolls up", [], 4, 3, 1)
        expect("Shift+wheel down scrolls right", ["shift"], 5, 0, 1)
        expect("Shift+wheel up scrolls left", ["shift"], 4, 0, -1)
        expect("Alt+wheel up makes tracks higher", ["alt"], 4, 2, 1)
        expect("Alt+wheel down makes tracks lower", ["alt"], 5, 2, -1)
        expect("Ctrl+wheel up zooms in", ["cmd"], 4, 1, 1)
        expect("Ctrl+wheel down zooms out", ["cmd"], 5, 1, -1)
        L("r.Main_OnCommand(40153,0) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40042)")
        wait(lambda: "MIDI take" in r.windows())
        k.move(600, 200)
        time.sleep(0.5)
        g = lambda: [
            float(x)
            for x in L(
                'local _,c=r.GetItemStateChunk(I(3,2),"",false) return c:match("CFGEDITVIEW (%S+ %S+ %S+ %S+)")'
            ).split()
        ]

        # left edge, horizontal zoom, top note, vertical zoom
        def expect(what, mods, button, i, sign):
            a = g()
            turn(mods, button)
            b = g()
            rep.check("piano roll: " + what, (b[i] - a[i]) * sign > 0, f"{a} -> {b}")

        expect("Shift+wheel down scrolls right", ["shift"], 5, 0, 1)
        expect("Shift+wheel up scrolls left", ["shift"], 4, 0, -1)
        expect("Ctrl+wheel up zooms in", ["cmd"], 4, 1, 1)
        expect("Ctrl+wheel down zooms out", ["cmd"], 5, 1, -1)
        expect("Alt+wheel up zooms in vertically", ["alt"], 4, 3, 1)
        expect("Alt+wheel down zooms out vertically", ["alt"], 5, 3, -1)
        expect("wheel down", [], 5, 2, 1)
        expect("wheel up", [], 4, 2, -1)


def area(rep):
    """the piano roll and the mixer share the bottom of the window"""
    with installed(4, ini={"dockheight": 398}) as r:
        r.scene()
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        see = lambda: r.lua(
            'local e,m=reaper.MIDIEditor_GetActive(),reaper.BR_Win32_GetMixerHwnd() local v=function(h) return h and reaper.BR_Win32_IsWindowVisible(h) and "1" or "0" end return v(e)..v(m)..(e and " open" or "")'
        )

        def step(what, do, want):
            do()
            rep.check(what, wait(lambda: see() == want, 5, 0.1), f"{see()}, expected {want}")

        rep.check("the mixer is open at first", see() == "01", see())
        step("P shows the piano roll instead of the mixer", lambda: k.press("p"), "10 open")
        rep.check("it is docked", "MIDI take" not in r.windows(), r.windows())
        step("X brings the mixer back", lambda: k.press("x"), "01 open")
        step("P brings the open piano roll to the front", lambda: k.press("p"), "10 open")
        step("P closes it", lambda: k.press("p"), "01")
        step("X closes the mixer", lambda: k.press("x"), "00")
        x, y = 1400, 288
        step("double click on a region opens the piano roll", lambda: double(k, x, y), "10 open")
        n = r.lua("return reaper.CountMediaItems(0)")
        k.click(900, 850)
        k.press("cmd+a")
        k.press("delete")
        time.sleep(0.4)
        rep.check(
            "Delete in the piano roll takes the notes, not the region",
            r.lua("return reaper.CountMediaItems(0)") == n
            and r.lua(
                "return select(2,reaper.MIDI_CountEvts(reaper.MIDIEditor_GetTake(reaper.MIDIEditor_GetActive())))"
            )
            == "0",
        )
        k.press("cmd+z")
        rep.check(
            "undo brings them back",
            wait(
                lambda: (
                    r.lua(
                        "return select(2,reaper.MIDI_CountEvts(reaper.MIDIEditor_GetTake(reaper.MIDIEditor_GetActive())))"
                    )
                    != "0"
                ),
                4,
            ),
        )
        # the keys stay with the piano roll: after a click in the control bar, and when the mixer in
        # front of it goes away
        n = r.lua("return reaper.CountMediaItems(0)")
        evts = "return select(2,reaper.MIDI_CountEvts(reaper.MIDIEditor_GetTake(reaper.MIDIEditor_GetActive())))"

        def delete_all(what):
            k.press("cmd+a")
            k.press("delete")
            time.sleep(0.4)
            rep.check(
                what + ": Delete takes the notes, not the region",
                r.lua("return reaper.CountMediaItems(0)") == n and r.lua(evts) == "0",
            )
            k.press("cmd+z")
            rep.check(what + ": undo", wait(lambda: r.lua(evts) != "0", 4))

        k.click(900, 850)
        k.click(677, 42)
        rep.check(
            "Play works by mouse", wait(lambda: r.lua("return reaper.GetPlayState()") == "1", 4)
        )
        k.click(642, 42)
        time.sleep(0.5)
        delete_all("after Play and Stop")
        step("X: mixer in front", lambda: k.press("x"), "01 open")
        step("X: piano roll again", lambda: k.press("x"), "10 open")
        time.sleep(0.3)
        delete_all("after X, X")
        c = r.lua("return reaper.GetCursorPosition()")
        k.press("right")
        k.press("right")
        time.sleep(0.3)
        rep.check(
            "Right in the piano roll leaves the playhead alone",
            r.lua("return reaper.GetCursorPosition()") == c,
        )
        k.press("cmd+a")
        k.press("cmd+c")
        k.press("cmd+v")
        time.sleep(0.3)
        rep.check("Paste in the piano roll too", r.lua("return reaper.GetCursorPosition()") == c)
        k.press("cmd+z")
        step("E closes it too", lambda: k.press("e"), "00")


def flow(rep):
    """what a Logic user does in the first hour, with real mouse and keys: every step once changed the wrong thing"""
    with installed(5, ini={"dockheight": 398}) as r:
        r.close_about()
        r.scene()
        time.sleep(0.5)
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = lambda c: r.lua(KIT + c)
        p = k.press

        def T(what, expr, want, t=5):
            rep.check(
                what,
                wait(lambda: L("return " + expr) == want, t, 0.15),
                f"{L('return ' + expr)}, expected {want}",
            )

        armed = '(function() local o={} for i=1,r.CountTracks(0) do if tv(i,"I_RECARM")>0 then o[#o+1]=i end end return table.concat(o," ") end)()'
        name = lambda i: f"select(2,r.GetTrackName(T({i})))"
        L(
            'for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end r.GetSetRepeat(0)'
        )
        k.click(500, 276)
        p("r")
        T("R records on the selected track", armed, "3")
        time.sleep(0.6)
        p("space")
        k.click(500, 188)
        p("r")
        T("... and then on the one selected next", armed, "1")
        time.sleep(0.6)
        p("space")
        time.sleep(0.4)
        k.click(500, 276)
        p("cmd+d")
        time.sleep(0.5)
        p("shift+enter")
        time.sleep(0.5)
        [p(x) for x in "new"]
        p("enter")
        T(
            "Rename after duplicating takes the duplicate",
            name(3) + '..","..' + name(4),
            "Chill Vocal Sequences,new",
        )
        p("cmd+backspace")
        T("Delete Track selects the neighbour", 'r.CountTracks(0).." "..trk()', "12 4")
        p("shift+cmd+d")
        T("a new stack has a name and is selected", 'trk().." "..' + name(4), "4 Stack 1")
        T("... and monitors nothing", 'tv(4,"I_RECMON")', "0.0")
        p("cmd+z")
        time.sleep(0.4)
        L('r.SetExtState("ReaPertinoLive","Tip",tostring(r.time_precise()),false)')
        T(
            "the helper takes a hint away after three seconds",
            'r.GetExtState("ReaPertinoLive","Tip")',
            "",
            8,
        )
        T(
            "no mouse text under the track list",
            'select(2,r.get_config_var_string("help"))',
            "65536",
        )
        L(
            "while r.CountTrackMediaItems(T(5))>1 do local x=I(5,1) if P(x)==10 then x=I(5,2) end r.DeleteTrackMediaItem(T(5),x) end r.UpdateArrange()"
        )
        k.click(500, 364)
        k.click(1200, 376)
        p("delete")
        p("delete")
        T(
            "Delete twice: only the region goes",
            'r.CountTracks(0).." "..r.CountTrackMediaItems(T(5))',
            "12 0",
        )

        def menu(x, y, n):
            # Paste at the top is not grey there while nothing is copied, so one more line to pass
            n += VERSION < 7061
            k.move(x, y)
            time.sleep(0.3)
            k.button(3, 1)
            time.sleep(0.05)
            k.button(3, 0)
            wait(lambda: "'menu'" in r.windows(), 4, 0.1)
            time.sleep(0.5)
            [p("down") for _ in range(n)]
            p("enter")
            time.sleep(0.5)

        L("r.SetEditCurPos(2,false,false)")
        menu(1230, 332, 3)
        T(
            "Create Empty MIDI Region: at the click",
            'its(4).." sel "..seltxt().." cur "..cur()',
            "10+2 sel 4:10.0 cur 2.0",
        )
        mk = '(function() local o={} for i=0,r.CountProjectMarkers(0)-1 do local _,g,p,_,n=r.EnumProjectMarkers2(0,i) if not g then o[#o+1]=n.."@"..p end end return table.concat(o," ") end)()'
        L(
            'for i=9,1,-1 do r.DeleteProjectMarker(0,i,false) end r.AddProjectMarker2(0,false,26,0,"Bridge",-1,0) r.SetEditCurPos(27,false,false)'
        )
        menu(618 + edges(r)[1], 157, 10)
        T("Create Marker: at the click", mk, "@12.0 Bridge@26.0")
        menu(1700, 157, 13)
        T("Delete Marker: the one of the click, not the one at the playhead", mk, "Bridge@26.0")
        k.click(1400, 288)
        p("cmd+c")
        L("r.SetEditCurPos(40,false,false)")
        p("cmd+v")
        T("Paste: the playhead stays", 'its(3).." "..cur()', "6+6 14+6 22+6 40+6 40.0")
        p("cmd+z")
        k.click(1180, 288)
        p("alt+right")
        T("nudge", "its(3)", "6.5+6 14+6 22+6")
        k.click(1300, 508)
        k.click(1400, 288)
        p("right")
        p("cmd+a")
        p("shift+d")
        p("cmd+z")
        T("one Undo is enough after selecting things", "its(3)", "6+6 14+6 22+6")
        razor = 'select(2,r.GetSetMediaTrackInfo_String(T(8),"P_RAZOREDITS","",false))'
        n = L("return its(8)")
        k.drag(1090, 500, 1250, 515, ("cmd",))
        a = L("return " + razor)
        k.drag(1120, 505, 1200, 515, ("cmd",))
        b = L("return " + razor)
        rep.check(
            "a marquee inside a marquee is a new one, the regions stay",
            a != "" and b != "" and a != b and L("return its(8)") == n,
            (a, b),
        )
        p("space")
        T("Space plays from the marquee", "cur()", str(float(b.split()[0])) if b else "?")
        p("space")
        time.sleep(0.3)
        p("escape")
        L("r.GetSetRepeat(0) r.GetSet_LoopTimeRange2(0,true,true,0,0,false)")
        time.sleep(0.3)
        k.drag(1460, 157, 1550, 157)
        T("a drag in the ruler switches the cycle on", "r.GetSetRepeat(-1)", "1")
        L("r.GetSetRepeat(0) r.SetEditCurPos(r.GetProjectLength(0)+4,false,false)")
        p("space")
        time.sleep(0.6)
        T("Space plays behind the last region", "r.GetPlayState()", "1")
        p("space")
        k.click(500, 188)
        p("a")
        wait(lambda: L('return env(1,"Volume")~=nil') == "true", 5)
        time.sleep(0.5)
        at = 'r.CountEnvelopePoints(env(1,"Volume"))'
        n = int(L("return " + at))
        top = float(
            L(
                'return tcp()+r.GetEnvelopeInfo_Value(env(1,"Volume"),"I_TCPY")-r.GetEnvelopeInfo_Value(env(1,"Volume"),"I_TCPY")'
            )
        )
        for y in range(int(170 + top), int(170 + top) + 80, 2):
            k.move(1400, y)
            time.sleep(0.04)
            if L("return select(3,r.BR_GetMouseCursorContext())") == "env_segment":
                double(k, 1400, y)
                break
        T("double click on an automation line makes a point", at, str(n + 1))


def record(rep):
    """a take must not end because another track gets selected, and R records on the tracks that are selected then"""
    with installed(6, ini={"dockheight": 398}) as r:
        r.close_about()
        r.scene()
        time.sleep(0.5)
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = lambda c: r.lua(KIT + c)
        p = k.press

        def T(what, expr, want, t=5):
            rep.check(
                what,
                wait(lambda: L("return " + expr) == want, t, 0.15),
                f"{L('return ' + expr)}, expected {want}",
            )

        name = lambda i: f"select(2,r.GetTrackName(T({i})))"
        # record the output of the tracks, the lab has no input
        L(
            'for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) r.SetMediaTrackInfo_Value(T(i),"I_RECMODE",1) end r.GetSetRepeat(0) r.SetEditCurPos(100,false,false)'
        )
        armed = '(function() local o={} for i=1,r.CountTracks(0) do if tv(i,"I_RECARM")>0 then o[#o+1]=i..(tv(i,"B_AUTO_RECARM")>0 and "a" or "") end end return table.concat(o," ") end)()'
        last = lambda i: (
            f'(function() local n=r.CountTrackMediaItems(T({i})) if n==0 then return "none" end local x=r.GetTrackMediaItem(T({i}),n-1) if P(x)<99 then return "none" end return r.GetMediaItemInfo_Value(x,"D_LENGTH")>=(r.GetCursorPosition()-P(x))-.2 and "whole" or "cut "..r.GetMediaItemInfo_Value(x,"D_LENGTH") end)()'
        )
        k.click(500, 276)
        p("r")
        time.sleep(1.2)
        k.click(500, 364)
        time.sleep(1.2)
        p("space")
        time.sleep(0.5)
        T("another track selected while recording: the take is whole", last(3), "whole")
        T("... nothing on the other", last(5), "none")
        T("still armed: the first", armed, "3")
        p("r")
        T("the next recording goes to the selected one", armed, "5")
        time.sleep(0.8)
        p("space")
        time.sleep(0.4)
        k.click(500, 276)
        k.click(500, 364, ("cmd",))
        p("r")
        T("two selected: both", armed, "3 5")
        time.sleep(0.6)
        p("space")
        time.sleep(0.4)
        L('r.SetMediaTrackInfo_Value(T(7),"I_RECARM",1)')
        k.click(500, 188)
        p("r")
        T("one armed by hand: only this one", armed, "7")
        time.sleep(0.6)
        p("space")
        time.sleep(0.4)
        L('r.SetMediaTrackInfo_Value(T(7),"I_RECARM",0)')
        k.click(500, 188)
        p("alt+cmd+s")
        time.sleep(1)
        L(
            'r.SetMediaTrackInfo_Value(r.GetSelectedTrack(0,0),"I_RECMODE",1) r.SetEditCurPos(140,false,false)'
        )
        n = int(L("return trk()"))
        T("instrument track: armed by itself", armed, f"{n}a")
        p("r")
        time.sleep(1.2)
        k.click(500, 276)
        time.sleep(1.2)
        T("while recording it stays armed", armed, f"{n}")
        p("space")
        time.sleep(0.6)
        T("its take is whole", last(n), "whole")
        T(
            "after it the automatic is back",
            f'tv({n},"I_RECARM").." "..tv({n},"B_AUTO_RECARM")',
            "0.0 1.0",
        )
        p("m")
        time.sleep(0.4)
        p("cmd+z")
        time.sleep(0.6)
        T("... also after an Undo", f'tv({n},"B_AUTO_RECARM")', "1.0")
        T("Undo keeps the take", last(n), "whole")
        L("r.SetOnlyTrackSelected(T(1))")
        time.sleep(0.3)
        L(f"r.SetOnlyTrackSelected(T({n}))")
        T("selecting arms it again", armed, f"{n}a")


def harm(rep):
    """places and tracks that a command must not take: menu entries picked with the mouse, held keys, tracks that nobody sees"""
    with installed(7, ini={"dockheight": 398}) as r:
        r.close_about()
        r.scene()
        time.sleep(0.5)
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = lambda c: r.lua(KIT + c)
        p = k.press

        def T(what, expr, want, t=5):
            rep.check(
                what,
                wait(lambda: L("return " + expr) == want, t, 0.15),
                f"{L('return ' + expr)}, expected {want}",
            )

        name = lambda i: f"select(2,r.GetTrackName(T({i})))"

        # opens the menu there and clicks the entry dy pixels below, with the pointer moving over
        # the arrange window as by hand. dx: where there is no room at the right the menu opens to
        # the left
        def pick(x, y, dy, dx=64):
            k.move(x, y)
            time.sleep(0.3)
            k.button(3, 1)
            time.sleep(0.05)
            k.button(3, 0)
            wait(lambda: "'menu'" in r.windows(), 4, 0.1)
            time.sleep(0.5)
            for i in range(1, 9):
                k.move(x + dx * i // 8, y + dy * i // 8)
                time.sleep(0.04)
            time.sleep(0.2)
            k.click(x + dx, y + dy)
            time.sleep(0.5)

        n0 = lambda: L('return r.CountTracks(0).." "..r.CountMediaItems(0)')
        mk = '(function() local o={} for i=0,r.CountProjectMarkers(0)-1 do local _,g,p,_,n=r.EnumProjectMarkers2(0,i) if not g then o[#o+1]=n.."@"..p end end return table.concat(o," ") end)()'
        L("for i=9,1,-1 do r.DeleteProjectMarker(0,i,false) end r.SetEditCurPos(27,false,false)")
        pick(1230, 332, 79)
        T("Create Empty MIDI Region, picked with the mouse", "its(4)", "10+2")
        L(
            'r.SetExtState("ReaPertinoLive","Mouse","1230 332",false) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_REGION_HERE"),0)'
        )
        T("... not on top of a region", "its(4)", "10+2")
        pick(618 + edges(r)[1], 157, 228)
        T("Create Marker, picked with the mouse", mk, "@12.0")
        L(
            'for i=9,1,-1 do r.DeleteProjectMarker(0,i,false) end r.AddProjectMarker2(0,false,8,0,"A",1,0) r.AddProjectMarker2(0,false,20,0,"B",1,0)'
        )
        pick(1700, 157, 285, -64)
        T("Delete Marker: two with the same number", mk, "A@8.0")
        k.click(500, 276)
        k.press("cmd+backspace", 1.2)
        T("Ctrl+Backspace held: one track", "r.CountTracks(0)", "11")
        p("cmd+z")
        T("... one undo step", "r.CountTracks(0)", "12")

        def bar():
            f = r.dir + "/bar.png"
            r.shot(f, crop="220x34+0+67")
            return subprocess.run(["magick", f, "-depth", "8", "rgb:-"], capture_output=True).stdout

        k.move(900, 400)
        time.sleep(0.3)
        was = bar()
        k.click(100, 84)
        wait(lambda: "'menu'" in r.windows(), 4, 0.1)
        time.sleep(0.3)
        k.move(600, 300)
        p("escape")
        rep.check(
            "a menu of the row above the tracks closed with the pointer elsewhere: the button goes dark again",
            wait(lambda: bar() == was, 4, 0.2),
        )
        L(
            'r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40406,0) local e=env(1,"Volume") while r.CountAutomationItems(e)>0 do break end r.InsertAutomationItem(e,-1,8,10) r.TrackList_AdjustWindows(false) r.UpdateArrange()'
        )
        time.sleep(0.6)
        cnt = '(function() local e=env(1,"Volume") return r.CountEnvelopePointsEx(e,0).." "..r.CountEnvelopePointsEx(e,-1) end)()'
        c = L("return " + cnt).split()
        got = False
        ty = (
            float(
                L(
                    'return r.GetMediaTrackInfo_Value(T(1),"I_TCPY")+r.GetEnvelopeInfo_Value(env(1,"Volume"),"I_TCPY")'
                )
            )
            + 170
        )
        for y in range(int(ty), int(ty) + 90, 2):
            k.move(1400, y)
            time.sleep(0.04)
            if L("return select(3,r.BR_GetMouseCursorContext())") == "env_segment":
                got = True
                double(k, 1400, y)
                break
        T(
            "double click on the line of an automation item: the point goes into the item",
            cnt,
            f"{int(c[0]) + 1} {c[1]}",
        )
        rep.check("... there was a line", got)
        p("cmd+z")
        L("r.Main_OnCommand(40406,0)")
        time.sleep(0.3)
        # not sooner than 0.8 s after the undo: until then the command counts a start for the held key
        time.sleep(1.5)
        k.click(500, 276)
        p("cmd+backspace", seen=False)
        time.sleep(0.2)
        p("cmd+backspace")
        T(
            "pressed twice: the track and then its neighbour, a stack of four",
            "r.CountTracks(0)",
            "7",
        )
        p("cmd+z")
        p("cmd+z")
        T("back", "r.CountTracks(0)", "12")
        L('r.SetMediaTrackInfo_Value(T(4),"B_SHOWINTCP",0) r.TrackList_AdjustWindows(false)')
        time.sleep(0.3)
        k.click(500, 276)
        p("cmd+backspace")
        T("Delete Track beside a hidden one", "r.CountTracks(0)", "11")
        T(
            "the neighbour is one that you see",
            "(function() local t=r.GetSelectedTrack(0,0) return r.IsTrackVisible(t,false) end)()",
            "true",
        )
        p("cmd+z")
        T("... and back", "r.CountTracks(0)", "12")
        L('r.SetMediaTrackInfo_Value(T(4),"B_SHOWINTCP",1) r.TrackList_AdjustWindows(false)')
        L(
            'r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) for i=12,8,-1 do r.DeleteTrack(T(i)) end r.InsertTrackAtIndex(7,false) r.SetOnlyTrackSelected(T(8)) r.TrackList_AdjustWindows(false)'
        )
        time.sleep(0.4)
        r.xkey("focus:REAPER v7")
        p("cmd+backspace")
        T("below a closed stack: the stack, not the track hidden in it", "trk()", "4")
        L('r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",0)')
        L("r.GetSetRepeat(0) r.GetSet_LoopTimeRange2(0,true,true,8,16,false)")
        time.sleep(0.6)
        k.move(1450, 157)
        time.sleep(0.1)
        p("shift+cmd+.")
        time.sleep(0.6)
        T(
            "locators moved by a key while the mouse is over the ruler: the cycle stays off",
            "r.GetSetRepeat(-1)",
            "0",
        )
        k.drag(1460, 157, 1550, 157)
        T("... a drag switches it on", "r.GetSetRepeat(-1)", "1")
        L("r.GetSetRepeat(0)")
        L(
            'r.SelectAllMediaItems(0,false) local x=I(3,1) r.SetMediaItemSelected(x,true) r.Undo_BeginBlock() r.SetMediaItemInfo_Value(x,"C_LOCK",1) r.Undo_EndBlock("lock",-1) r.Undo_BeginBlock() r.SetMediaItemInfo_Value(x,"D_POSITION",7) r.Undo_EndBlock("base",-1) r.Undo_DoUndo2(0) x=I(3,1) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(x,true) r.SetCursorContext(1,nil)'
        )
        a = n0()
        p("delete")
        time.sleep(0.5)
        rep.check(
            "Delete on a locked region: no step, Redo stays",
            L('return tostring(r.Undo_CanRedo2(0)).. " "..tostring(r.Undo_CanUndo2(0))')
            == "base lock"
            and n0() == a,
            L('return tostring(r.Undo_CanRedo2(0)).." "..tostring(r.Undo_CanUndo2(0))'),
        )
        L('r.SetMediaItemInfo_Value(I(3,1),"C_LOCK",0)')
        y = int(
            float(
                L(
                    'return r.GetMediaTrackInfo_Value(T(r.CountTracks(0)),"I_TCPY")+r.GetMediaTrackInfo_Value(T(r.CountTracks(0)),"I_TCPH")'
                )
            )
        )
        double(k, 560, 170 + y + 40)
        last = "T(r.CountTracks(0))"
        T(
            "double click below the tracks: a track with a name",
            f"select(2,r.GetTrackName({last}))",
            "Audio 1",
        )
        time.sleep(0.4)
        p("m")
        time.sleep(0.4)
        p("cmd+z")
        T(
            "... and Undo of the next step keeps name and colour",
            f'select(2,r.GetSetMediaTrackInfo_String({last},"P_NAME","",false)).." "..tostring(r.GetTrackColor({last})~=0).." "..tostring(r.GetMediaTrackInfo_Value({last},"B_MUTE")==0)',
            "Audio 1 true true",
        )
        # an older track without name and colour is nobody's new track
        L(
            'for i=1,2 do r.InsertTrackAtIndex(0,false) r.SetMediaTrackInfo_Value(T(1),"I_RECMON",1) end r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        time.sleep(0.5)
        L("r.Main_OnCommand(40001,0)")
        time.sleep(0.6)
        L("r.SetOnlyTrackSelected(T(1))")
        time.sleep(0.6)
        T(
            "... another track without a name, selected after that, is left alone",
            'select(2,r.GetSetMediaTrackInfo_String(T(1),"P_NAME","",false)).."|"..tostring(r.GetTrackColor(T(1))).."|"..r.GetMediaTrackInfo_Value(T(1),"I_RECMON").."|"..r.Undo_CanUndo2(0)',
            "|0|1.0|Add new track",
        )


def logic(rep):
    """Logic's keys for the marquee, tools, focus, names, and its clicks and drags with modifiers. With real keys and mouse, REAPER in the state after the installation"""
    with installed(4, ini={"dockheight": 398}) as r:
        r.close_about()
        r.scene()
        time.sleep(0.5)
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = lambda c: r.lua(KIT + c)
        p = k.press

        def T(what, expr, want, t=5):
            rep.check(
                what,
                wait(lambda: L("return " + expr) == want, t, 0.15),
                f"{L('return ' + expr)}, expected {want}",
            )

        L(
            'for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end r.GetSet_ArrangeView2(0,true,0,0,0,26) r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/demo.rpp",0)'
        )

        def new(c=""):
            L(
                'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp") r.SetCursorContext(1,nil) '
                + c
            )
            time.sleep(0.3)

        new()
        _, A, top = edges(r)
        zoom = float(L("return r.GetHZoomLevel()"))
        X = lambda t: int(A + 2 + t * zoom)
        Y = lambda t: top + 25 + (t - 1) * 44

        def twice(x, y, *mods):
            k.move(x, y)
            time.sleep(0.2)
            [k.raw(MOD[m], 1) for m in mods]
            k.seen()
            for _ in range(2):
                k.button(1, 1)
                time.sleep(0.04)
                k.button(1, 0)
                time.sleep(0.05)
            k.seen()
            [k.raw(MOD[m], 0) for m in mods]
            time.sleep(0.3)

        # marquee and keys
        new("sel(I(3,2)) rz({3,8,10},{5,8,10})")
        u = L("return undo()")
        p("alt+up")
        T("Alt+Up: the marquee starts one track higher", "rs()", "2:8+10 3:8+10 5:8+10")
        p("alt+down")
        p("alt+down")
        T("Alt+Down: lower", "rs()", "5:8+10")
        p("alt+down")
        T("... its last track stays", "rs()", "5:8+10")
        p("alt+shift+down")
        T("Alt+Shift+Down: its end one track lower", "rs()", "5:8+10 6:8+10")
        p("alt+shift+up")
        T("Alt+Shift+Up: back", "rs()", "5:8+10")
        T(
            "the region was not transposed",
            'r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,2)),"D_PITCH")',
            "0.0",
        )
        L("rz{5,11,13}")
        p("left")
        T("Left: its end to the note before", "rs()", "5:11+12.8125")
        p("shift+right")
        T("Shift+Right: its start to the next note", "rs()", "5:11.4062+12.8125")
        L("r.SetEditCurPos(12,false,false)")
        p("cmd+bracketleft")
        T("Ctrl+[: its start to the playhead", "rs()", "5:12+12.8125")
        L("r.SetEditCurPos(14,false,false)")
        p("cmd+bracketright")
        T("Ctrl+]: its end", "rs()", "5:12+14")
        L("r.SetEditCurPos(11,false,false)")
        p("cmd+bracketright")
        T("... not in front of its start", "rs()", "5:12+14")
        T("all that without a step", "undo()", u)
        p("escape")
        T("Esc takes it away", "rs()", "")
        p("alt+up")
        T(
            "without a marquee Alt+Up transposes",
            'r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(3,2)),"D_PITCH")',
            "1.0",
        )
        new(
            'sel(I(3,2)) r.SetMediaTrackInfo_Value(T(4),"I_FOLDERCOMPACT",2) r.TrackList_AdjustWindows(false) rz{8,1,2}'
        )
        p("alt+up")
        T("a closed stack counts as one track", "rs()", "4:1+2 8:1+2")
        new("r.GetSetRepeat(0) r.SetEditCurPos(13.5,false,false)")
        p("space")
        time.sleep(1.2)
        p("cmd+bracketleft")
        T(
            "Ctrl+[ while playing: the place that you hear, the playhead is not moved",
            "P(I(3,2))>14.2 and P(I(3,2))<16 and cur()==13.5 and r.GetPlayState()==1",
            "true",
        )
        p("space")
        # clicks and drags
        new()
        c = X(10)
        k.click(c, top - 6)
        T(
            "click on the cycle strip: cycle off, the playhead stays",
            'r.GetSetRepeat(-1).." "..cur()',
            "0 4.0",
        )
        k.click(c, top - 6)
        T("... and on again", 'r.GetSetRepeat(-1).." "..cur()', "1 4.0")
        k.click(c, top - 23)
        T("click in the ruler: the playhead goes there", 'r.GetSetRepeat(-1).." "..cur()', "1 10.0")
        k.click(X(3), top - 6)
        T("... also beside the cycle", 'r.GetSetRepeat(-1).." "..cur()', "1 3.0")
        k.click(X(8) + 2, top - 44, ("alt",))
        if VERSION >= 7066:
            T(
                "Alt-click on a marker: the playhead goes there, the marker stays",
                'cur().." "..select(2,r.CountProjectMarkers(0))',
                "8.0 1",
            )
        else:
            T(
                "Alt-click on a marker: REAPER before 7.66 takes it away, whatever the mouse settings say",
                'select(2,r.CountProjectMarkers(0)).." "..undo()',
                "0 Remove marker",
            )
            p("cmd+z")
            T("... and Undo brings it back", "select(2,r.CountProjectMarkers(0))", "1")
        new()
        twice(X(15), Y(3), "shift")
        T("Shift-double-click: all regions of the track", "seltxt()", "3:6.0 3:14.0 3:22.0")
        twice(X(13), Y(3), "shift")
        T(
            "Shift-double-click on empty space plays from there",
            "r.GetPlayState()==1 and r.GetPlayPosition()>12.9",
            "true",
        )
        p("space")
        new()
        k.click(X(15), Y(3), ("cmd", "alt"))
        T("Ctrl+Alt-click: marquee over the region", "rs()", "3:14+20")
        T("... and no stretch marker", "r.GetTakeNumStretchMarkers(r.GetActiveTake(I(3,2)))", "0")
        new("rz{3,15,17}")
        k.click(X(16.6), Y(3), ("shift",))
        T("Shift-click: the nearer edge of the marquee", "rs()", "3:15+16.5")
        k.click(X(16), Y(3), ("alt", "shift"))
        T("Alt-Shift-click: the farther one", "rs()", "3:16+16.5")
        new("rz{3,15,17}")
        k.click(X(16), Y(3))
        T("click on a marquee splits at its borders", "its(3)", "6+6 14+1 15+2 17+3 22+6")
        p("cmd+z")
        T("... one step", "its(3)", "6+6 14+6 22+6")
        new()
        k.drag(X(12.5), Y(3) - 15, X(13.5), Y(4), ("alt",))
        T(
            "Alt-drag on empty space zooms",
            "(function() local a,b=view() return a>12 and b<14.2 end)()",
            "true",
        )
        k.click(900, 300, ("alt",))
        T(
            "Alt-click there: back",
            "(function() local a,b=view() return a==0 and b>25 end)()",
            "true",
        )
        new(
            'tsel(1) r.Main_OnCommand(40406,0) local e=env(1,"Volume") r.InsertEnvelopePoint(e,0,1,0,0,false) r.InsertEnvelopePoint(e,12,1,0,0,false) r.InsertEnvelopePoint(e,16,1,0,0,false) r.TrackList_AdjustWindows(false)'
        )
        time.sleep(0.4)
        n = 'r.CountEnvelopePoints(env(1,"Volume"))'
        k.drag(X(12), top + 60, X(14), top + 60, ("alt",))
        T("Alt-drag a point copies it", n, "4")
        twice(X(20), top + 54)
        T("double click beside the line: a new point", n, "5")
        k.drag(X(12), top + 54, X(14), top + 54, ("alt",))
        time.sleep(0.3)
        T("Alt-drag beside the line changes no points", n, "5")
        # tools, focus, names, export
        new()
        k.move(900, 400)
        t = 'ts(42616).." "..ts(42618)'
        p("t")
        wait(lambda: "'menu'" in r.windows(), 4, 0.1)
        p("r")
        T("T R: razor tool", t, "0 1")
        p("t")
        wait(lambda: "'menu'" in r.windows(), 4, 0.1)
        p("t")
        T("T T: pointer", t, "0 0")
        p("alt+pagedown")
        T("Alt+Page Down: the next tool", t, "1 0")
        p("alt+pageup")
        T("Alt+Page Up: back", t, "0 0")
        name = '(function() local o={} for i=1,3 do o[#o+1]=r.GetTakeName(r.GetActiveTake(I(3,i))) end return table.concat(o,"|") end)()'

        def word(s):
            p("cmd+a")
            [p(x) for x in s]
            p("enter")

        L("sel(I(3,1),I(3,2),I(3,3))")
        p("shift+n")
        time.sleep(0.6)
        word("take09")
        T("Shift+N: the number counts up", name, "take09|take10|take11")
        p("shift+t")
        time.sleep(0.6)
        p("escape")
        time.sleep(0.3)
        T("... Esc changes nothing", name, "take09|take10|take11")
        p("cmd+z")
        T("... one step", name, "|".join(["Chill Vocal Sequences"] * 3))
        p("alt+slash")
        time.sleep(0.6)
        word("1")
        T("Alt+/ asks for the number of the marker", "cur()", "8.0")
        src = 'math.floor(r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,false))..(select(2,r.GetSetProjectInfo_String(0,"RENDER_PATTERN","",false)))'
        L(
            'r.GetSetProjectInfo(0,"RENDER_SETTINGS",32,true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","mix",true) tsel(3,5)'
        )
        p("cmd+e")
        rep.check(
            "Ctrl+E opens the render window",
            wait(lambda: "Render to File" in r.windows(), 6),
            r.windows(),
        )
        time.sleep(0.5)
        T("... for the selected tracks", src, "3$track")
        p("escape")
        T("... afterwards the source is your own again", src, "32mix")
        # the search field of the library
        new()
        m = 'r.GetMediaTrackInfo_Value(T(3),"B_MUTE").." "..ts(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")).." "..r.CountMediaItems(0)'
        n = L("return r.CountMediaItems(0)")
        for w in ("opens the library", "again, with the keys in the tracks"):
            k.click(900, 300)
            L("tsel(3)")
            p("cmd+f")
            time.sleep(2)
            [p(x) for x in "mm"]
            p("m")
            p("backspace")
            T("Ctrl+F, " + w + ": the letters go into the search", m, "0.0 1 " + n)
            p("escape")
        k.click(900, 300)
        p("b")
        T("... and the library closes", m, "0.0 0 " + n)
        # piano roll in the dock
        new("sel(I(3,2))")
        p("p")
        wait(lambda: L("return r.MIDIEditor_GetActive()~=nil") == "true", 5)
        time.sleep(0.6)
        k.click(900, 900)
        p("cmd+a")
        T("the keys are in the piano roll", "#nsel()>20", "true")
        items = "r.CountSelectedMediaItems(0)"
        p("tab")
        time.sleep(0.2)
        p("cmd+a")
        T("Tab: now in the tracks", items, "31")
        p("tab")
        time.sleep(0.2)
        L("msel()")
        p("cmd+a")
        T("Tab: back in the piano roll", "#nsel()>20", "true")
        p("cmd+1")
        time.sleep(0.2)
        p("shift+d")
        T("Ctrl+1: the tracks", items, "0")
        p("tab")
        time.sleep(0.2)
        L("msel(8) r.SetEditCurPos(14+900/1920,false,false)")
        p("cmd+c")
        p("shift+cmd+v")
        T(
            "Paste replace in the piano roll",
            'ncount().." "..nsel().." "..tostring(select(7,r.MIDI_GetNote(mt(),1))==select(7,r.MIDI_GetNote(mt(),8)))',
            "12 1 true",
        )
        T("... the playhead stays", "cur()", "14.46875")
        p("cmd+z")
        T(
            "... one step",
            "tostring(select(7,r.MIDI_GetNote(mt(),1))==select(7,r.MIDI_GetNote(mt(),8)))",
            "false",
        )
        L("msel(1)")
        p("shift+end")
        T("Shift+End: the last note", "nsel()", "11")
        p("shift+home")
        T("Shift+Home: the first", "nsel()", "0")
        p("ctrl+alt+b")
        p("alt+right")
        T("Alt+Right nudges by a beat", "select(4,r.MIDI_GetNote(mt(),1))", "960.0")
        p("alt+shift+right")
        T("Alt+Shift+Right: the length", "select(5,r.MIDI_GetNote(mt(),1))", "2520.0")
        p("ctrl+alt+d")

        # drags of a note
        def one():
            L(
                "local tk=mt() for i=ncount()-1,0,-1 do r.MIDI_DeleteNote(tk,i) end r.MIDI_InsertNote(tk,false,false,1920,2880,0,60,90) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40466)"
            )
            time.sleep(0.3)

        def at(x, y):
            k.move(x, y)
            time.sleep(0.05)
            return L(
                'r.BR_GetMouseCursorContext() return select(3,r.BR_GetMouseCursorContext_MIDI()).." "..r.BR_GetMouseCursorContext_Position()'
            ).split(" ")

        one()
        x0, y0, x1, y1 = [
            int(v)
            for v in L(
                'local _,a,b,c,d=r.BR_Win32_GetWindowRect(r.MIDIEditor_GetActive()) return a.." "..b.." "..c.." "..d'
            ).split()
        ]
        cx = (x0 + x1) // 2
        ys = [y for y in range(y0 + 100, y1 - 40, 6) if at(cx, y)[0] == "60"]
        a, b = [float(at(x, ys[0])[1]) for x in (cx, cx + 400)]
        beat = 200 / (b - a)
        nx = int(cx + (15.25 - a) / (b - a) * 400)
        ny = (ys[0] + ys[-1]) // 2
        row = ys[-1] - ys[0] + 6
        now = '(function() local o={} for i=0,ncount()-1 do local _,_,_,a,b,_,p=r.MIDI_GetNote(mt(),i) o[#o+1]=string.format("%.0f:%d",a,p) end return table.concat(o," ") end)()'
        k.drag(nx, ny, int(nx + beat), ny + row * 2 // 3, ("shift",))
        T("Shift-drag a note sideways keeps its pitch", now, "2880:60")
        one()
        k.drag(nx, ny, nx + 12, ny + row, ("shift",))
        T("... up and down its place", now, "1920:59")
        one()
        k.drag(nx, ny, int(nx + beat), ny, ("alt",))
        T("Alt-drag copies it", now, "1920:60 2880:60")
        one()
        c = L("return cur()")
        k.click(nx, ny, ("alt",))
        T(
            "Alt-click selects it, the playhead stays",
            now + '.." "..nsel().." "..cur()',
            "1920:60 0 " + c,
        )
        one()
        k.drag(nx, ny, int(nx + beat * 0.93), ny, ("cmd", "shift"))
        wait(lambda: 2700 < int(L("return " + now).split(":")[0]) < 2875, 5)
        v = int(L("return " + now).split(":")[0])
        rep.check("Ctrl+Shift-drag ignores the grid", 2700 < v < 2875 and v % 240, v)


def session(rep):
    """what a review of whole sessions with mouse and keyboard found: buttons that do something else than their key, panels that keep the keyboard, steps nobody made, levels that jump"""
    with installed(8, ini={"dockheight": 398}) as r:
        r.close_about()
        r.scene()
        time.sleep(0.5)
        k = Keys(r.d, r)
        k.numlock()
        r.xkey("focus:REAPER v7")
        L = lambda c: r.lua(KIT + c)
        p = k.press

        def T(what, expr, want, t=5):
            rep.check(
                what,
                wait(lambda: L("return " + expr) == want, t, 0.15),
                f"{L('return ' + expr)}, expected {want}",
            )

        state = "r.GetPlayState()"
        steps = 'tostring(r.Undo_CanUndo2(0)).."|"..tostring(r.Undo_CanRedo2(0))'
        REW, FWD, STOP, PLAY, REC = 571, 606, 641, 676, 746
        # the buttons of the control bar do what the keys do
        L(
            "r.GetSet_LoopTimeRange2(0,true,true,8,16,false) r.GetSetRepeat(1) r.SetEditCurPos(20,false,false)"
        )
        time.sleep(0.4)
        k.click(PLAY, 42)
        T(
            "Play button with the cycle on and the playhead outside: from the left locator",
            state + '.." "..tostring(cur()==8)',
            "1 true",
        )
        T(
            "... it plays inside the cycle",
            "tostring(r.GetPlayPosition()>8 and r.GetPlayPosition()<16)",
            "true",
        )
        k.click(PLAY, 42)
        T("... pressed again: goes on", state, "1")
        time.sleep(0.5)
        k.click(STOP, 42)
        T(
            "Stop button: the playhead stays where it stopped",
            state + '.." "..tostring(cur()>8.3)',
            "0 true",
        )
        k.click(STOP, 42)
        T("... again: to the left locator", "cur()", "8.0")
        L("r.GetSetRepeat(0)")
        L("r.SetEditCurPos(12,false,false)")
        k.click(REW, 42)
        T("Rewind button: one bar", "cur()", "10.0")
        k.click(FWD, 42)
        k.click(FWD, 42)
        T("Forward button: one bar each", "cur()", "14.0")
        L(
            'for i=1,r.CountTracks(0) do r.SetMediaTrackInfo_Value(T(i),"I_RECARM",0) end r.SetMediaTrackInfo_Value(T(3),"I_RECMODE",2)'
        )
        k.click(500, 276)
        k.click(REC, 42)
        T(
            "Record button with a selected track that is not armed: records it",
            state + '.." "..tv(3,"I_RECARM")',
            "5 1.0",
        )
        time.sleep(0.6)
        k.click(STOP, 42)
        T("... Stop ends it", state, "0")
        time.sleep(0.4)
        # keys that change nothing leave no step and no lost Redo
        L('r.SetMediaTrackInfo_Value(T(3),"I_RECARM",0) sel(I(3,1))')
        r.xkey("focus:REAPER v7")
        k.click(500, 276)
        un = lambda i: L("return " + steps).split("|")[i]
        p("m")
        wait(lambda: "mute" in un(0), 8)
        p("s")
        wait(lambda: "solo" in un(0), 8)
        p("cmd+z")
        wait(lambda: "solo" in un(1), 8)
        was = L("return " + steps)
        rep.check("there is something to redo", not was.endswith("|nil"), was)
        for ch in ("space", "space", "comma", "period", "z", "z", "e", "e", "tab", "tab", "i", "i"):
            t0 = L("return trk()")
            p("down")
            wait(lambda: L("return trk()") != t0, 5, 0.1)
            p(ch)
            time.sleep(0.6)
            v = L("return " + steps)
            rep.check(
                f"select a track, then {ch}: no step, Redo stays", v == was, f"{v}, before {was}"
            )
        L("r.Main_OnCommand(40434,0)")
        n0 = L("return " + steps)
        k.down("shift+cmd+period")
        time.sleep(1)
        k.up()
        time.sleep(0.4)
        rep.check(
            "a held key opens no window",
            not re.search("ontrol|askcontrol", r.windows().replace("Smart Controls", "")),
            r.windows(),
        )
        # a key pressed again while its command still runs: REAPER starts the command anew and does
        # not tell it about the key
        L(
            "r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40913,0) sel(I(3,1)) rz({3,8,10},{4,8,10},{5,8,10},{6,8,10},{7,8,10},{8,8,10},{9,8,10}) r.SetCursorContext(1,nil)"
        )
        r.xkey("focus:REAPER v7")
        pitch = '(function() local o={} local tk=r.GetActiveTake(I(3,1)) for i=0,2 do o[#o+1]=select(7,r.MIDI_GetNote(tk,i)) end return table.concat(o," ").." "..r.GetMediaItemTakeInfo_Value(tk,"D_PITCH") end)()'
        was = L("return " + pitch)
        k.raw("Alt_L", 1)
        [k.raw("Down", d) for _ in range(6) for d in (1, 0)]
        k.raw("Alt_L", 0)
        T(
            "Alt+Down six times without a pause: the marquee gets a track smaller each time",
            "rs()",
            "9:8+10",
        )
        T("... and no region is transposed", pitch, was)
        L("rz()")
        L(
            'r.Undo_BeginBlock() r.SetMediaTrackInfo_Value(T(1),"D_VOL",.2) r.Undo_EndBlock("vol",-1) r.Undo_DoUndo2(0) rz({3,8,10}) r.SetCursorContext(1,nil)'
        )
        r.xkey("focus:REAPER v7")
        p("escape")
        T("Escape clears the marquee", "rs()", "")
        time.sleep(0.4)
        T("... without a step, Redo stays", "tostring(r.Undo_CanRedo2(0))", "vol")
        # marker list and project bay leave the keyboard to the tracks
        for ch, n, t in (
            ("d", 'r.NamedCommandLookup("_RSREAPERTINO_LISTS")', "list editors"),
            ("o", 41157, "project bay"),
        ):
            r.xkey("focus:REAPER v7")
            k.click(900, 640)
            p(ch)
            T(f"{ch.upper()} opens the {t}", f"ts({n})", "1")
            time.sleep(0.6)
            p("space")
            T("... Space plays", state, "1")
            p("space")
            T("... and stops", state, "0")
            p(ch)
            T(f"... {ch.upper()} closes it", f"ts({n})", "0")
        # the library closes with its own key, wherever the keyboard is
        lib = 'ts(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY")).." "..r.GetExtState("ReaPertino","panel_library")'
        for n in range(3):
            k.click(500, 276)
            p("b")
            T("B opens the library", lib, "1 1")
            time.sleep(1.2)
            k.click(1690, 209)
            time.sleep(0.5)
            p("b")
            T("... after a click in its list B closes it", lib, "0 0")
            time.sleep(1.2)
            T("... and it stays closed", lib, "0 0")
        # keys that a panel hands on. A busy machine asks for Ctrl when it is up again: 1 to 26 can
        # only come from Ctrl with a letter, but 8, 9 and 13 are Backspace, Tab and Enter
        SENT = '(function() local U=dofile(reaper.GetResourcePath().."/Scripts/ReaPertino/reapertino_ui.lua") local f,cap,o=reaper.CF_SendActionShortcut,gfx.mouse_cap,{} reaper.CF_SendActionShortcut=function(_,_,k,c) o[#o+1]=k..":"..c return true end for _,x in ipairs{%s} do gfx.mouse_cap=x[2] U.to_reaper(x[1]) end reaper.CF_SendActionShortcut=f gfx.mouse_cap=cap return table.concat(o," ") end)()'
        T(
            "Ctrl+Z, Ctrl+A and Ctrl+Y in a panel, Ctrl still down or up already: the same keys",
            SENT % "{26,4},{26,0},{1,4},{1,0},{25,0}",
            "90:4 90:4 65:4 65:4 89:4",
        )
        T(
            "... Backspace, Tab, Enter and Space stay what they are",
            SENT % "{8,0},{9,0},{13,0},{32,0}",
            "8:0 9:0 13:0 32:0",
        )
        T(
            "... Super with a letter is not Ctrl and Super",
            SENT % "{18,32},{24,32},{8,32},{18,36},{18,40}",
            "82:32 88:32 72:32 82:36 82:40",
        )
        T(
            "... Backspace with Ctrl is not Ctrl+H, Super+I and Super+M are not Tab and Enter",
            SENT % "{8,4},{8,36},{8,44},{8,40},{9,32},{13,32}",
            "8:4 8:36 8:44 72:40 73:32 77:32",
        )
        T(
            "... letters, with Shift, with Ctrl and Shift",
            SENT % "{122,0},{90,8},{26,12}",
            "90:0 90:8 90:12",
        )
        # on a Mac a key with Option arrives as the character that it types, in the layout of the
        # keyboard. 16: Option, 4: Command, 8: Shift, 32: Control
        ON_MAC = """(function()
          local getenv, run, asked = os.getenv, reaper.ExecProcess, 0
          os.getenv = function(n) if n == "REAPERTINO_OS" then return "macOS-arm64" end return getenv(n) end
          local S = dofile(reaper.GetResourcePath() .. "/Scripts/ReaPertino/reapertino_ui_shortcuts.lua")
          os.getenv = getenv
          reaper.ExecProcess = function() asked = asked + 1 return [==[%s]==] end
          local cap, o = gfx.mouse_cap, {}
          for _, x in ipairs{%s} do
            gfx.mouse_cap = x[2]
            local key = type(x[1]) == "number" and x[1] or utf8.codepoint(x[1])
            if key > 255 and key < 0x1000000 and type(x[1]) == "string" then key = key | 0x75000000 end
            o[#o + 1] = ("%%d"):format(S.key_of(key, {cap = 0}))
          end
          gfx.mouse_cap, reaper.ExecProcess = cap, run
          return table.concat(o, " ") .. " asked " .. asked
        end)()"""
        ABC = """0\n{
    AppleCurrentKeyboardLayoutInputSourceID = "com.apple.keylayout.ABC";
}"""
        GERMAN = """0\n{
    AppleEnabledInputSources =     (
                {
            InputSourceKind = "Keyboard Layout";
            "KeyboardLayout ID" = 252;
            "KeyboardLayout Name" = ABC;
        }
    );
    AppleSelectedInputSources =     (
                {
            InputSourceKind = "Keyboard Layout";
            "KeyboardLayout ID" = 3;
            "KeyboardLayout Name" = German;
        }
    );
}"""
        T(
            "a Mac: Option with L, B, Shift+A, Command+A and a comma is the key",
            ON_MAC % (ABC, '{"¬",16},{"∫",16},{"Å",24},{"å",20},{"≤",16}'),
            "332 322 321 257 44 asked 1",
        )
        T(
            "... on a German keyboard L and G, and there Option+Y is that of Y",
            ON_MAC % (GERMAN, '{"@",16},{"©",16},{"¥",16}'),
            "332 327 345 asked 1",
        )
        T(
            "... without settings as on an American one",
            ON_MAC % ("1\n", '{"¬",16}'),
            "332 asked 1",
        )
        T(
            "... what comes without Option stays: @, ö, Return, an arrow, Command+F, F with Option",
            ON_MAC % (GERMAN, '{"@",0},{"ö",0},{13,16},{1818584692,16},{6,4},{326,16}'),
            "64 246 13 1818584692 6 326 asked 0",
        )
        # a machine that needs long to load the files of the panel: it closed and opened again
        slow = r.dir + "/" + SCR_DIR + "/reapertino_sounds.lua"
        text = open(slow).read()
        open(slow, "w").write(
            "local t=reaper.time_precise() while reaper.time_precise()-t<1.6 do end\n" + text
        )
        p("b")
        T("a slow machine: B opens the library", lib, "1 1", 9)
        time.sleep(2)
        k.click(500, 276)
        p("b")
        time.sleep(2.5)
        T("... B closes it, it does not come back", lib, "0 0")
        open(slow, "w").write(text)
        time.sleep(1.2)
        if L("return " + lib) != "0 0":
            p("b")
            time.sleep(1.2)
        p("b")
        T("the next B opens it", lib, "1 1")
        time.sleep(1.2)
        k.click(500, 276)
        p("b")
        T("... and B from the tracks closes it", lib, "0 0")
        time.sleep(0.6)
        # automation
        vol = 'string.format("%.2f",20*math.log(r.GetMediaTrackInfo_Value(T(1),"D_VOL"),10))'
        lv = 'string.format("%.2f",20*math.log(r.ScaleFromEnvelopeMode(r.GetEnvelopeScalingMode(env(1,"Volume")),select(3,r.GetEnvelopePoint(env(1,"Volume"),0))),10))'
        L("tsel(1) r.Main_OnCommand(40913,0) r.SetCursorContext(0,nil)")
        time.sleep(0.5)
        r.xkey("focus:REAPER v7")
        was = L("return " + vol)
        p("a")
        T("A shows the volume line", 'env(1,"Volume")~=nil and vis(env(1,"Volume"))', "1")
        p("ctrl+cmd+backspace")
        time.sleep(0.5)
        T("Delete Visible Automation: the level stays", lv, was)
        L(
            'local e=env(1,"Volume") local m=r.GetEnvelopeScalingMode(e) r.SetEnvelopePoint(e,0,0,r.ScaleToEnvelopeMode(m,.5),0,0,false,false) r.InsertEnvelopePoint(e,8,r.ScaleToEnvelopeMode(m,.25),0,0,false,false) r.SetEditCurPos(20,false,false)'
        )
        p("ctrl+cmd+backspace")
        T(
            "... of a curve: the level at the playhead",
            'r.CountEnvelopePoints(env(1,"Volume")).." "..' + lv,
            "1 -12.04",
        )
        if L('return vis(env(1,"Volume"))') == "1":
            p("a")
        T("... also on the fader when the line is hidden", vol, "-12.04")
        p("cmd+z")
        p("a")
        time.sleep(0.5)
        if L('return vis(env(1,"Volume"))') != "1":
            p("a")
            time.sleep(0.5)
        L(
            'local e=env(1,"Volume") r.DeleteEnvelopePointRange(e,-1,999) r.InsertEnvelopePoint(e,0,r.ScaleToEnvelopeMode(r.GetEnvelopeScalingMode(e),.5),0,0,false,false) r.UpdateArrange()'
        )
        time.sleep(0.5)
        ty = (
            int(
                float(
                    L(
                        'return r.GetMediaTrackInfo_Value(T(1),"I_TCPY")+r.GetEnvelopeInfo_Value(env(1,"Volume"),"I_TCPY")'
                    )
                )
            )
            + 170
        )
        at = 0
        cnt = 'return r.CountEnvelopePoints(env(1,"Volume"))'
        for x in (1000, 1200, 1400):
            for y in range(ty, ty + 90, 2):
                k.move(x, y)
                time.sleep(0.04)
                if L("return select(3,r.BR_GetMouseCursorContext())") == "env_segment":
                    n = L(cnt)
                    double(k, x, y)
                    at = y
                    if wait(lambda: L(cnt) != n, 3):
                        break
        T(
            "three double clicks on the line: three points, only the last one selected",
            '(function() local e,n,o=env(1,"Volume"),0,"" for i=0,r.CountEnvelopePoints(e)-1 do local _,_,_,_,_,s=r.GetEnvelopePoint(e,i) o=o..(s and "x" or "-") end return o end)()',
            "---x",
        )
        rep.check("... there was a line", at)
        p("a")
        L("r.SelectAllMediaItems(0,false)")
        # joined regions keep their name
        L("sel(I(5,1),I(5,2)) r.SetCursorContext(1,nil)")
        name = L("return r.GetTakeName(r.GetActiveTake(I(5,1)))")
        n = L("return r.CountTrackMediaItems(T(5))")
        r.xkey("focus:REAPER v7")
        p("cmd+j")
        T("Ctrl+J keeps the name", "r.GetTakeName(r.GetActiveTake(I(5,1)))", name)
        T("... one region less", "r.CountTrackMediaItems(T(5))", str(int(n) - 1))
        p("cmd+z")
        T("... one step", "r.CountTrackMediaItems(T(5))", n)
        # a dragged note snaps with its start
        L("sel(I(3,1))")
        p("p")
        wait(lambda: L("return r.MIDIEditor_GetActive()~=nil") == "true", 5)
        time.sleep(0.8)
        T(
            "piano roll: only the start of a note snaps",
            "r.GetToggleCommandStateEx(32060,40637)",
            "0",
        )


if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x != "-v"] or [
        "main",
        "midi",
        "docked",
        "dark13",
        "wheel",
        "safety",
        "details",
        "piano",
        "area",
        "flow",
        "record",
        "harm",
        "logic",
        "session",
    ]
    rep = Report("behaviour " + " ".join(a))
    for n in a:
        wheel(rep) if n == "wheel" else area(rep) if n == "area" else flow(
            rep
        ) if n == "flow" else record(rep) if n == "record" else harm(rep) if n == "harm" else logic(
            rep
        ) if n == "logic" else session(rep) if n == "session" else cases(
            rep, n, "-v" in sys.argv
        ) if n in ("safety", "details", "piano") else run(rep, n, "-v" in sys.argv)
    sys.exit(rep.end())
