#!/usr/bin/env python3
"""What all panels have in common: the command opens and closes them, the lamp of the command and the button of the control bar follow, a panel behind another tab of its
docker comes to the front instead of closing, a panel that was open comes back after a restart of REAPER, and no script reports an error.

test_panels.py again [classic]    real restarts of REAPER with several panels in one docker: the same one is in front again, and the library shows the loops again"""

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


def again(variant):
    """the panel in front of each docker, the view of the library and the keyboard after a restart"""
    rep = Report(f"panels again {variant}")
    T = rep.until
    with installed(variant=variant, ini={"diskcheck": 0, "dockheight": 398}) as r:
        r.close_about()

        def L(c):
            return r.lua(FIND + c)

        # Logic 13 calls it Browser, Logic 11 and 12 Library
        library = "Browser" if variant == "dark13" else "Library"
        names = [t if n != "library" else library for n, t, _ in PANELS]
        titles = ",".join(f'"{t}"' for t in names)

        def command(name):
            L(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{name}"),0)')
            # within a second it would close the panel again
            time.sleep(1.2)

        def windows():
            """{docker: (the window that is seen, those behind it)}, -1 for windows that float"""
            rows = L(
                f"""local o={{}} local function add(name,h) if h then o[#o+1]=r.DockIsChildOfDock(h).."|"..name.."|"..(r.BR_Win32_IsWindowVisible(h) and 1 or 0) end end
                for _,t in ipairs{{{titles}}} do add(t,find(t)) end add("Mixer",r.BR_Win32_GetMixerHwnd()) return table.concat(o,"\\n")"""
            )
            found = {}
            for row in rows.split("\n"):
                docker, name, is_seen = row.split("|")
                seen, behind = found.setdefault(int(docker), (set(), set()))
                (seen if is_seen == "1" else behind).add(name)
            return found

        def loops():
            lamp = 'r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_LOOPS"))'
            return L(f"return {lamp}") == "1"

        def caught():
            """a docked panel has the keyboard"""
            return (
                L("local f=r.BR_Win32_GetFocus() return f and r.DockIsChildOfDock(f) or -1") != "-1"
            )

        def same_after_restart(what, want, between=None):
            T(f"{what}: before", lambda: windows() == want, windows)
            restart(r, between)
            T(f"{what}: after a restart", lambda: windows() == want, windows, 15)
            r.rounds(20)
            rep.check("... it stays so", windows() == want, windows())
            rep.check("... the keyboard is not in a panel", not caught())

        BOTTOM, LEFT, RIGHT, FLOATS = 0, 1, 2, -1
        inspector = {LEFT: ({"Inspector"}, set())}
        for name in ("FLEX", "LIVE_LOOPS", "STEPS"):
            command(name)
        below = {"Flex", "Live Loops", "Step Sequencer", "Mixer"}

        def in_front(name):
            return {BOTTOM: ({name}, below - {name})}

        steps = {**inspector, **in_front("Step Sequencer")}
        same_after_restart("Step Sequencer in front", steps)
        same_after_restart("... once more", steps)
        command("FLEX")
        same_after_restart("Flex in front", {**inspector, **in_front("Flex")})
        command("LIVE_LOOPS")
        same_after_restart("Live Loops in front", {**inspector, **in_front("Live Loops")})
        L("r.Main_OnCommand(40078,0)")
        mixer = {**inspector, **in_front("Mixer")}
        same_after_restart("the mixer in front", mixer)

        # the library, at the right
        command("LISTS")
        command("LOOPS")
        T("the library shows the loops", loops)
        same_after_restart(
            "Loops in front of the lists", {**mixer, RIGHT: ({library}, {"List Editors"})}
        )
        T("... the library shows the loops again", loops)
        command("LISTS")
        same_after_restart(
            "the lists in front of Loops", {**mixer, RIGHT: ({"List Editors"}, {library})}
        )
        L(f'r.DockWindowActivate(find("{library}"))')
        T("... behind them the library shows the loops", loops)
        command("LIBRARY")
        command("LIBRARY")
        T(
            "the key of the library opens the library, not the loops",
            lambda: windows().get(RIGHT) == ({library}, {"List Editors"}) and not loops(),
            lambda: (windows(), loops()),
        )
        restart(r)
        T(
            "... also after a restart",
            lambda: windows().get(RIGHT) == ({library}, {"List Editors"}),
            windows,
            15,
        )
        r.rounds(20)
        rep.check("... without the loops", not loops())
        command("LOOPS")

        # other places than ours, as the user's right click on a tab makes them
        def move(**places):
            path = r.dir + "/reaper-extstate.ini"
            with open(path) as f:
                text = f.read()
            for name, docker in places.items():
                place = f"place_{name}={docker << 8 | 1 if docker >= 0 else 0} "
                text, count = re.subn(rf"(?m)^place_{name}=\d+ ", place, text)
                assert count == 1, name
            with open(path, "w") as f:
                f.write(text)

        command("STEPS")
        command("SMART")
        restart(r, lambda: move(steps=RIGHT, lists=BOTTOM, smart=FLOATS, library=BOTTOM))
        bottom = {"Flex", "Live Loops", "Mixer", "List Editors", library}
        moved = {
            **inspector,
            BOTTOM: ({library}, bottom - {library}),
            RIGHT: ({"Step Sequencer"}, set()),
            FLOATS: ({"Smart Controls"}, set()),
        }
        T("moved to other dockers", lambda: windows() == moved, windows, 15)
        same_after_restart("panels in other dockers", moved)
        T("... and the library shows the loops", loops)

        # the settings of a version that did not note what was in front: all open, in the old order
        def forget():
            path = r.dir + "/reaper-extstate.ini"
            with open(path) as f:
                text = f.read()
            text, count = re.subn(r"(?m)^(covered_\w+|library_last_page)=.*\n", "", text)
            assert count == 8, count
            with open(path, "w") as f:
                f.write(text)

        restart(r, forget)
        T(
            "settings of an older version: all panels open",
            lambda: windows().get(BOTTOM) == ({"Live Loops"}, bottom - {"Live Loops"}),
            windows,
            15,
        )
        rep.check("no script error", "ReaScript" not in r.windows(), r.windows())
    return rep.end()


def main():
    if "again" in sys.argv:
        return again("classic" if "classic" in sys.argv else "dark13")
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
