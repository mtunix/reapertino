#!/usr/bin/env python3
"""What all panels have in common: the command opens and closes them, the lamp of the command and the button of the control bar follow, a panel behind another tab of its
docker comes to the front instead of closing, a panel that was open comes back after a restart of REAPER, and no script reports an error."""

from common import *

PANELS = (
    ("inspector", "Inspector", "lgInspector"),
    ("library", "Browser", "lgLibrary"),
    ("lists", "List Editors", "lgLists"),
    ("smart", "Smart Controls", "lgSmart"),
    ("steps", "Step Sequencer", None),
    ("flex", "Flex", None),
    ("live_loops", "Live Loops", None),
)
FIND = """local r=reaper local function find(t) local n,o=0,nil local function look(h) while h and not o and n<9999 do n=n+1 if select(2,r.BR_Win32_GetWindowText(h))==t then o=h return end
 local c=r.BR_Win32_GetWindow(h,5) if c then look(c) end h=r.BR_Win32_GetWindow(h,2) end end look(r.BR_Win32_GetWindow(r.GetMainHwnd(),0)) return o end """
# the widths of %"1' and 0000 in a font of the size 1, from the font files themselves. On Windows an old Inter goes before the one of REAPER, and there its letters are broken
FACES = (
    ("Win64", "Inter 4.1", 2.2158, 2.5820, "Inter Medium"),
    ("Win64", "Inter 4.0", 2.2153, 2.5820, "Inter Medium"),
    ("Win64", "Inter 3.19", 1.9180, 2.5838, "Segoe UI"),
    ("Win64", "no Inter, Arial", 1.9912, 2.2246, "Segoe UI"),
    ("Win64", "nothing", 0, 0, "Segoe UI"),
    ("Other", "Inter 3.19", 1.9180, 2.5838, "Inter Medium"),
    ("macOS-arm64", "no Inter", 1.9912, 2.2246, "Inter Medium"),
)


def faces(rep, r):
    for system, n, a, b, want in FACES:
        for scale in (1, 1.5):
            q = r.lua(f'''local size,os_,set,measure=0,reaper.GetOS,gfx.setfont,gfx.measurestr reaper.GetOS=function() return "{system}" end
              gfx.setfont=function(_,_,z) size=math.abs(z)*{scale} end gfx.measurestr=function(s) return math.floor((s=="0000" and {b} or {a})*size+.5) end
              local ok,f=pcall(function() return dofile(reaper.GetResourcePath().."/{SCR_DIR}/reapertino_ui.lua").face() end) reaper.GetOS,gfx.setfont,gfx.measurestr=os_,set,measure return tostring(f)''')
            rep.check(f"the font of the panels: {system}, {n}, {scale}", q == want, q)


def main():
    rep = Report("panels")
    T = rep.until
    with installed(variant="dark13", ini={"diskcheck": 0, "dockheight": 398}) as r:
        r.close_about()
        faces(rep, r)
        r.scene()
        k = Keys(r.d, r)
        k.numlock()
        L = lambda c: r.lua(FIND + c)
        cmd = lambda n: L(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{n.upper()}"),0)')
        lamp = lambda n: (
            L(f'return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_{n.upper()}"))')
            == "1"
        )
        seen = lambda t: (
            L(f'local h=find("{t}") return tostring(h~=nil and r.BR_Win32_IsWindowVisible(h))')
            == "true"
        )
        there = lambda t: L(f'return tostring(find("{t}")~=nil)') == "true"
        par = lambda p: L(
            f'for i=0,400 do local n,_,v=r.ThemeLayout_GetParameter(i) if not n then break end if n=="{p}" then return v end end return "?"'
        )

        def look(n, t, p, on, what):
            # a key within a second of the end closes it
            T(
                f"{t}: {what}",
                lambda: (lamp(n), seen(t), p is None or par(p) == str(int(on))) == (on, on, True),
                lambda: (lamp(n), seen(t), p and par(p)),
            )
            time.sleep(1.1)

        if lamp("inspector"):
            cmd("inspector")
            time.sleep(1.2)
        for n, t, p in PANELS:
            cmd(n)
            look(n, t, p, True, "the command opens it")
            cmd(n)
            look(n, t, p, False, "... and closes it")
        # the same docker: at the bottom, at the right
        for (a, ta, pa), (b, tb, pb) in ((PANELS[3], PANELS[4]), (PANELS[1], PANELS[2])):
            cmd(a)
            look(a, ta, pa, True, "open")
            cmd(b)
            T(
                f"{tb}: in front of {ta}",
                lambda: seen(tb) and not seen(ta),
                lambda: (seen(tb), seen(ta)),
            )
            time.sleep(1.1)
            cmd(a)
            T(
                f"{ta}: its command brings it to the front",
                lambda: seen(ta) and lamp(a) and not seen(tb) and there(tb),
                lambda: (seen(ta), lamp(a), seen(tb), there(tb)),
            )
            time.sleep(1.1)
            cmd(a)
            T(
                f"{ta}: once more closes it",
                lambda: not there(ta) and not lamp(a),
                lambda: (there(ta), lamp(a)),
            )
            time.sleep(1.1)
            T(f"{tb}: still open", lambda: lamp(b) and seen(tb), lambda: (lamp(b), seen(tb)))
            cmd(b)
            look(b, tb, pb, False, "closed")
        L("if r.GetToggleCommandState(40078)~=1 then r.Main_OnCommand(40078,0) end")
        time.sleep(0.5)
        cmd("smart")
        T("Smart Controls: in front of the mixer", lambda: seen("Smart Controls"))
        time.sleep(1.1)
        cmd("smart")
        T(
            "... closed, the mixer is there again",
            lambda: (
                not there("Smart Controls")
                and L(
                    "local h=r.BR_Win32_GetMixerHwnd() return tostring(r.BR_Win32_IsWindowVisible(h))"
                )
                == "true"
            ),
        )
        time.sleep(1.1)
        cmd("new_tracks")
        T("New Tracks: a window of its own", lambda: seen("New Tracks"))
        k.press("escape")
        time.sleep(0.5)
        if there("New Tracks"):
            cmd("new_tracks")
        time.sleep(1.1)
        L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetMediaItem(0,0),true)")
        cmd("bounce_regions")
        T("Bounce Regions in Place: a window of its own", lambda: seen("Bounce Regions in Place"))
        k.press("escape")
        time.sleep(0.5)
        if there("Bounce Regions in Place"):
            cmd("bounce_regions")
        time.sleep(1.1)
        cmd("transform")
        T("MIDI Transform: a window of its own", lambda: seen("MIDI Transform"))
        cmd("transform")
        T("... the command closes it", lambda: not there("MIDI Transform"))
        time.sleep(1.1)
        cmd("lists")
        cmd("steps")
        wait(lambda: seen("List Editors") and seen("Step Sequencer"), 8)
        restart(r)
        T(
            "after a restart the open panels are back",
            lambda: (
                there("List Editors")
                and there("Step Sequencer")
                and not there("Smart Controls")
                and not there("Browser")
            ),
            lambda: [t for _, t, _ in PANELS if there(t)],
            15,
        )
        rep.check("no script error", "ReaScript" not in r.windows(), r.windows())
    return rep.end()


if __name__ == "__main__":
    sys.exit(main())
