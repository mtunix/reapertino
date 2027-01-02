#!/usr/bin/env python3
"""The two settings scripts: apply, use the mouse as in Logic, restart REAPER, undo.  test_setup.py"""

from common import *
from test_scripts import KIT
import re

core = open(ROOT + "/scripts/reapertino_core_setup.lua").read()
MOUSE = re.findall(r'\{\s*"(MM_CTX_\w+)",\s*(\d+),\s*"([^"]+)"', core)
SETTINGS = re.findall(
    r'\{\s*"(\w+)",\s*(-?\d+),\s*-?\d+,\s*"',
    core[core.index("local SETTINGS") : core.index("local MOUSE")],
)


def main():
    rep = Report("setup")
    with lab(files=files("classic"), sws=True, ini={"undomaxmem": 256}) as r:
        r.scene(mixer=False)
        k = Keys(r.d, r)
        L = lambda c: r.lua(KIT + c, timeout=8)
        mm = lambda: L(
            "return " + '.."|"..'.join(f'r.GetMouseModifier("{c}",{f})' for c, f, _ in MOUSE)
        ).split("|")
        cv = lambda: L(
            "return " + '.."|"..'.join(f'r.SNM_GetIntConfigVar("{n}",-1)' for n, _ in SETTINGS)
        ).split("|")
        m0, c0 = mm(), cv()
        print("  factory:", *(f"{c}:{f}={v}" for (c, f, _), v in zip(MOUSE, m0)), c0)
        rep.check(
            "there is something to set",
            len(MOUSE) > 15 and len(SETTINGS) >= 3 and m0 != [w for *_, w in MOUSE],
        )
        # one modifier the user changed before: it has to come back
        L('r.SetMouseModifier("MM_CTX_ITEM",4,"2 m")')
        m0 = mm()
        L('run"MOUSE" run"SETUP"')
        m1 = mm()
        wanted = [w for *_, w in MOUSE]
        if VERSION < 7066:
            marker = [context for context, *_ in MOUSE].index("MM_CTX_REGION_MARKER_CLK")
            rep.skip(
                "Alt-click on a marker",
                "before 7.66: Alt-click on a marker deletes it instead of moving the playhead there",
            )
            wanted[marker] = ""
        rep.check("mouse on", m1 == wanted, m1)
        rep.check("settings on", cv() == [w for _, w in SETTINGS], cv())
        r.lua('reaper.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/demo.rpp",0)')
        fresh = lambda c="": L(
            'r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/demo.rpp") r.GetSet_ArrangeView2(0,true,0,0,0,26) '
            + c
        )
        # pixels: x = 350 + t*59.6, track 3 regions are at y 345
        X = lambda t: 351 + t * float(L("return r.GetHZoomLevel()"))
        Y = 345
        its = lambda t: L(
            f'local o={{}} for i=1,r.CountTrackMediaItems(T({t})) do o[#o+1]=string.format("%.4g",P(I({t},i))) end return table.concat(o," ")'
        )
        fresh()
        k.drag(X(7), Y, X(11), Y, ["alt"])
        v = its(3)
        p = [float(x) for x in v.split()]
        rep.check(
            "Alt-drag copies",
            len(p) == 4 and p[0] == 6 and p[2:] == [14, 22] and abs(p[1] - 10) <= 0.5,
            v,
        )
        fresh()
        k.drag(X(7), Y, X(9), Y)
        v = its(3)
        rep.check("plain drag moves", v == "8 14 22", v)
        rz = lambda: L(
            'local o="" for i=1,r.CountTracks(0) do local _,s=r.GetSetMediaTrackInfo_String(T(i),"P_RAZOREDITS","",false) if s~="" then o=o..i..":"..s.." " end end return o'
        )
        fresh()
        k.drag(X(7), Y, X(9), Y, ["cmd"])
        v = rz()
        rep.check(
            "Ctrl-drag over a region makes a marquee", v.startswith("3:") and its(3) == "6 14 22", v
        )
        k.drag(X(2.5), 150, X(3.5), 150, ["cmd", "shift"])
        v = rz()
        rep.check("Ctrl-Shift-drag adds to it", "1:" in v and "3:" in v, v)
        fresh()
        k.drag(X(0.5), 150, X(1.5), 150, ["cmd"])
        v = rz()
        rep.check("Ctrl-drag on empty space makes a marquee", v.startswith("1:"), v)
        fresh()
        k.drag(X(1), 150, X(8), 250)
        v = L("return seltxt()")
        rep.check(
            "drag on empty space selects regions",
            "1:2.0" in v and "3:14" not in v and rz() == "",
            v,
        )
        fresh()
        k.click(X(1), 150)
        v = L('return seltxt().."/"..cur()')
        rep.check("click on empty space deselects, playhead stays", v == "/4.0", v)
        k.click(X(1), 150, ["shift"])
        v = float(L("return cur()"))
        rep.check("Shift-click on empty space moves the playhead", abs(v - 1) < 0.3, v)
        fresh()
        k.click(X(3), 150)
        v = L('return seltxt().."/"..cur()')
        rep.check("click selects a region, playhead stays", v == "1:2.0/4.0", v)
        k.click(X(7), Y, ["shift"])
        v = L("return seltxt()")
        rep.check("Shift-click adds a region", v == "1:2.0 3:6.0", v)
        k.click(X(7), Y, ["shift"])
        v = L("return seltxt()")
        rep.check("Shift-click again removes it", v == "1:2.0", v)
        fresh("r.Main_OnCommand(40297,0)")
        L('r.SetMediaItemInfo_Value(I(1,1),"D_LENGTH",3) r.UpdateArrange()')
        k.drag(X(3), 150, X(3.5), 150, ["cmd", "alt"])
        v = L(
            'return r.GetMediaItemTakeInfo_Value(r.GetActiveTake(I(1,1)),"D_STARTOFFS").."/"..P(I(1,1))'
        )
        rep.check(
            "Ctrl-Alt-drag slips the content",
            v.split("/")[1] == "2.0" and abs(float(v.split("/")[0])) > 0.2,
            v,
        )
        # piano roll
        fresh(
            "sel(I(3,2)) r.Main_OnCommand(40153,0) r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40042) msel()"
        )
        wait(lambda: "MIDI take" in r.windows())
        time.sleep(0.5)
        n = lambda: L("local _,n=r.MIDI_CountEvts(mt()) return n")
        k.drag(620, 215, 650, 215)
        rep.check("piano roll: drag on empty space draws nothing", n() == "12", n())
        k.drag(620, 215, 680, 215, ["cmd"])
        rep.check("piano roll: Ctrl-drag draws a note", n() == "13", n())
        L("msel()")
        k.drag(600, 215, 720, 250)
        v = L("return nsel()")
        rep.check("piano roll: drag selects notes", v != "", v)
        k.click(860, 215)
        v = L("return nsel()")
        rep.check("piano roll: click on empty space deselects", v == "", v)
        k.drag(465, 129, 540, 150, ["alt"])
        rep.check("piano roll: Alt-drag copies a note", n() == "14", n())
        vel = lambda: L(
            "local v=0 local _,n=r.MIDI_CountEvts(mt()) for i=0,n-1 do local _,_,_,_,_,_,_,x=r.MIDI_GetNote(mt(),i) v=v+x end return v"
        )
        L("msel()")
        a = vel()
        k.drag(465, 129, 465, 115, ["cmd"])
        b = vel()
        rep.check(
            "piano roll: Ctrl-drag on a note changes its velocity",
            int(b) > int(a) and n() == "14",
            (a, b, n()),
        )
        L("msel()")
        k.drag(600, 215, 720, 250, ["alt"])
        v = L("return nsel()")
        rep.check(
            "piano roll: Alt-drag on empty space selects, nothing is erased",
            v != "" and n() == "14",
            (v, n()),
        )
        L("msel()")
        b = L("return cur()")
        k.click(465, 129)
        a, c = L("return nsel()"), L("return cur()")
        rep.check(
            "piano roll: click selects a note, the playhead stays", a != "" and b == c, (a, b, c)
        )
        k.click(465, 129, ["shift"])
        v = L("return nsel()")
        rep.check("piano roll: Shift-click removes it", v == "", v)
        k.move(465, 129)
        time.sleep(0.6)
        [(k.button(1, 1), time.sleep(0.04), k.button(1, 0), time.sleep(0.08)) for _ in range(2)]
        time.sleep(0.4)
        v = n()
        rep.check("piano roll: double-click on a note erases nothing", v == "14", v)
        L("r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2)")
        # restart
        restart(r)
        r.lua("return 1")
        v = mm()
        rep.check("mouse stays after a restart", v == m1, v)
        v = cv()
        rep.check("settings stay after a restart", v == [w for _, w in SETTINGS], v)
        # applied twice: the old values must survive that
        L('run"MOUSE" run"SETUP"')
        L('r.SetMouseModifier("MM_CTX_ITEM",3,"1 m")')
        L('run"MOUSE_UNDO" run"SETUP_UNDO"')
        i = [j for j, (c, f, _) in enumerate(MOUSE) if (c, f) == ("MM_CTX_ITEM", "3")][0]
        want = m0[:i] + ["1 m"] + m0[i + 1 :]
        v = mm()
        rep.check(
            "undo brings the old mouse back and leaves later changes alone",
            v == want,
            [x for x in zip(MOUSE, v, want) if x[1] != x[2]],
        )
        v = cv()
        rep.check("undo brings the old settings back", v == c0, v)
        # a new REAPER has this one too
        L('r.SetMouseModifier("MM_CTX_ITEM",4,"17 m") run"MOUSE_UNDO"')
        v = mm()[0]
        rep.check("undo without a record gives the factory value", v == "3 m", v)
        L(
            'r.SetMouseModifier("MM_CTX_ITEM",4,"2 m") r.SetMouseModifier("MM_CTX_MIDI_NOTE_CLK",0,"1 m")'
        )
        # REAPER adds bit 16 to an undomask that stands in the file
        restart(r)
        v = mm()
        rep.check("and that stays too", v == want, [x for x in zip(MOUSE, v, want) if x[1] != x[2]])
        v = cv()
        v[3] = str(int(v[3]) & ~16)
        rep.check("settings too", v == c0, v)
        L(
            'r.SetMouseModifier("MM_CTX_ITEM",4,"17 m") r.SNM_SetIntConfigVar("scrubmode",0) run"MOUSE" run"SETUP" run"MOUSE_UNDO" run"SETUP_UNDO"'
        )
        v = mm()[0] + " " + L('return r.SNM_GetIntConfigVar("scrubmode",-1)')
        rep.check("a value that was right before stays after undo", v == "17 m 0", v)
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
