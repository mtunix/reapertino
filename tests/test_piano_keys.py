#!/usr/bin/env python3
"""Keys that go between the tracks and the piano roll, pressed as a user does.
python3 tests/test_piano_keys.py [undo] [follow] [others]    without a name: all"""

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
        for command, want in (("SELECT_LAST", "c"), ("SELECT_FIRST", "a")):
            s.click(3)
            s.click(20)
            s.lua(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{command}"),0)')
            T.until(f"{command}: selected and shown", lambda: state() == f"{want}|{want}", state)
        # one after the other, without an empty moment
        s.k.press("right")
        T.until("Right again: the next one", lambda: state() == "b|b", state)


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


PARTS = {f.__name__: f for f in (undo, follow, others)}


def main():
    names = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    T = Report("piano keys " + " ".join(names))
    for name in names:
        PARTS[name](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
