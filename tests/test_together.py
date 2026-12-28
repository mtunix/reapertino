#!/usr/bin/env python3
"""The panels with each other: python3 tests/test_together.py [covered | redo | stall]

covered: a panel or piano roll behind another tab never gets a key. redo: Smart Controls keeps its texts true without costing Redo. stall: when two clicks are a double-click"""

import sys, time
from common import *

S = ROOT + "/scripts/"
CODE = f'''r=reaper PE=dofile("{S}reapertino_pattern.lua") SE=dofile("{S}reapertino_smart_engine.lua")
function T(i) return r.GetTrack(0,i-1) end function I(i) return r.GetMediaItem(0,i-1) end function K(i) return r.GetActiveTake(I(i)) end
function CMD(n) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_"..n),0) end function ON(n) return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_"..n)) end
function hist() return tostring(r.Undo_CanUndo2(0)).." | "..tostring(r.Undo_CanRedo2(0)) end
function find(title) local n=0 local function look(h) while h and n<9999 do n=n+1 local _,s=r.BR_Win32_GetWindowText(h) if s==title then return h end local c=r.BR_Win32_GetWindow(h,5) local q=c and look(c) if q then return q end h=r.BR_Win32_GetWindow(h,2) end end return look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0)) end
function rect(title) local h=find(title) if not h then return "" end local _,a,b,c,d=r.BR_Win32_GetWindowRect(h) return a.." "..math.min(b,d).." "..c.." "..math.max(b,d).." "..tostring(r.BR_Win32_IsWindowVisible(h)) end
function focus() local h=r.BR_Win32_GetFocus() if not h then return "none" end if h==r.GetMainHwnd() then return "main" end local _,s=r.BR_Win32_GetWindowText(h) while h and h~=r.GetMainHwnd() do if not r.BR_Win32_IsWindowVisible(h) then return "hidden: "..s end h=r.BR_Win32_GetParent(h) end return s end
function notes(k) local _,n=r.MIDI_CountEvts(k) local o={{}} for i=0,n-1 do local _,s,m,a,b,c,p,v=r.MIDI_GetNote(k,i) o[#o+1]=math.floor(a)..":"..p end return n.." notes "..table.concat(o," ") end'''
PATTERN = "1|len=16;rate=240;mode=fwd;swing=50;div=240;ch=1;seed=5;ids=20|id=1;kind=note;num=36:1x,5x,9x,13x|id=2;kind=note;num=38:5x,13x|id=3;kind=note;num=42:1x,3x,5x,7x,9x,11x,13x,15x"


class Desk:
    """an installed REAPER with a big docker, and what the parts have in common"""

    KEYS = {"Smart Controls": "y", "Step Sequencer": "cmd+3", "List Editors": "d", "Library": "b"}

    def __init__(s, T, variant="dark13", fill=None):
        s.T = T
        s.r = installed(variant=variant, ini={"dockheight": 398, "undomaxmem": 100, "diskcheck": 0})
        fill and fill(s.r)
        s.r.start()
        s.r.close_about()
        s.k = Keys(s.r.d, s.r)
        s.L(CODE)
        open(s.r.dir + "/none.rpp", "w").write(
            '<REAPER_PROJECT 0.1 "7.86/linux-x86_64" 1700000000\n  TEMPO 120 4 4\n>\n'
        )

    def __enter__(s):
        return s

    def __exit__(s, *a):
        s.r.stop()

    def L(s, c):
        return s.r.lua(c)

    def rect(s, t):
        v = s.L(f'return rect("{t}")').split()
        return [*map(int, v[:4]), v[4] == "true"] if v else None

    def shown(s, t):
        v = s.rect(t)
        return bool(v and v[4])

    def focus(s):
        return s.L("return focus()")

    def hist(s):
        return s.L("return hist()")

    def close(s):
        for _ in range(4):
            if (
                float(
                    s.L(
                        'local n=0 for _,s in ipairs{"SMART","STEPS","LISTS","LIBRARY"} do if ON(s)==1 then n=n+1 CMD(s) end end return n'
                    )
                )
                == 0
            ):
                return
            time.sleep(0.9)

    def see(s, t):
        """panel t in front, by its key"""
        # held a little: REAPER looks at Ctrl late on a busy machine
        if not s.shown(t):
            s.k.press(s.KEYS[t], 0.15)
        s.T.until(f"({t} is in front)", lambda: s.shown(t), lambda: s.rect(t), 20) or 0
        s.T.ok -= 1
        time.sleep(0.7)

    def project(s, fx=""):
        """one track with a pattern region of 14 notes, selected"""
        s.close()
        s.L(
            'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/none.rpp") r.InsertTrackAtIndex(0,true) r.GetSetMediaTrackInfo_String(T(1),"P_NAME","Drums",true) r.TrackFX_AddByName(T(1),"ReaSynth",false,-1) '
            + fx
            + " r.SetOnlyTrackSelected(T(1))"
            f' local it=r.CreateNewMIDIItemInProj(T(1),0,2,false) local k=r.GetActiveTake(it) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) PE.write(k,PE.decode([==[{PATTERN}]==])) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.Undo_OnStateChangeEx2(0,"base",-1,-1) r.SetCursorContext(1,nil) r.UpdateArrange()'
        )
        time.sleep(0.5)

    def tab(s, t):
        """a click on the tab of a panel that is covered: Mixer, Step Sequencer, Smart Controls below, the List Editors and the Library at the right edge"""
        ok = False
        # an older REAPER's strip of tabs lies beside the screen in our tests (common.py): it is
        # moved in for this click
        push = lambda x: (
            STRIP
            and t == "Library"
            and (
                s.L(f'r.BR_Win32_SetWindowPos(r.GetMainHwnd(),"",{x},0,{1920 + 2 * STRIP},1080,4)'),
                time.sleep(0.5),
            )
        )
        push(-2 * STRIP)
        # REAPER sorts the tabs, the other place belongs to the panel in front
        for at in {"Smart Controls": ((355, 1072), (470, 1072)), "Library": ((1912, 1040),)}[t]:
            if not ok:
                s.k.click(*at)
                ok = wait(lambda: s.shown(t), 4)
        push(-STRIP)
        time.sleep(0.6)
        return bool(ok)


def covered(T):
    with Desk(T) as d:
        k, L = d.k, d.L
        state = lambda: L("return notes(K(1))")
        steps = lambda: L('return I(1) and hist().." "..notes(K(1)) or "region gone"')

        def knob():
            q = d.rect("Smart Controls")
            k.drag(839, 855, 839, 825)
            time.sleep(0.5)

        d.project()
        T.check("the pattern has 14 notes", state().startswith("14 notes"), state())
        DONE = ("ReaPertino: Delete regions", "ReaPertino: Delete tracks", "Cut items")
        for keys in (("delete",), ("cmd+backspace",), ("cmd+x",), ("up", "quote")):
            # with a click into the panel in front, and right after the click on its tab
            for hand in (True, False):
                d.project()
                d.see("Smart Controls")
                d.see("Step Sequencer")
                k.click(595, 805)
                time.sleep(0.3)
                for _ in range(4):
                    k.press("shift+right")
                T.check("the tab of Smart Controls", d.tab("Smart Controls"))
                if hand:
                    knob()
                full = state()
                f = d.focus()
                [(k.press(x, 0.15), time.sleep(0.4)) for x in keys]
                # REAPER may take the region that is selected in the arrange window: that is seen
                now = L('return I(1) and notes(K(1)) or "region gone"')
                T.check(
                    f"{'+'.join(keys)} with the Step Sequencer covered, {'after a turn' if hand else 'after the tab'}: the pattern stays as it is",
                    now == full or now == "region gone" and d.hist().split(" | ")[0] in DONE,
                    (f, d.hist(), now[:40]),
                )
                if hand:
                    T.check(
                        "... the keyboard was in a window that can be seen", "hidden" not in f, f
                    )
        # other keys still reach REAPER
        d.project()
        d.see("Smart Controls")
        d.see("Step Sequencer")
        k.click(595, 805)
        d.tab("Smart Controls")
        k.press("space")
        T.until(
            "Space plays, with the Step Sequencer covered",
            lambda: L("return r.GetPlayState()")[:1] == "1",
            lambda: (d.focus(), L("return r.GetPlayState()")),
        )
        L("r.OnStopButton()")
        # the list behind the Library
        d.project()
        d.see("Library")
        d.see("List Editors")
        k.click(1765, 340)
        time.sleep(0.5)
        T.check("the tab of the Library", d.tab("Library"), d.rect("Library"))
        full = state()
        k.click(1849, 117)
        time.sleep(0.6)
        f = d.focus()
        T.check("list covered: the keyboard is not there", "hidden" not in f, f)
        k.press("delete")
        time.sleep(0.5)
        now = L('return I(1) and notes(K(1)) or "region gone"')
        T.check(
            "Delete with the list covered: no hidden event goes",
            now == full or now == "region gone" and d.hist().split(" | ")[0] in DONE,
            (f, d.hist(), now[:40]),
        )
        # the piano roll behind Smart Controls
        d.project()
        d.see("Smart Controls")
        k.press("p")
        T.until(
            "the piano roll",
            lambda: L("return tostring(r.MIDIEditor_GetActive()~=nil)") == "true",
            timeout=15,
        )
        time.sleep(1.5)
        L("local e=r.MIDIEditor_GetActive() r.MIDIEditor_OnCommand(e,40003)")
        k.click(1000, 790)
        L("local e=r.MIDIEditor_GetActive() r.MIDIEditor_OnCommand(e,40003)")
        time.sleep(0.3)
        T.check("the tab of Smart Controls", d.tab("Smart Controls"), d.rect("Smart Controls"))
        full = state()
        knob()
        f = d.focus()
        T.check(
            "piano roll covered: the keyboard is in a window that can be seen", "hidden" not in f, f
        )
        k.press("delete")
        time.sleep(0.5)
        now = L('return I(1) and notes(K(1)) or "region gone"')
        T.check(
            "Delete: no hidden note goes",
            now == full or now == "region gone" and d.hist().split(" | ")[0] in DONE,
            (d.hist(), now[:40]),
        )


def redo(T):
    with Desk(T) as d:
        k, L = d.k, d.L

        def left():
            n = 0
            while L("return tostring(r.Undo_CanRedo2(0))") != "nil":
                L("r.Undo_DoRedo2(0)")
                n += 1
            return n

        label = lambda i: L(
            f'local b=SE.layout(T({i})).blocks[1] return b and b.groups[1][1].label.." "..b.source or "none"'
        )
        for what, do, at in (
            ("order of the plug-ins", "r.TrackFX_CopyToTrack(T(1),1,T(1),0,true)", 1),
            ("plug-in to another track", "r.TrackFX_CopyToTrack(T(1),0,T(2),0,true)", 2),
            ("duplicate track", "r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(40062,0)", 2),
        ):
            d.project('r.TrackFX_AddByName(T(1),"ReaComp",false,-1) r.InsertTrackAtIndex(1,true)')
            d.see("Smart Controls")
            L(
                'local b=SE.layout(T(1)).blocks[1] local c=b.groups[1][1] SE.edit(T(1),b,function(gs) SE.at(gs,c).label="MINE" end) r.Undo_OnStateChangeEx2(0,"edit",-1,-1)'
            )
            time.sleep(0.8)
            L(f'r.Undo_BeginBlock2(0) {do} r.Undo_EndBlock2(0,"the change",-1)')
            time.sleep(1.2)
            k.click(1060, 155)
            time.sleep(0.8)
            T.check(
                what + ": a click into the ruler is no step",
                d.hist() == "the change | nil",
                d.hist(),
            )
            for i in (1, 2, 3):
                L(
                    f'r.Undo_BeginBlock2(0) r.SetMediaTrackInfo_Value(T(1),"D_VOL",.{i}) r.Undo_EndBlock2(0,"volume {i}",-1)'
                )
                time.sleep(0.3)
            for i in range(3):
                L("r.Undo_DoUndo2(0)")
                time.sleep(0.5)
            k.click(1100, 155)
            time.sleep(1)
            h = d.hist()
            n = left()
            T.check(
                what + ": after three times Undo and a click all three Redo steps are there",
                n == 3 and h == "the change | volume 1",
                (h, n),
            )
            t = 'local n=0 for i=1,r.CountTracks(0) do for _,b in ipairs(SE.layout(T(i)).blocks) do if b.source=="own" and b.groups[1][1].label=="MINE" then n=n+1 end end end return n'
            n = int(float(L(t)))
            T.check(
                "... and the layout is where the plug-in is",
                n == (2 if "duplicate" in what else 1),
                n,
            )
            L(
                'r.Undo_BeginBlock2(0) r.SetMediaTrackInfo_Value(T(1),"D_PAN",.5) r.Undo_EndBlock2(0,"pan",-1)'
            )
            time.sleep(1.2)
            L(
                'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/m.rpp",0) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/m.rpp")'
            )
            time.sleep(1)
            L(f'SE=dofile("{S}reapertino_smart_engine.lua")')
            n = int(float(L(t)))
            T.check("... also after saving and opening", n == (2 if "duplicate" in what else 1), n)


def stall(T):
    import test_loops as TL

    def fill(r):
        TL.library(r.dir + "/home/Samples/Pack")
        TL.probe(r)

    with Desk(T, fill=fill) as d:
        k, L = d.k, d.L
        see = lambda: dict(
            zip(
                ("page", "what", "now", "key", "rows", "text"),
                L('return r.GetExtState("LoopTest","s")').split("|"),
            )
        )
        L('r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/none.rpp")')
        L('CMD("LOOPS")')
        T.until(
            "the loops are listed",
            lambda: see().get("page") == "loops" and see().get("rows") == "8",
            see,
            30,
        )
        y = 242 + 19

        def two(gap, wait_=0, late=0):
            """two clicks, REAPER stands still between them (wait_), or while the second one comes (late)"""
            L("while r.CountTracks(0)>0 do r.DeleteTrack(T(1)) end")
            k.press("escape")
            time.sleep(1.2)
            k.move(1720, y)
            time.sleep(0.2)
            t = time.time()
            k.button(1, 1)
            k.seen(1)
            k.button(1, 0)
            k.seen(1)
            if wait_:
                L(f"local a=r.time_precise() while r.time_precise()<a+{wait_} do end")
            time.sleep(max(0, t + gap - time.time()))
            g = time.time() - t
            if late:
                open(r_ + "/cmd.new", "w").write(
                    f"local a=reaper.time_precise() while reaper.time_precise()<a+{late} do end"
                )
                os.rename(r_ + "/cmd.new", r_ + "/cmd.lua")
                time.sleep(0.1)
            k.button(1, 1)
            time.sleep(late + 0.06)
            k.button(1, 0)
            time.sleep(1)
            return L("return r.CountMediaItems(0)")[:1] != "0", round(g, 2)

        r_ = d.r.dir
        for gap, w in ((0.65, 0), (0.65, 0.35), (0.75, 0.4)):
            v = [two(gap, w) for _ in range(2)]
            T.check(
                f"play, and stop {gap} s later"
                + (f", REAPER stands still for {w} s between" if w else "")
                + ": no loop in the project",
                not any(x[0] for x in v),
                v,
            )
        v = [two(0.2) for _ in range(3)]
        T.check(
            "a double-click puts it there",
            all(x[0] or x[1] > 0.33 for x in v) and any(x[0] for x in v),
            v,
        )
        v = [two(0.2, late=0.45) for _ in range(3)]
        T.check(
            "... also when REAPER stands still while the second click comes",
            all(x[0] or x[1] > 0.33 for x in v) and any(x[0] for x in v),
            v,
        )


def main():
    n = sys.argv[1:] or ["covered"]
    T = Report("together " + " ".join(n))
    globals()[n[0]](T, *n[1:])
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
