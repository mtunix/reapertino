#!/usr/bin/env python3
"""Our panels as windows of their own: which window gets the next key after a click into one.
python3 tests/test_floating.py wm      with i3, which leaves the keyboard where the click was (skipped without i3)
python3 tests/test_floating.py plain   without a window manager: the keyboard goes back to where it was"""

from common import *
from test_newtracks import I3

# name of the panel: its command, its title, a place without a button in a window of 700x420
PANELS = {
    "inspector": ("INSPECTOR", "Inspector", (300, 8)),
    "library": ("LIBRARY", "Browser", (300, 395)),
    "smart": ("SMART", "Smart Controls", (300, 8)),
    "steps": ("STEPS", "Step Sequencer", (300, 350)),
    "flex": ("FLEX", "Flex", (300, 8)),
    "lists": ("LISTS", "List Editors", (300, 395)),
}
SIZE = (700, 420)
# Ctrl+9 opens MIDI Transform. When Ctrl is lost, "9" asks for the name of a screenset
KEY, OPENS, WRONG = "cmd+9", "MIDI Transform", "Save Windows Screenset"
SONG = """r=reaper r.InsertTrackAtIndex(0,true) TRACK=r.GetTrack(0,0) r.SetOnlyTrackSelected(TRACK)
for i=0,2 do ITEM=r.CreateNewMIDIItemInProj(TRACK,i*4,i*4+4) r.MIDI_InsertNote(r.GetActiveTake(ITEM),false,false,0,480,0,60,80) end r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetMediaItem(0,0),true) r.UpdateArrange()
function ID(name) return r.NamedCommandLookup("_RSREAPERTINO_"..name) end
function WINDOW(title) return r.BR_Win32_FindWindowEx("0","0","",title,false,true) end
function SHOW(name,on) if (r.GetToggleCommandState(ID(name))==1)~=on then r.Main_OnCommand(ID(name),0) end end"""


class Stage:
    def __init__(s, r, windows):
        """windows: a function, all titles that are open"""
        s.r, s.lua, s.windows = r, r.lua, windows
        r.close_about()
        s.k = Keys(r.d, r)
        s.lua(SONG)
        for command, *_ in PANELS.values():
            s.lua(f'SHOW("{command}",false)')
        r.rounds(6)

    def opened(s, title):
        return title in str(s.windows())

    def open(s, name):
        """the panel in a window of its own. Returns the place for a click"""
        command, title, (x, y) = PANELS[name]
        w, h = SIZE
        s.lua(
            f'r.SetExtState("ReaPertino","place_{name}","0 {w} {h} 500 300",false) SHOW("{command}",true)'
        )
        wait(lambda: s.opened(title))
        s.r.rounds(12)
        left, top = s.lua(
            f'local _,x,y=r.BR_Win32_GetWindowRect(WINDOW("{title}")) return x.." "..y'
        ).split()
        return int(left) + x, int(top) + y

    def close(s, name):
        s.lua(f'SHOW("{PANELS[name][0]}",false)')
        s.r.rounds(6)

    def check_key(s, T, what):
        """the key opens our window and not that of REAPER, a second one closes it"""
        s.k.press(KEY, hold=0.12, seen=False)
        wait(lambda: s.opened(OPENS) or s.opened(WRONG), 4)
        T.check(what, s.opened(OPENS) and not s.opened(WRONG), s.windows())
        if s.opened(WRONG):
            s.k.press("escape", seen=False)
            wait(lambda: not s.opened(WRONG), 4)
        s.lua('SHOW("TRANSFORM",false)')
        wait(lambda: not s.opened(OPENS), 4)
        s.r.rounds(6)


def wm(T):
    if shutil.which("i3") is None:
        print("no i3 here: skipped")
        return
    with installed(ini={"dockheight": 398}) as r:
        i3 = I3(r)
        try:
            # the lab does not see the titles here. REAPER's evaluation notice has a link that opens a
            # browser: no click before it is gone
            about = lambda: any(n.startswith("About REAPER") for n in i3.windows())
            wait(about, 10)
            for _ in range(10):
                if about():
                    i3.msg('[title="^About REAPER"] focus')
                    r.xkey("Escape")
                    wait(lambda: not about(), 1.5)
            if about():
                raise RuntimeError("REAPER's evaluation notice stays open")
            s = Stage(r, lambda: list(i3.windows()))
            for name in PANELS:
                place = s.open(name)
                s.k.click(*place)
                s.check_key(T, f"{name}: Ctrl+9 after a click")
                s.k.click(*place)
                s.check_key(T, "... and after the next click")
                # this command gives the keyboard to the tracks, as REAPER sees it
                s.k.click(*place)
                s.lua("r.SetCursorContext(1,nil)")
                s.check_key(T, "... also when a command has turned to the tracks")
                s.k.click(*place)
                s.k.press("space", seen=False)
                T.until("... Space plays", lambda: s.lua("return r.GetPlayState()") == "1")
                s.lua("r.OnStopButton()")
                i3.msg('[title=" - REAPER v"] focus')
                r.rounds(6)
                s.check_key(T, "... and in the main window")
                s.close(name)
        finally:
            i3.p.terminate()
            i3.p.wait(5)


def plain(T):
    with installed(ini={"dockheight": 398}) as r:
        s = Stage(r, r.windows)
        focus = lambda: s.lua(
            """local w=r.BR_Win32_GetFocus() local editor=r.MIDIEditor_GetActive()
            while w do if w==editor then return "piano roll" end if w==r.GetMainHwnd() then return "main" end w=r.BR_Win32_GetParent(w) end return "elsewhere" """
        )
        for name in PANELS:
            place = s.open(name)
            s.lua("r.SetCursorContext(1,nil)")
            r.rounds(6)
            s.k.click(*place)
            s.check_key(T, f"{name}: Ctrl+9 after a click")
            s.close(name)
        # the piano roll had the keyboard: it gets it back. Only one click, because without a window
        # manager REAPER's main window covers the panel then
        s.lua(
            "r.SetMediaItemSelected(ITEM,true) r.Main_OnCommand(40153,0) r.BR_Win32_SetFocus(r.MIDIEditor_GetActive())"
        )
        r.rounds(6)
        T.check("the piano roll has the keyboard", focus() == "piano roll", focus())
        s.k.click(*s.open("inspector"))
        T.until("the piano roll has the keyboard again", lambda: focus() == "piano roll", focus)
        s.k.press("right")
        T.check("... also after a key", focus() == "piano roll", focus())


PARTS = {f.__name__: f for f in (wm, plain)}


def main():
    names = [a for a in sys.argv[1:] if a in PARTS] or list(PARTS)
    T = Report("floating " + " ".join(names))
    for name in names:
        PARTS[name](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
