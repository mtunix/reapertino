#!/usr/bin/env python3
"""The inspector in a real installation: test_inspector.py start | mouse | slots | places | odd, and the quantize memory of regions: test_inspector.py quantize
(also values | pieces | settings | menu: the menu of plug-ins | parts: groups, new settings, group slot, scrolling | look [classic]: places, colours and centred text, measured in a picture)

The panel is docked at the left of a window of 1920x1080, its upper left corner is at 0,101. The strips stand at x 22-92 (track) and 137-207 (output), the
lower edge of the panel is at 1074. Places of the strip parts for the scene: two plug-ins, one send."""

from common import *
from common import panel_double as double

LUA = "local r=reaper local t=r.GetTrack(0,2) local m=r.GetMasterTrack(0) local it=r.GetSelectedMediaItem(0,0) local tk=it and r.GetActiveTake(it) "


def panel(n="inspector"):
    return f'reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_{n.upper()}"))'


def begin(offset=0):
    r = installed(offset)
    r.start()
    r.close_about()
    r.scene()
    time.sleep(1.2)
    return (
        r,
        Keys(r.d, r),
        lambda c: r.lua(LUA + "return tostring(" + c + ")"),
        lambda: r.lua("return tostring(reaper.Undo_CanUndo2(0))"),
    )


def test_start(T):
    r, k, q, undo = begin()
    try:
        on = lambda: int(r.lua("return " + panel())) == 1
        T.until("open at the first start", lambda: on())
        k.click(55, 42)
        time.sleep(0.8)
        T.until("button of the control bar closes", lambda: not on())
        k.click(55, 42)
        time.sleep(0.9)
        T.until("... and opens", lambda: on())
        r.lua("reaper.SetCursorContext(1,nil)")
        k.press("i")
        time.sleep(0.8)
        T.until("key I closes", lambda: not on())
        k.press("i")
        time.sleep(0.9)
        T.until("... and opens", lambda: on())
        for _ in range(4):
            k.press("i", 0.02, seen=False)
        k.seen()
        time.sleep(1.2)
        T.check(
            "many fast presses: no question of REAPER", "ReaScript" not in r.windows(), r.windows()
        )
        if on():
            k.press("i")
            wait(lambda: not on())
            time.sleep(0.8)
        restart(r)
        time.sleep(2)
        T.check("stays closed", not on())
        r.lua('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0)')
        wait(on)
        time.sleep(0.8)
        restart(r)
        time.sleep(2.2)
        T.until("stays open", lambda: on())
        # as every other panel, although its action has another name than the panel
        live_loops = lambda: int(r.lua("return " + panel("live_loops"))) == 1
        T.check("Live Loops is closed until somebody opens it", not live_loops())
        r.lua('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_LIVE_LOOPS"),0)')
        wait(live_loops)
        time.sleep(0.8)
        restart(r)
        T.until("Live Loops is open again with REAPER", live_loops)
    finally:
        r.stop()


def test_mouse(T):
    r, k, q, undo = begin()
    try:
        f = lambda c: float(q(c))
        v = f('r.GetMediaTrackInfo_Value(t,"D_VOL")')
        k.drag(40, 880, 40, 838)
        T.until("fader", lambda: f('r.GetMediaTrackInfo_Value(t,"D_VOL")') > v)
        T.until("one undo step", lambda: undo() == "Adjust track volume", lambda: undo())
        r.lua("reaper.Undo_DoUndo2(0)")
        time.sleep(0.4)
        T.until(
            "undo of the fader", lambda: abs(f('r.GetMediaTrackInfo_Value(t,"D_VOL")') - v) < 1e-6
        )
        double(k, 39, 818)
        [k.press(c) for c in ("minus", "1", "2", "enter")]
        time.sleep(0.3)
        T.until(
            "volume typed",
            lambda: abs(f('r.GetMediaTrackInfo_Value(t,"D_VOL")') - 10 ** (-12 / 20)) < 1e-3,
        )
        for n, x, y, key in (
            ("mute", 39, 1032, "B_MUTE"),
            ("solo", 76, 1032, "I_SOLO"),
            ("record", 67, 1010, "I_RECARM"),
        ):
            a = f(f'r.GetMediaTrackInfo_Value(t,"{key}")')
            k.click(x, y)
            b = f(f'r.GetMediaTrackInfo_Value(t,"{key}")')
            k.click(x, y)
            T.check(n, a == 0 and b > 0 and f(f'r.GetMediaTrackInfo_Value(t,"{key}")') == 0, (a, b))
        a = f('r.GetMediaTrackInfo_Value(t,"D_PAN")')
        k.drag(57, 782, 57, 763)
        T.until("pan", lambda: f('r.GetMediaTrackInfo_Value(t,"D_PAN")') > a)
        k.drag(57, 782, 57, 782, ("alt",))
        T.until("Alt-click: middle", lambda: abs(f('r.GetMediaTrackInfo_Value(t,"D_PAN")')) < 1e-6)
        r.lua("reaper.SetMediaItemSelected(reaper.GetTrackMediaItem(reaper.GetTrack(0,2),1),true)")
        time.sleep(0.3)
        k.drag(165, 279, 165, 259)
        T.until(
            "transpose",
            lambda: (
                f('r.GetMediaItemTakeInfo_Value(tk,"D_PITCH")') == 3
                and undo() == "ReaPertino: Transpose regions"
            ),
            lambda: (q('r.GetMediaItemTakeInfo_Value(tk,"D_PITCH")'), undo()),
        )
        double(k, 165, 279)
        [k.press(c) for c in ("minus", "7", "enter")]
        time.sleep(0.3)
        T.until("number typed", lambda: f('r.GetMediaItemTakeInfo_Value(tk,"D_PITCH")') == -7)
        double(k, 165, 279)
        [k.press(c) for c in ("5", "escape")]
        time.sleep(0.3)
        T.check(
            "Escape keeps the old number", f('r.GetMediaItemTakeInfo_Value(tk,"D_PITCH")') == -7
        )
        k.click(100, 374)
        time.sleep(0.3)
        k.click(208, 404)
        T.until("region mute", lambda: f('r.GetMediaItemInfo_Value(it,"B_MUTE")') == 1)
        k.click(208, 404)
        k.click(100, 374)
        time.sleep(0.3)
        k.click(182, 188)
        time.sleep(0.3)
        k.click(145, 235)
        time.sleep(0.3)
        T.until(
            "region color",
            lambda: (
                f('r.GetMediaItemInfo_Value(it,"I_CUSTOMCOLOR")') != 0
                and undo() == "ReaPertino: Region color"
            ),
            lambda: undo(),
        )
        double(k, 57, 1060)
        [k.press(c) for c in ("shift+n", "e", "u", "x", "backspace", "left", "a", "enter")]
        time.sleep(0.4)
        T.until(
            "track renamed",
            lambda: "Neau" == q("({r.GetTrackName(t)})[2]"),
            lambda: q("({r.GetTrackName(t)})[2]"),
        )
        k.press("space")
        time.sleep(0.3)
        T.until(
            "Space plays after a click in the panel",
            lambda: int(r.lua("return reaper.GetPlayState()")) == 1,
        )
        k.press("space")
    finally:
        r.stop()


def test_slots(T):
    r, k, q, undo = begin()
    try:
        fx = lambda n="t": q(
            '(function() local o={} for i=0,r.TrackFX_GetCount(%s)-1 do local _,x=r.TrackFX_GetFXName(%s,i,"") o[#o+1]=x:match(": (%%w+)")..(r.TrackFX_GetEnabled(%s,i) and "" or "-") end return table.concat(o," ") end)()'
            % (n, n, n)
        )
        k.click(28, 594)
        T.until(
            "power button",
            lambda: fx() == "ReaEQ- ReaDelay" and undo() == "ReaPertino: Bypass plug-in on/off",
            lambda: (fx(), undo()),
        )
        k.click(28, 594)
        k.click(57, 594)
        time.sleep(0.5)
        T.until(
            "click opens the plug-in", lambda: q("r.TrackFX_GetFloatingWindow(t,0)~=nil") == "true"
        )
        k.click(57, 594)
        time.sleep(0.3)
        T.until("... and closes it", lambda: q("r.TrackFX_GetFloatingWindow(t,0)~=nil") == "false")
        k.drag(57, 594, 57, 620)
        time.sleep(0.3)
        T.until("plug-in moved down", lambda: fx() == "ReaDelay ReaEQ", lambda: fx())
        k.drag(57, 615, 172, 594)
        time.sleep(0.3)
        T.until(
            "... to the output",
            lambda: fx() == "ReaDelay" and fx("m") == "ReaEQ",
            lambda: (fx(), fx("m")),
        )
        r.lua("reaper.Undo_DoUndo2(0)")
        time.sleep(0.4)
        T.until("undo", lambda: fx() == "ReaDelay ReaEQ" and fx("m") == "", lambda: (fx(), fx("m")))
        k.drag(57, 615, 172, 594, ("alt",))
        time.sleep(0.3)
        T.until(
            "Alt copies",
            lambda: fx() == "ReaDelay ReaEQ" and fx("m") == "ReaEQ",
            lambda: (fx(), fx("m")),
        )
        v = float(q('r.GetTrackSendInfo_Value(t,0,0,"D_VOL")'))
        k.drag(85, 655, 85, 680)
        T.until("send level", lambda: float(q('r.GetTrackSendInfo_Value(t,0,0,"D_VOL")')) < v)
        k.click(100, 341)
        time.sleep(0.3)
        k.click(190, 371)
        time.sleep(0.4)
        for _ in range(6):
            k.press("down")
        k.press("enter")
        time.sleep(0.4)
        T.until(
            "quantize by menu",
            lambda: (
                ";0.25;50;100;0;"
                in q(
                    '({r.GetSetMediaItemTakeInfo_String(tk,"P_EXT:reapertino_quantize","",false)})[2]'
                )
                and undo() == "ReaPertino: Quantize regions"
            ),
            lambda: undo(),
        )
        k.click(100, 341)
        time.sleep(0.3)
        # insert a plug-in from the menu that has a submenu inside a submenu in front of it
        n = int(float(q("r.TrackFX_GetCount(t)")))
        k.click(57, 631)
        time.sleep(0.4)
        k.move(78, 759)
        time.sleep(0.5)
        k.click(238, 769)
        time.sleep(0.5)
        T.until(
            "plug-in from the menu",
            lambda: (
                int(float(q("r.TrackFX_GetCount(t)"))) == n + 1
                and undo().startswith("ReaPertino: Insert ")
            ),
            lambda: (fx(), undo()),
        )
        # a frozen track: nothing may change its plug-ins, unfreezing would double them
        r.lua('reaper.Main_OnCommand(reaper.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
        time.sleep(0.5)
        r.lua(
            LUA
            + 'dofile("'
            + ROOT
            + '/scripts/reapertino_plugins.lua").save(t,"Kept") for i=r.TrackFX_GetCount(t)-1,0,-1 do r.TrackFX_Delete(t,i) end for i=r.TrackFX_GetCount(m)-1,0,-1 do r.TrackFX_Delete(m,i) end r.TrackFX_AddByName(t,"ReaDelay",false,-1) r.TrackFX_AddByName(m,"ReaComp",false,-1) r.SetOnlyTrackSelected(t) r.Main_OnCommand(41223,0)'
        )
        time.sleep(1)
        r.lua(LUA + 'r.TrackFX_AddByName(t,"ReaEQ",false,-1) r.SetOnlyTrackSelected(t)')
        time.sleep(0.6)
        both = lambda: (fx(), fx("m"), undo())
        a = both()
        T.check(
            "one plug-in on the frozen track",
            q('r.GetMediaTrackInfo_Value(t,"I_FREEZECOUNT")') == "1.0"
            and a[:2] == ("ReaEQ", "ReaComp"),
            a,
        )

        def menu(x, y, *keys):
            k.click(x, y)
            time.sleep(0.4)
            [k.press(c) for c in keys]
            k.press("enter")
            time.sleep(0.5)

        menu(86, 615, "down")
        T.check("frozen: No Plug-in", both() == a, both())
        k.press("escape")
        k.click(57, 631)
        time.sleep(0.4)
        k.move(78, 759)
        time.sleep(0.5)
        k.click(238, 769)
        time.sleep(0.5)
        T.check("frozen: insert from the menu", both() == a, both())
        for n, key in (("load a setting", "down"), ("Reset Channel Strip", "up")):
            menu(57, 481, key)
            T.check("frozen: " + n, both() == a, both())
        k.drag(57, 615, 172, 631)
        time.sleep(0.4)
        T.check("frozen: moved away", both() == a, both())
        k.drag(172, 615, 57, 631)
        time.sleep(0.4)
        T.check("frozen: moved here", both() == a, both())
        k.drag(172, 615, 57, 631, ("alt",))
        time.sleep(0.4)
        T.check("frozen: copied here", both() == a, both())
        k.drag(57, 615, 172, 631, ("alt",))
        time.sleep(0.4)
        T.until(
            "a copy from it is allowed",
            lambda: fx() == "ReaEQ" and sorted(fx("m").split()) == ["ReaComp", "ReaEQ"],
            lambda: both(),
        )
    finally:
        r.stop()


def test_places(T):
    """what the inspector does with plug-ins leaves no gap in the mixer, see reapertino_mixer_slots.lua"""
    from test_mixer_slots import in_order

    r, k, q, undo = begin()
    # the first Audio FX of the track and of the output
    FIRST = (57, 594)
    OUTPUT = (172, 594)
    try:

        def places(n="t"):
            o = q(
                '(function() local o={} for i=0,r.TrackFX_GetCount(%s)-1 do local _,x=r.TrackFX_GetFXName(%s,i,"") local _,s=r.TrackFX_GetNamedConfigParm(%s,i,"chain_index_to_slot") o[#o+1]=x:match(": (%%w+)").."@"..s end return table.concat(o," ") end)()'
                % (n, n, n)
            )
            return in_order(o)

        def is_now(what, step, track, output=""):
            track, output = in_order(track), in_order(output)
            T.until(
                what,
                lambda: (places(), places("m"), undo()) == (track, output, "ReaPertino: " + step),
                lambda: (places(), places("m"), undo()),
            )

        r.lua(
            LUA
            + 'r.SetOnlyTrackSelected(t) for i=r.TrackFX_GetCount(t)-1,0,-1 do r.TrackFX_Delete(t,i) end for _,n in ipairs{"JS: MIDI Arpeggiator","ReaSynth","ReaEQ","ReaDelay"} do r.TrackFX_AddByName(t,n,false,-1) end r.TrackFX_SetNamedConfigParm(t,2,"slot_hint","4") r.Undo_OnStateChangeEx2(0,"gap",-1,-1)'
        )
        time.sleep(0.8)
        with_gap = in_order("MIDI@0 ReaSynth@1 ReaEQ@4 ReaDelay@5")
        T.check("there is a gap at first", places() == with_gap, places())
        k.drag(*FIRST, 57, 620)
        is_now("moved down", "Move plug-in", "MIDI@0 ReaSynth@1 ReaDelay@2 ReaEQ@3")
        r.lua("reaper.Undo_DoUndo2(0)")
        T.until("one Undo", lambda: (places(), undo()) == (with_gap, "gap"), lambda: places())
        time.sleep(0.4)
        k.drag(*FIRST, *OUTPUT)
        is_now("to the output", "Move plug-in", "MIDI@0 ReaSynth@1 ReaDelay@2", "ReaEQ@0")
        time.sleep(0.4)
        # one Audio FX less: everything above the list stands one row lower
        k.drag(57, 527 + 21, 57, 594 + 21)
        is_now(
            "the MIDI effect behind the instrument: its slot stays free",
            "Move plug-in",
            "ReaSynth@1 ReaDelay@2 MIDI@3",
            "ReaEQ@0",
        )
        time.sleep(0.4)
        k.click(57, 538)  # the slot is empty, so it stands close to the instrument
        time.sleep(0.5)
        k.press("down")
        k.press("enter")
        T.until(
            "a new MIDI effect takes it",
            lambda: (
                places().endswith(in_order("@0 ReaSynth@1 ReaDelay@2 MIDI@3"))
                and "Insert" in undo()
            ),
            lambda: (places(), undo()),
        )
    finally:
        r.stop()


def test_odd(T):
    r = installed()
    r.start()
    r.close_about()
    time.sleep(1.5)
    k = Keys(r.d, r)
    try:
        L = lambda c: r.lua("local r=reaper " + c)
        on = lambda: int(r.lua("return " + panel())) == 1

        def alive(n):
            time.sleep(0.4)
            r.rounds()
            wait(on)
            T.check(n, on() and "ReaScript" not in r.windows(), r.windows())

        alive("empty project")
        r.scene()
        L("r.SetOnlyTrackSelected(r.GetTrack(0,4))")
        alive("track in a stack")
        L(
            "for i=0,r.CountTracks(0)-1 do r.SetTrackSelected(r.GetTrack(0,i),false) end r.SetTrackSelected(r.GetMasterTrack(0),true)"
        )
        alive("master")
        L(
            "r.SetOnlyTrackSelected(r.GetTrack(0,11)) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,11),0),true)"
        )
        alive("audio region")
        L("r.SelectAllMediaItems(0,true)")
        alive("audio and MIDI")
        L(
            'r.SelectAllMediaItems(0,false) for i=0,3 do r.SetMediaItemSelected(r.GetTrackMediaItem(r.GetTrack(0,i==3 and 4 or i),0),true) end r.SetMediaItemTakeInfo_Value(r.GetActiveTake(r.GetSelectedMediaItem(0,1)),"D_PITCH",4)'
        )
        alive("several regions")
        k.drag(165, 279, 165, 253)
        p = L(
            'local o={} for i=0,3 do o[#o+1]=string.format("%d",r.GetMediaItemTakeInfo_Value(r.GetActiveTake(r.GetSelectedMediaItem(0,i)),"D_PITCH")//1) end return table.concat(o," ")'
        )
        T.check("regions keep their distance", p == "4 8 4 4", p)
        L(
            'local t=r.GetTrack(0,2) r.SetOnlyTrackSelected(t) r.TrackFX_AddByName(t,"ReaSynth",false,-1) for i=1,12 do r.TrackFX_AddByName(t,"ReaComp",false,-1) end for i=4,8 do r.CreateTrackSend(t,r.GetTrack(0,i)) end'
        )
        k.click(100, 424)
        alive("many plug-ins and sends")
        k.move(40, 880)
        k.button(1, 1)
        k.move(40, 858)
        time.sleep(0.2)
        L("r.DeleteTrack(r.GetTrack(0,2))")
        time.sleep(0.2)
        k.move(40, 838)
        time.sleep(0.2)
        k.button(1, 0)
        alive("track deleted while its fader is held")
        # nothing selected: both panels say so, none shows another track
        L(
            'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0) for i=0,r.CountTracks(0)-1 do r.SetTrackSelected(r.GetTrack(0,i),false) end r.SetTrackSelected(r.GetMasterTrack(0),false) r.SelectAllMediaItems(0,false)'
        )
        alive("no track selected")
        v = L(
            'local o="" for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) o=o..r.GetMediaTrackInfo_Value(t,"B_MUTE")..r.GetMediaTrackInfo_Value(t,"D_VOL") end return o'
        )
        u = L("return r.Undo_CanUndo2(0)")
        for y in (1032, 1010, 900, 818, 594, 504):
            k.click(39, y)
        T.check(
            "clicks at the empty strip change no track",
            v
            == L(
                'local o="" for i=0,r.CountTracks(0)-1 do local t=r.GetTrack(0,i) o=o..r.GetMediaTrackInfo_Value(t,"B_MUTE")..r.GetMediaTrackInfo_Value(t,"D_VOL") end return o'
            )
            and L("return r.Undo_CanUndo2(0)") == u,
            L("return r.Undo_CanUndo2(0)"),
        )
        L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_LIBRARY"),0)')
        time.sleep(0.5)
        L("r.Main_OnCommand(40859,0)")
        alive("new project tab")
        L("r.InsertTrackAtIndex(0,true) r.SetOnlyTrackSelected(r.GetTrack(0,0))")
        alive("its first track")
        L("r.Main_OnCommand(40861,0)")
        alive("back to the first tab")
        for w, h in ((244, 700), (180, 420), (120, 200), (90, 90)):
            L(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0)')
            wait(lambda: not on())
            time.sleep(0.6)
            L(
                f'r.SetExtState("ReaPertino","place_inspector","0 {w} {h} 500 100",true) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0)'
            )
            time.sleep(0.5)
            alive(f"own window of {w}x{h}")
    finally:
        r.stop()


def test_quantize(T):
    with lab(sws=True) as r:
        D = 'local function D() local o={} local _,n=r.MIDI_CountEvts(TK) for i=0,n-1 do local _,_,_,a,b,c,p,v=r.MIDI_GetNote(TK,i) o[#o+1]=string.format("%d %d %d %d %d",p,c,v,math.floor(a),math.floor(b)) end table.sort(o) return table.concat(o,"|") end return D()'
        L = lambda c: r.lua(
            'local r=reaper local Q=dofile("'
            + ROOT
            + '/scripts/reapertino_region_quantize.lua") '
            + c
        )
        grid = lambda d: [int(x.split()[3]) for x in d.split("|")]
        # 64 random notes in few pitches, so that many overlap
        r.lua("""local r=reaper r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) local it=r.CreateNewMIDIItemInProj(t,2,10) IT=it TK=r.GetActiveTake(it) math.randomseed(5)
          for i=0,63 do local a=math.random(0,14000) r.MIDI_InsertNote(TK,false,false,a,a+math.random(100,900),i%3,40+i%9,60+i%60,true) end r.MIDI_Sort(TK)""")
        d0 = L(D)
        L("Q.set(TK,{grid=.25})")
        d1 = L(D)
        T.check("1/16: all on the grid", all(a % 240 == 0 for a in grid(d1)))
        T.check(
            "same notes and velocities",
            sorted(x.split()[:3] for x in d0.split("|"))
            == sorted(x.split()[:3] for x in d1.split("|")),
        )
        L("Q.set(TK,{grid=1})")
        d = L(D)
        L("Q.set(TK,{grid=0})")
        T.check("Off brings everything back", L(D) == d0)
        L("Q.set(TK,{grid=1})")
        T.check("the way does not matter", L(D) == d)
        L("Q.set(TK,{grid=.5,swing=66})")
        s = grid(L(D))
        T.check(
            "swing", all(a % 960 in (0, round(960 * 0.66)) for a in s) and any(a % 960 for a in s)
        )
        L("Q.set(TK,{grid=0,strength=100,swing=50})")
        T.check(
            "back again, nothing remembered",
            L(D) == d0
            and L(
                'return ({r.GetSetMediaItemTakeInfo_String(TK,"P_EXT:reapertino_quantize","",false)})[2]'
            )
            == "",
        )
        L("Q.set(TK,{delay=30})")
        T.check("delay", sum(grid(L(D))) - sum(grid(d0)) == 30 * 64)
        L("Q.set(TK,{delay=-5000})")
        L("Q.set(TK,{delay=0})")
        T.check("delay back", L(D) == d0)
        L("Q.set(TK,{grid=1})")
        L(
            "for i=0,63 do local _,s,m,a,b,c,p,v=r.MIDI_GetNote(TK,i) if v==77 then r.MIDI_SetNote(TK,i,nil,nil,a+77,b+77,nil,nil,nil,false) break end end"
        )
        L("Q.set(TK,{grid=0})")
        n = len(set(L(D).split("|")) ^ set(d0.split("|")))
        T.check("an edited note keeps its new place, the others come back", n <= 4, n)
        L(
            'r.MIDI_InsertCC(TK,false,false,500,0xB0,0,1,60) r.MIDI_InsertCC(TK,false,false,900,0xB0,0,1,90) r.MIDI_SetCCShape(TK,0,5,.4,false) r.MIDI_InsertTextSysexEvt(TK,false,false,700,1,"hello") r.MIDI_Sort(TK)'
        )
        cc = 'local o={} local _,_,n,x=r.MIDI_CountEvts(TK) for i=0,n-1 do local _,_,_,p,_,_,a,b=r.MIDI_GetCC(TK,i) local _,s,z=r.MIDI_GetCCShape(TK,i) o[#o+1]=p.." "..a.." "..b.." "..s.." "..string.format("%.2f",z) end for i=0,x-1 do local _,_,_,p,y,m=r.MIDI_GetTextSysexEvt(TK,i) o[#o+1]=p.." "..y.." "..m end return table.concat(o,"|").." "..r.GetMediaSourceLength(r.GetMediaItemTake_Source(TK))'
        c0 = L(cc)
        L("Q.set(TK,{grid=1})")
        T.check("controllers, curves, texts and length stay", L(cc) == c0, (c0, L(cc)))
        L("Q.set(TK,{grid=0})")
        T.check("... also on the way back", L(cc) == c0)
        # 7/8 at 97 bpm, 5000 notes
        r.lua("""local r=reaper r.SetTempoTimeSigMarker(0,-1,-1,1,0,97,7,8,false) r.UpdateTimeline() local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),20,200) TK=r.GetActiveTake(it)
          local e={string.pack('<i4Bs4',13,0,string.char(0x90,40,80))} for i=0,4999 do e[#e+1]=string.pack('<i4Bs4',50,0,string.char(0x80,40+i%50,0)) e[#e+1]=string.pack('<i4Bs4',11,0,string.char(0x90,40+(i+1)%50,80)) end
          e[#e+1]=string.pack('<i4Bs4',50,0,string.char(0x80,40,0)) e[#e+1]=string.pack('<i4Bs4',9000,0,string.char(0xB0,123,0)) r.MIDI_SetAllEvts(TK,table.concat(e)) r.MIDI_Sort(TK)""")
        # the best of five: every change of the grid moves all notes again, a busy machine does not
        # count
        d3 = L(D)
        ms = float(
            L(
                "local b=1e9 for i=1,5 do local t=r.time_precise() Q.set(TK,{grid=i%2==1 and .25 or .125}) b=math.min(b,r.time_precise()-t) end return b*1000"
            )
        )
        T.check("5000 notes take less than a second", ms < 1000, ms)
        # selected and muted notes among overlapping ones: REAPER takes only an end with the same flags
        L(
            """TK=nil local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),400,420) TK=r.GetActiveTake(it) math.randomseed(11) for i=0,299 do local a=math.random(0,30000) r.MIDI_InsertNote(TK,math.random()<.5,math.random()<.5,a,a+math.random(60,1500),i%2,40+i%7,60+i%60,true) end r.MIDI_Sort(TK)"""
        )
        f0 = L(D)
        [L("Q.set(TK,{grid=%s})" % g) for g in (".25", "1", ".5", "0")]
        n = len(set(L(D).split("|")) ^ set(f0.split("|")))
        T.check("selected and muted notes: Off brings everything back", n == 0, n)
        L(
            "for i=1,3 do r.DeleteTrackMediaItem(r.GetTrack(0,0),r.GetMediaItemTake_Item(TK)) break end TK=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),r.CountTrackMediaItems(r.GetTrack(0,0))-1))"
        )
        n = L(
            "local bad=0 local _,n=r.MIDI_CountEvts(TK) for i=1,n-1,7 do local _,_,_,a=r.MIDI_GetNote(TK,i) local q=r.MIDI_GetProjQNFromPPQPos(TK,a) local _,b=r.TimeMap_QNToMeasures(0,q+1e-4) local x=(q-b)/.25 if math.abs(x-math.floor(x+.5))>.02 then bad=bad+1 end end return bad"
        )
        T.check("7/8: counted from the bar", n == "0", n)
        L("Q.set(TK,{grid=0})")
        T.check("7/8 back", L(D) == d3)


# found by the review of December 24th
# ------------------------------------------------------------------------------------------------------
def test_values(T):
    """what is typed or dragged reaches the right thing, once, with an undo step"""
    r, k, q, undo = begin()
    try:
        L = lambda c: r.lua(LUA + c)
        act = lambda n: (L(f"r.Main_OnCommand({n},0)"), time.sleep(0.4))
        L('r.Undo_OnStateChangeEx2(0,"scene",-1,-1)')
        pitch = lambda: L(
            'local o={} for i=0,r.CountTrackMediaItems(t)-1 do local x=r.GetActiveTake(r.GetTrackMediaItem(t,i)) o[#o+1]=x and string.format("%d",r.GetMediaItemTakeInfo_Value(x,"D_PITCH")//1) or "-" end return table.concat(o," ")'
        )
        names = lambda: L(
            'local o={} for i=0,2 do o[#o+1]=r.GetTakeName(r.GetActiveTake(r.GetTrackMediaItem(t,i))) end return table.concat(o,"|")'
        )
        f = lambda c: float(q(c))
        vol = 'r.GetMediaTrackInfo_Value(t,"D_VOL")'
        send = 'r.GetTrackSendInfo_Value(t,0,0,"D_VOL")'
        v = q(vol)
        double(k, 39, 818)
        k.press("enter")
        time.sleep(0.3)
        T.check(
            "typing without a change: value not rounded, no undo step",
            q(vol) == v and undo() == "scene",
            (v, q(vol), undo()),
        )
        double(k, 165, 279)
        k.press("5")
        k.click(1050, 300)
        time.sleep(0.5)
        T.until(
            "typed number counts for its region when another one is clicked",
            lambda: pitch() == "0 5 0",
            lambda: pitch(),
        )
        for n, x, y, key in (
            ("mute", 39, 1032, "B_MUTE"),
            ("solo", 76, 1032, "I_SOLO"),
            ("record", 67, 1010, "I_RECARM"),
            ("monitor", 84, 1010, "I_RECMON"),
        ):
            g = f'r.GetMediaTrackInfo_Value(t,"{key}")'
            a = q(g)
            k.click(x, y)
            time.sleep(0.3)
            b = q(g)
            u = undo()
            act(40029)
            c = q(g)
            act(40030)
            T.check(
                n + ": undo and redo",
                a != b and a == c and q(g) == b and "on/off" in u,
                (a, b, c, q(g), u),
            )
            act(40029)
        k.drag(85, 655, 85, 684)
        a = f(send)
        k.drag(85, 655, 85, 655, ("alt",))
        T.until(
            "send: Alt-click is 0 dB",
            lambda: a < 0.9 and abs(f(send) - 1) < 1e-6,
            lambda: (a, f(send)),
        )
        double(k, 85, 655)
        time.sleep(0.5)
        [k.press(c) for c in ("minus", "7", "comma", "5", "enter")]
        time.sleep(0.4)
        T.until(
            "send level typed with a comma",
            lambda: abs(f(send) - 10 ** (-7.5 / 20)) < 1e-3,
            lambda: f(send),
        )
        L(
            "r.SetOnlyTrackSelected(m) r.Main_OnCommand(40406,0) r.SetTrackAutomationMode(m,4) r.SetOnlyTrackSelected(t) r.Main_OnCommand(1007,0)"
        )
        time.sleep(0.5)
        k.drag(155, 900, 155, 874)
        act(1016)
        T.until(
            "the output fader writes automation",
            lambda: (
                f('r.CountEnvelopePoints(r.GetTrackEnvelopeByName(m,"Volume"))') > 2
                and abs(f('r.GetMediaTrackInfo_Value(m,"D_VOL")') - 1) < 1e-6
            ),
            lambda: q('r.CountEnvelopePoints(r.GetTrackEnvelopeByName(m,"Volume"))'),
        )
        L("r.SetTrackAutomationMode(m,0)")
        L(
            "r.SelectAllMediaItems(0,false) for i=0,2 do r.SetMediaItemSelected(r.GetTrackMediaItem(t,i),true) end"
        )
        time.sleep(0.4)
        a = names()
        double(k, 120, 122)
        time.sleep(0.2)
        k.click(10, 770)
        time.sleep(0.3)
        T.check(
            "several regions: a click beside the name line keeps the names", names() == a, names()
        )
        T.check(
            "the region part stays open",
            r.lua('return reaper.GetExtState("ReaPertino","inspector_region")') != "0",
        )
        p = pitch()
        L(
            'local e=r.AddMediaItemToTrack(t) r.SetMediaItemInfo_Value(e,"D_POSITION",15) r.SetMediaItemInfo_Value(e,"D_LENGTH",1) r.SetMediaItemSelected(e,true)'
        )
        time.sleep(0.4)
        k.drag(165, 219, 165, 199)
        T.until(
            "an empty region among them",
            lambda: pitch() == "3 8 - 3" and undo() == "ReaPertino: Transpose regions",
            lambda: (p, pitch(), undo()),
        )
        L(
            "r.PreventUIRefresh(1) for n=0,599 do r.SetMediaItemSelected(r.CreateNewMIDIItemInProj(r.GetTrack(0,0),40+n*4,44+n*4),true) end r.PreventUIRefresh(-1) r.DeleteTrackMediaItem(t,r.GetTrackMediaItem(t,2))"
        )
        time.sleep(0.6)
        k.drag(165, 279, 165, 259)
        n = L(
            'local c=0 for i=0,r.CountTrackMediaItems(r.GetTrack(0,0))-1 do if r.GetMediaItemTakeInfo_Value(r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),i)),"D_PITCH")==3 then c=c+1 end end return c'
        )
        T.check("more than 500 regions: all of them", n == "600", n)
        L(
            'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetTrackMediaItem(t,0),true) local i=r.GetSelectedMediaItem(0,0) r.SetMediaItemInfo_Value(i,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(i,"D_LENGTH",7)'
        )
        time.sleep(0.4)
        k.click(100, 374)
        time.sleep(0.4)
        k.click(208, 434)
        time.sleep(0.3)
        T.until(
            "Loop off after the end was pulled",
            lambda: q('r.GetMediaItemInfo_Value(it,"D_LENGTH")') == "6.0",
            lambda: q('r.GetMediaItemInfo_Value(it,"D_LENGTH")'),
        )
        # one pass of a loop that begins in its middle, as after a split or with its left edge moved
        lp = lambda off, le, rate=1: (
            L(
                f'local x=r.GetActiveTake(it) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) r.GetSetMediaItemInfo_String(it,"P_EXT:reapertino_loop","",true) r.SetMediaItemTakeInfo_Value(x,"D_PLAYRATE",{rate}) r.SetMediaItemTakeInfo_Value(x,"D_STARTOFFS",{off}) r.SetMediaItemInfo_Value(it,"D_LENGTH",{le}) r.UpdateArrange()'
            ),
            time.sleep(0.4),
            k.click(208, 434),
            time.sleep(0.4),
            float(q('r.GetMediaItemInfo_Value(it,"D_LENGTH")')),
        )[-1]
        src = float(q("(r.GetMediaSourceLength(r.GetMediaItemTake_Source(tk)))"))
        qn = float(q("({r.GetMediaSourceLength(r.GetMediaItemTake_Source(tk))})[2] and .5 or 1"))
        src = src * qn
        for off, want in (
            (0, src),
            (src - 0.01, src + 0.01),
            (src - 0.25, src + 0.25),
            (0.1, src - 0.1),
            (src * 1.5, src * 0.5),
        ):
            a = lp(off, src * 4)
            T.check(
                f"Loop off, {off:g} s into a pass of {src:g} s", abs(a - want) < 0.02, (a, want)
            )
        L(
            'local x=r.GetActiveTake(it) r.SetMediaItemTakeInfo_Value(x,"D_STARTOFFS",0) r.SetMediaItemInfo_Value(it,"D_LENGTH",6) r.UpdateArrange()'
        )
        time.sleep(0.3)
        k.click(100, 374)
        time.sleep(0.4)
        # pulled and brought back to where it was: nothing happened
        L('r.Undo_OnStateChangeEx2(0,"still",-1,-1)')
        a = pitch()
        k.move(165, 279)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.2)
        for y in (273, 263, 253, 267, 279):
            k.move(165, y)
            time.sleep(0.1)
        k.button(1, 0)
        time.sleep(0.4)
        T.check(
            "pulled back to the old number: no undo step",
            pitch() == a and undo() == "still",
            (a, pitch(), undo()),
        )
        # quantize the same grid again after a note was added
        k.click(100, 341)
        time.sleep(0.4)
        n4 = lambda: (
            [k.click(190, 371), time.sleep(0.4)]
            + [k.press("down") for _ in range(4)]
            + [k.press("enter"), time.sleep(0.5)]
        )
        n4()
        L("local x=r.GetActiveTake(it) r.MIDI_InsertNote(x,false,false,1000,1200,0,99,90,false)")
        time.sleep(0.3)
        n4()
        a = L(
            "local x=r.GetActiveTake(it) local _,n=r.MIDI_CountEvts(x) for i=0,n-1 do local _,_,_,a,_,_,p=r.MIDI_GetNote(x,i) if p==99 then return a end end"
        )
        T.check("the same grid from the menu takes the new note", a == "960.0", a)
        k.click(100, 341)
        # the track part: a delay that REAPER keeps in samples
        L(
            'r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it),"P_EXT:reapertino_quantize","",true) r.SetMediaTrackInfo_Value(t,"I_PLAY_OFFSET_FLAG",2) r.SetMediaTrackInfo_Value(t,"D_PLAY_OFFSET",4410)'
        )
        k.click(120, 424)
        time.sleep(0.6)
        k.drag(182, 585, 182, 565)
        time.sleep(0.3)
        a = (
            q('r.GetMediaTrackInfo_Value(t,"I_PLAY_OFFSET_FLAG")'),
            f('r.GetMediaTrackInfo_Value(t,"D_PLAY_OFFSET")'),
        )
        T.check(
            "track delay kept in samples goes on from its value",
            a[0] == "0.0" and 0.1 < a[1] < 0.15,
            a,
        )
        k.click(120, 424)
        time.sleep(0.4)
        # record arm by selection, as our New Track commands set it
        L(
            'r.SetMediaTrackInfo_Value(t,"I_RECARM",1) r.SetMediaTrackInfo_Value(t,"B_AUTO_RECARM",1)'
        )
        time.sleep(0.4)
        k.click(67, 1010)
        time.sleep(0.3)
        a = (
            q('r.GetMediaTrackInfo_Value(t,"I_RECARM")'),
            q('r.GetMediaTrackInfo_Value(t,"B_AUTO_RECARM")'),
        )
        k.click(67, 1010)
        time.sleep(0.3)
        b = q('r.GetMediaTrackInfo_Value(t,"I_RECARM")')
        T.check(
            "R on a track that arms itself: off and on, as the R of REAPER",
            a == ("0.0", "0.0") and b == "1.0",
            (a, b),
        )
        k.click(67, 1010)
        k.click(182, 188)
        time.sleep(0.3)
        L(
            'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(r.GetTrackMediaItem(t,1),true) r.Undo_OnStateChangeEx2(0,"other",-1,-1)'
        )
        time.sleep(0.4)
        k.click(145, 235)
        time.sleep(0.3)
        T.check(
            "colours close when another region is selected",
            undo() != "ReaPertino: Region color",
            undo(),
        )
        # the curve of a fade: only audio regions have this part
        au = "local a for i=0,r.CountMediaItems(0)-1 do local x=r.GetMediaItem(0,i) if not r.TakeIsMIDI(r.GetActiveTake(x)) then a=x break end end "
        L(
            au
            + 'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(a,true) r.SetOnlyTrackSelected(r.GetMediaItem_Track(a)) r.SetMediaItemInfo_Value(a,"D_FADEINLEN",.5) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"fade",-1,-1)'
        )
        time.sleep(0.6)
        k.click(100, 342)
        time.sleep(0.6)
        k.drag(165, 402, 165, 372)
        time.sleep(0.4)
        c = lambda: float(L(au + 'return r.GetMediaItemInfo_Value(a,"D_FADEINDIR")'))
        a = (c(), undo())
        L("r.Undo_DoUndo2(0)")
        T.check(
            "curve of a fade: one step, and Undo",
            a[0] > 0.05 and a[1] == "ReaPertino: Fade In curve" and abs(c()) < 1e-6,
            (a, c()),
        )
    finally:
        r.stop()


def test_pieces(T):
    """quantize memory after a split, for pooled regions and at the edges of the source"""
    with lab(sws=True) as r:
        L = lambda c: r.lua(
            '''local r=reaper local Q=dofile("'''
            + ROOT
            + """/scripts/reapertino_region_quantize.lua") if r.CountTracks(0)==0 then r.InsertTrackAtIndex(0,true) end local t=r.GetTrack(0,0)
          local function mk(a,b) local i=r.CreateNewMIDIItemInProj(t,a,b) return i,r.GetActiveTake(i) end local function add(x,a,b,p) r.MIDI_InsertNote(x,false,false,a,b,0,p,90) end local function len(x) return (r.GetMediaSourceLength(r.GetMediaItemTake_Source(x))) end
          local function notes(x) local o={} local _,n=r.MIDI_CountEvts(x) for i=0,n-1 do local _,_,_,a,b,_,p=r.MIDI_GetNote(x,i) o[#o+1]=string.format("%d:%d-%d",p,math.floor(a+.5),math.floor(b+.5)) end return table.concat(o," ") end """
            + c
        )
        a = L(
            'local i,x=mk(0,4) for n=0,7 do add(x,n*960+37,n*960+500,42) end Q.set(x,{grid=.5}) local j=r.SplitMediaItem(i,1) local h=r.SplitMediaItem(j,2.5) local o={} for _,z in ipairs{i,j,h} do local y=r.GetActiveTake(z) Q.set(y,{grid=0}) o[#o+1]=notes(y) end return table.concat(o," | ")'
        )
        T.check(
            "Off after two splits, same note everywhere",
            a
            == "42:37-500 42:997-1460 | 42:37-500 42:997-1460 42:1957-2420 | 42:37-500 42:997-1460 42:1957-2420",
            a,
        )
        a = L("""local i,x=mk(10,14) for n=0,3 do add(x,n*960+37,n*960+500,60+n) end local n0=notes(x) r.SetMediaItemSelected(i,true) r.SetOnlyTrackSelected(t) r.SetCursorContext(1,nil) r.Main_OnCommand(40698,0) r.SetEditCurPos(16.2,false,false) r.Main_OnCommand(41072,0)
          local y=r.GetActiveTake(r.GetSelectedMediaItem(0,0)) if x==y then return "no copy" end Q.set(x,{grid=.5}) local g=Q.get(y).grid Q.set(y,{grid=1}) Q.set(x,{grid=0}) return tostring(g==.5 and notes(x)==n0 and notes(y)==n0 and Q.get(y).grid==0)""")
        T.check("pooled regions share the memory", a == "true", a)
        a = L(
            """local i,x=mk(20,24) add(x,0,900,60) add(x,7000,7680,62) local n0,l0=notes(x),len(x) local o={} for _,v in ipairs{{delay=480},{delay=-480},{delay=0,grid=.5},{grid=4,swing=70},{grid=0,swing=50}} do Q.set(x,v) if len(x)~=l0 then o[#o+1]="length "..len(x) end end o[#o+1]=tostring(notes(x)==n0) return table.concat(o," ")"""
        )
        T.check("the source keeps its length", a == "true", a)
        a = L("""local i,x=mk(30.1,34.1) for c=0,2 do add(x,c*960+50,c*960+900,60+c) end local n0=notes(x) r.SetMediaItemInfo_Value(i,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(i,"D_LENGTH",9) r.SetMediaItemTakeInfo_Value(x,"D_STARTOFFS",.9) r.SetMediaItemTakeInfo_Value(x,"D_PLAYRATE",1.3)
          for _,g in ipairs{.5,1,4} do Q.set(x,{grid=g}) end local l=len(x) Q.set(x,{grid=0}) return tostring(l==8 and notes(x)==n0)""")
        T.check("stretched loop with an offset: nothing in front of the source", a == "true", a)
        a = L(
            """local i,x=mk(50,54) for n=0,3 do add(x,n*960+37,n*960+500,60+n) end Q.set(x,{grid=.5}) r.SetMediaItemInfo_Value(i,"B_LOOPSRC",0) r.SetMediaItemSelected(i,true) r.BR_SetItemEdges(i,49,54) local n1=notes(x) Q.set(x,{grid=0}) return n1.." | "..notes(x)"""
        )
        T.check(
            "left edge pulled out: the played notes come back",
            all(int(p.split(":")[1].split("-")[0]) % 480 == 37 for p in a.split(" | ")[1].split()),
            a,
        )
        a = L(
            """local i,x=mk(60,64) for n=0,3 do add(x,n*960+37,n*960+500,60+n) add(x,n*960+37,n*960+500,64+n) end Q.set(x,{grid=.5}) for n=0,7 do local _,_,_,_,_,_,p=r.MIDI_GetNote(x,n) r.MIDI_SetNote(x,n,nil,nil,nil,nil,nil,p+12,nil,true) end r.MIDI_Sort(x) Q.set(x,{grid=0}) return notes(x)"""
        )
        T.check(
            "an octave higher: Off still brings the places back",
            len(a.split()) == 8
            and all(
                p.split(":")[1] in ("37-500", "997-1460", "1957-2420", "2917-3380")
                for p in a.split()
            ),
            a,
        )
        a = L(
            """local i,x=mk(70,74) add(x,37,500,60) Q.set(x,{grid=.5}) add(x,1000,1400,62) local same=Q.set(x,{grid=.5}) local again=Q.set(x,{grid=.5},true) local n1=notes(x) local more=Q.set(x,{grid=.5},true) return tostring(same).." "..tostring(again).." "..tostring(more).." "..n1"""
        )
        T.check(
            "the same grid again takes the new notes, and only then changes something",
            a == "false true false 60:0-463 62:960-1360",
            a,
        )
        a = L(
            """local i,x=mk(80,84) add(x,37,500,60) Q.hold(true) local a=Q.get(x).grid Q.set(x,{grid=.5}) local b=Q.get(x).grid Q.hold(false) r.GetSetMediaItemTakeInfo_String(x,"P_EXT:reapertino_quantize","",true) local c=Q.get(x).grid return a.." "..b.." "..c"""
        )
        T.check(
            "what the panel keeps while it draws is never old", a.replace(".0", "") == "0 0.5 0", a
        )
    # a region that refers to a .mid file: undo, redo, and after saving and reopening
    with lab(sws=True, ini={"undomaxmem": 200}) as r:
        import struct

        trk = b"\x00\x90\x3c\x64\x81\x10\x80\x3c\x00\x82\x05\x90\x3e\x64\x81\x10\x80\x3e\x00\x82\x05\x90\x40\x64\x81\x10\x80\x40\x00\x9f\x00\xff\x2f\x00"
        mid = (
            b"MThd"
            + struct.pack(">IHHH", 6, 0, 1, 480)
            + b"MTrk"
            + struct.pack(">I", len(trk))
            + trk
        )
        open(r.dir + "/ext.mid", "wb").write(mid)
        L = lambda c: r.lua(
            '''local r=reaper local Q=dofile("'''
            + ROOT
            + """/scripts/reapertino_region_quantize.lua") local function S() local i=r.GetTrackMediaItem(r.GetTrack(0,0),0) local x=r.GetActiveTake(i) local o={} local _,n=r.MIDI_CountEvts(x) for k=0,n-1 do o[#o+1]=math.floor(select(4,r.MIDI_GetNote(x,k))+.5) end return table.concat(o," ").." "..Q.get(x).grid.." "..(r.GetMediaSourceFileName(r.GetMediaItemTake_Source(x))~="" and "file" or "own").." "..r.CountTakes(i).." "..r.CountSelectedMediaItems(0) end """
            + c
        ).replace(".0 ", " ")
        L(
            """r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) local i=r.AddMediaItemToTrack(t) r.SetMediaItemInfo_Value(i,"D_LENGTH",4) local x=r.AddTakeToMediaItem(i) r.SetMediaItemTake_Source(x,r.PCM_Source_CreateFromFileEx(os.getenv("RP_OUT").."/ext.mid",true)) local j=r.CreateNewMIDIItemInProj(t,8,9) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(j,true) r.Undo_OnStateChangeEx2(0,"base",-1,-1)"""
        )
        a = L("return S()")
        b = L(
            'r.Undo_BeginBlock2(0) Q.set(r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),0)),{grid=1}) r.Undo_EndBlock2(0,"Quantize",-1) return S()'
        )
        T.check(
            ".mid file: the notes come into the project",
            a.split()[-3:] == ["file", "1", "1"]
            and b.split()[-3:] == ["own", "1", "1"]
            and b.split()[-4] == "1"
            and all(int(x) % 480 == 0 for x in b.split()[:-4]),
            (a, b),
        )
        # 7.18 still says the name of the file, but the notes are in the project
        L("r.Undo_DoUndo2(0)")
        time.sleep(0.4)
        c = L('return S().."|"..r.Undo_CanUndo2(0)')
        T.check(".mid file: one undo step brings it back", c == a + "|base", c)
        L("r.Undo_DoRedo2(0)")
        time.sleep(0.4)
        c = L("return S()")
        c = c.replace("file", "own") if VERSION < 7042 else c
        T.check(".mid file: redo", c == b, c)
        L(
            'r.Main_SaveProjectEx(0,os.getenv("RP_OUT").."/m.rpp",0) r.Main_openProject("noprompt:"..os.getenv("RP_OUT").."/m.rpp")'
        )
        time.sleep(1)
        c = L("return S()")
        d = L("Q.set(r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),0)),{grid=0}) return S()")
        T.check(
            ".mid file: after reopening, and Off",
            c.split()[:-1] == b.split()[:-1] and d.split()[:3] == a.split()[:3],
            (c, d),
        )
        T.check("the file itself is untouched", open(r.dir + "/ext.mid", "rb").read() == mid)


def test_settings(T):
    """channel strip settings as files"""
    with lab(sws=True) as r:
        L = lambda c: r.lua(
            '''local r=reaper local P=dofile("'''
            + ROOT
            + """/scripts/reapertino_plugins.lua") while r.CountTracks(0)<2 do r.InsertTrackAtIndex(0,true) end local a,b=r.GetTrack(0,0),r.GetTrack(0,1) """
            + c
        )
        L(
            'r.TrackFX_AddByName(a,"ReaEQ",false,-1) r.TrackFX_SetParam(a,0,0,.77) local e=r.GetFXEnvelope(a,0,1,true) r.InsertEnvelopePoint(e,1,.2,0,0,false) r.TrackFX_AddByName(a,"ReaComp",false,-1)'
        )
        for n in ("a/b..c 50% 'x' \"q\" ü漢", "A, B"):
            x = L(
                f'local n=[[{n}]] local ok=P.save(a,n) return tostring(ok).." "..tostring(P.load(b,P.valid(n)..".RfxChain")).." "..r.TrackFX_GetCount(b).." "..string.format("%.2f",(r.TrackFX_GetParam(b,0,0)))'
            )
            T.check("saved and loaded: " + n, x == "true true 2 0.77", x)
        T.check(
            "automation of the song is not part of a setting",
            L("return tostring(r.GetFXEnvelope(b,0,1,false))") == "nil",
        )
        T.check(
            "names that are no file names",
            L('return tostring(P.save(a,"..")).." "..tostring(P.save(a," "))') == "false false",
        )
        for n, data in (
            ("empty", b""),
            ("noise", bytes(range(256)) * 9),
            ("cut", open(r.dir + "/FXChains/A, B.RfxChain", "rb").read()[:150]),
        ):
            open(f"{r.dir}/FXChains/{n}.RfxChain", "wb").write(data)
            x = L(f'return tostring(P.load(b,"{n}.RfxChain")).." "..r.TrackFX_GetCount(b)')
            T.check(f"broken file ({n}): the plug-ins stay", x == "false 2", x)
        d = r.dir + "/FXChains"
        os.makedirs(d + "/Sub/Deep", exist_ok=True)
        open(d + "/Sub/Deep/Inside.RfxChain", "w").write("x")
        open(d + "/.RfxChain", "w").write("x")
        [os.symlink(d, f"{d}/{n}") for n in ("loop1", "loop2", "Sub/loop3")]
        x = L(
            'local n,o=0,"" local function w(l) for _,e in ipairs(l) do if e.sub then w(e.sub) else n=n+1 if e.name=="Inside" then o=e.file end if e.name=="" then o="empty name" end end end end local t=r.time_precise() w(P.settings()) return o.." "..tostring(n<200 and r.time_precise()-t<3).." "..n'
        )
        T.check(
            "links that lead back into the folder end, no entry without a name",
            x.startswith("Sub/Deep/Inside.RfxChain true"),
            x,
        )
        L(
            'r.TrackFX_AddByName(b,"ReaDelay",false,-1) r.SetOnlyTrackSelected(b) r.CreateNewMIDIItemInProj(b,0,1) r.Main_OnCommand(41223,0)'
        )
        time.sleep(0.5)
        x = L(
            'return tostring(P.frozen(a)).." "..tostring(P.frozen(b)).." "..tostring(P.load(b,"A, B.RfxChain")).." "..r.TrackFX_GetCount(b)'
        )
        T.check(
            "frozen: no setting is loaded",
            x == "nil This track is frozen. Unfreeze it first. false 0",
            x,
        )


# 1000 plug-ins that do not exist, of 50 makers, in front of those of REAPER
MANY_PLUGINS = """do local r=reaper local real=r.EnumInstalledFX r.EnumInstalledFX=function(i)
if i>=1000 then return real(i-1000) end
return true,("VST3: Thing %04d (Maker %02d)"):format(i,i%50),"/x/"..i end end
"""


def test_menu(T):
    """the menu of plug-ins: categories, Other, All Plug-ins"""
    with lab() as r:
        # a plug-in in the menu is written "Category > Maker > Name"
        walk = """local r=reaper local own={%s} local real=r.EnumInstalledFX
          r.EnumInstalledFX=function(i) if own[i+1] then return true,own[i+1],"/x/"..i end return false end
          local ok,menu=pcall(function() return dofile("%s/scripts/reapertino_plugins.lua").menu(false,function(p) PICKED=p.name end) end)
          r.EnumInstalledFX=real if not ok then error(menu) end
          local out={} local function go(list,path) for _,e in ipairs(list) do
            if e.sub then go(e.sub,path..e[1].." > ") elseif e[1]=="-" then out[#out+1]=path.."-" else out[#out+1]=path..e[1] FIND=FIND or {} FIND[path..e[1]]=e[2] end end end go(menu,"") """
        menu = lambda names: r.lua(
            walk % (",".join('"' + n + '"' for n in names), ROOT) + 'return table.concat(out,"\\n")'
        ).split("\n")
        names = (
            "VST3: Soft Vacuum (Robbert)",
            "VST3: Clean Gain (Robbert)",
            "VST3: Nice Reverb (Zeta)",
            "CLAP: Nice Reverb (Zeta)",
            "VST3: Same Name (Alpha)",
            "VST3: Same Name (Beta)",
            "VST2: Same Name (ALPHA)",
            "VST: Nameless",
            "VST3i: Some Synth (Zeta)",
            "JS: Volume Adjustment [utility/volume]",
            "Video processor",
        )
        rows = menu(names)
        T.check("a name that says nothing is under Other", "Other > Soft Vacuum" in rows, rows)
        T.check(
            "Utility keeps only what belongs there",
            [x for x in rows if x.startswith("Utility")]
            == [
                "Utility > Clean Gain",
                "Utility > Video processor",
                "Utility > -",
                "Utility > REAPER JSFX > Volume Adjustment",
            ],
            rows,
        )
        every = [x[len("All Plug-ins > ") :] for x in rows if x.startswith("All Plug-ins")]
        T.check(
            "All Plug-ins: by maker, each once, also instruments, the same name of two makers and one without a maker at the end",
            every
            == [
                "Alpha > Same Name",
                "Beta > Same Name",
                "Cockos > Video processor",
                "JSFX > Volume Adjustment",
                "Robbert > Clean Gain",
                "Robbert > Soft Vacuum",
                "Zeta > Nice Reverb",
                "Zeta > Some Synth",
                "Unknown Maker > Nameless",
            ],
            every,
        )
        T.check("... it stands last, behind a line", rows[-len(every) - 1] == "-", rows)
        x = r.lua('FIND["All Plug-ins > Beta > Same Name"]() return PICKED')
        T.check("... and each entry is its own plug-in", x == "VST3: Same Name (Beta)", x)
        rows = menu(())
        T.check("no plug-ins at all: no error", rows == ["-"] or not any(rows), rows)
        known = r.lua(
            """local P=dofile("%s/scripts/reapertino_plugins.lua") local o={} for _,n in ipairs{"ReaInsert","ReaStream","ReaCast","ReaNINJAM","Channel Mixer","3-Band Splitter","Tone Generator","Autogain Mono","Mixer x4 Mono","Utility","Trim","I/O"} do if P.category(n)~="Utility" then o[#o+1]=n end end return table.concat(o," ")"""
            % ROOT
        )
        T.check("known utilities stay under Utility", known == "", known)
        # the plug-ins that REAPER really has
        x = r.lua(
            """local r=reaper local P=dofile("%s/scripts/reapertino_plugins.lua") local n,seen=0,{} while true do local ok,name=r.EnumInstalledFX(n) if not ok then break end n=n+1 seen[name]=true end
          local menu=P.menu(false,function(p) seen[p.name]=nil end) local all=menu[#menu] local function go(l) for _,e in ipairs(l) do if e.sub then go(e.sub) elseif e[2] then e[2]() end end end go(all.sub)
          local left={} for name in pairs(seen) do left[#left+1]=name end return all[1].." "..tostring(n>100).." "..table.concat(left,", ")"""
            % ROOT
        )
        T.check("every plug-in that REAPER lists is there", x == "All Plug-ins true ", x)
    # with the mouse, and with 1000 more plug-ins
    r = installed()
    try:
        path = r.dir + "/Scripts/ReaPertino/reapertino_plugins.lua"
        with open(path) as f:
            code = f.read()
        with open(path, "w") as f:
            f.write(MANY_PLUGINS + code)
        r.start()
        r.close_about()
        r.scene()
        time.sleep(1.2)
        k = Keys(r.d, r)
        names = lambda: r.lua(
            LUA
            + 'local o={} for i=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=select(2,r.TrackFX_GetFXName(t,i,"")) end return table.concat(o,", ")'
        )
        before = names()
        r.rounds()  # has to be there before a menu holds REAPER
        times = []
        for _ in range(3):
            k.move(57, 631)
            time.sleep(0.4)
            k.button(1, 1)
            start = time.time()
            time.sleep(0.05)
            k.button(1, 0)
            is_open = wait(lambda: "menu" in str(r.windows()), 8, 0.01)
            times.append(time.time() - start if is_open else 99)
            time.sleep(0.4)
            if len(times) < 3:
                k.press("esc")
                time.sleep(0.4)
        T.check("... quickly, with 1000 more plug-ins", max(times) < 1, times)
        # All Plug-ins, Cockos, its first plug-in
        for key in ("up", "right", "down", "right", "down", "enter"):
            k.press(key)
            time.sleep(0.3)
        T.until(
            "the last entry, by keys: the first plug-in of the first maker comes in",
            lambda: names().startswith(before + ", ") and "Thing" not in names(),
            names,
        )
        T.check("no script error", "ReaScript" not in str(r.windows()))
    finally:
        r.stop()


def test_loading(T):
    """what stays on a track when a channel strip setting is loaded, by file and in the menu"""
    r = installed()
    with r:
        r.close_about()
        L = lambda c: r.lua(
            f"""local r=reaper P=P or dofile("{ROOT}/scripts/reapertino_plugins.lua") local t=r.GetTrack(0,0)
            local function plugins(t) local o={{}} for i=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=P.slot_name(t,i) end return table.concat(o," ") end
            """
            + c
        )
        # MIDI effects are JSFX here, so that every computer has them
        JS = r.dir + "/Effects/lab"
        os.makedirs(JS, exist_ok=True)
        for n in ("Arp", "Chord"):
            open(f"{JS}/midi{n}", "w").write(f"desc:MIDI {n}\nslider1:0<0,1,.01>a\n@block\n")
        BOX = 'local c=r.TrackFX_AddByName(t,"Container",false,-1) local s=r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_CopyToTrack(t,s,t,0x2000000+(r.TrackFX_GetCount(t)+1)+c+1,true)'

        def track(names):
            """a new first track with these plug-ins; the instrument gets a sound of its own"""
            L("if t then r.DeleteTrack(t) end r.InsertTrackAtIndex(0,false)")
            for n in names.split():
                if n == "Container":
                    L(BOX)
                    continue
                name = {"Arp": "JS:lab/midiArp", "Chord": "JS:lab/midiChord"}.get(n, n)
                q = L(f'return r.TrackFX_AddByName(t,"{name}",false,-1)')
                assert float(q) >= 0, n
                if n == "ReaSynth":
                    L("r.TrackFX_SetParam(t,r.TrackFX_GetCount(t)-1,0,.77)")
            L("r.SetOnlyTrackSelected(t) r.SetMixerScroll(t) r.TrackList_AdjustWindows(false)")

        def has(want):
            """the plug-ins in this order; "MIDI Arp" is Arp"""
            return L("return plugins(t)").replace("MIDI ", "") == want

        def automate(slot):
            L(
                f"local e=r.GetFXEnvelope(t,{slot},0,true) for i=1,3 do r.InsertEnvelopePoint(e,i,i*.2,0,0,false,true) end r.Envelope_SortPoints(e)"
            )

        def points():
            return int(
                L(
                    "local n=0 for i=0,r.CountTrackEnvelopes(t)-1 do local e=r.GetTrackEnvelope(t,i) if select(2,r.Envelope_GetParentTrack(e))>=0 then n=n+r.CountEnvelopePoints(e) end end return n"
                )
            )

        now = lambda: L('return plugins(t).." | "..(r.Undo_CanUndo2(0) or "")')
        sound = lambda: L(
            'local i=r.TrackFX_GetInstrument(t) return i<0 and "" or ("%.2f"):format((r.TrackFX_GetParam(t,i,0)))'
        )
        for n, names in (
            ("1 Effects", "ReaEQ ReaDelay"),
            ("2 Instrument", "Chord ReaSynth ReaEQ"),
            ("3 Arp", "Chord ReaDelay"),
            ("4 Box", "Container ReaEQ"),
            ("5 Synth", "ReaSynth"),
        ):
            track(names)
            if "ReaSynth" in names:
                L("r.TrackFX_SetParam(t,r.TrackFX_GetInstrument(t),0,.33)")
            assert L(f'return tostring(P.save(t,"{n}"))') == "true", n
        KEPT, NEW = "0.77", "0.33"
        for how, there, setting, want, volume in (
            # without an instrument: only the Audio FX change
            (
                "nil",
                "Arp ReaSynth ReaComp ReaGate",
                "1 Effects",
                "Arp ReaSynth ReaEQ ReaDelay",
                KEPT,
            ),
            ("nil", "ReaSynth", "1 Effects", "ReaSynth ReaEQ ReaDelay", KEPT),
            ("nil", "Arp ReaSynth ReaComp", "3 Arp", "Arp Chord ReaSynth ReaDelay", KEPT),
            ("nil", "Arp ReaComp", "1 Effects", "ReaEQ ReaDelay", ""),
            ("nil", "", "1 Effects", "ReaEQ ReaDelay", ""),
            ("nil", "Container ReaComp", "1 Effects", "Container ReaEQ ReaDelay", None),
            # with one: everything
            ("nil", "Arp ReaSynth ReaComp", "2 Instrument", "Chord ReaSynth ReaEQ", NEW),
            ("nil", "Arp ReaSynth ReaComp", "4 Box", "Container ReaEQ", None),
            ('"effects"', "Arp ReaSynth ReaComp", "2 Instrument", "Arp ReaSynth ReaEQ", KEPT),
            ('"effects"', "Arp ReaSynth ReaComp", "3 Arp", "Arp ReaSynth ReaDelay", KEPT),
            ('"effects"', "Arp ReaSynth ReaComp", "4 Box", "Arp ReaSynth ReaEQ", KEPT),
            ('"effects"', "Arp ReaSynth ReaComp", "5 Synth", "Arp ReaSynth", KEPT),
            ('"effects"', "ReaComp", "2 Instrument", "ReaEQ", ""),
            ('"all"', "Arp ReaSynth ReaComp", "1 Effects", "ReaEQ ReaDelay", ""),
            ('"all"', "Arp ReaSynth ReaComp", "2 Instrument", "Chord ReaSynth ReaEQ", NEW),
            ('"add"', "ReaSynth ReaComp", "1 Effects", "ReaSynth ReaComp ReaEQ ReaDelay", KEPT),
        ):
            track(there)
            q = L(f'return tostring(P.load(t,"{setting}.RfxChain",{how}))')
            T.check(
                f"{how}: {setting} on a track with {there or 'nothing'}",
                q.startswith("true") and has(want) and volume in (None, sound()),
                (q, now(), sound()),
            )
        # automation goes with its plug-in, and load says so: nothing is said as long as none is lost
        for what, how, slot, setting, left, hint in (
            ("of an effect that goes", "nil", 2, "1 Effects", 0, True),
            ("of a MIDI effect that goes", "nil", 0, "2 Instrument", 0, True),
            ("of an instrument that goes", '"all"', 1, "1 Effects", 0, True),
            ("of an instrument that stays", "nil", 1, "1 Effects", 4, False),
            ("of a MIDI effect that stays", '"effects"', 0, "2 Instrument", 4, False),
            ("with a setting behind the others", '"add"', 2, "1 Effects", 4, False),
        ):
            track("Arp ReaSynth ReaComp")
            automate(slot)
            before = points()
            q = L(f'return tostring((select(3,P.load(t,"{setting}.RfxChain",{how}))))')
            T.check(
                f"automation {what}: {'a hint' if hint else 'no hint'}",
                before == 4 and points() == left and ("automation" in q) == hint,
                (before, points(), q),
            )
        # an instrument that is offline is one, too
        track("ReaSynth ReaComp")
        L('r.TrackFX_SetOffline(t,0,true) P.load(t,"1 Effects.RfxChain")')
        T.check("an instrument that is offline stays", has("ReaSynth ReaEQ ReaDelay"), now())
        # the menu of the inspector
        k = Keys(r.d, r)
        for n in ("3 Arp", "4 Box", "5 Synth"):
            os.remove(f"{r.dir}/FXChains/{n}.RfxChain")
        tell_messages(r)
        L('for i=1,2 do r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0) end')

        def message():
            return L('return r.GetExtState("MessagesTest","last")')

        for what, keys, want in (
            ("a click on a setting", ("down",), "Arp ReaSynth ReaEQ ReaDelay"),
            ("a setting with an instrument", ("down", "down"), "Chord ReaSynth ReaEQ"),
            (
                "Load Audio FX Only",
                ("down", "down", "down", "right", "down", "down"),
                "Arp ReaSynth ReaEQ",
            ),
            (
                "Replace Everything",
                ("down", "down", "down", "down", "right", "down"),
                "ReaEQ ReaDelay",
            ),
        ):
            track("Arp ReaSynth ReaComp")
            time.sleep(0.6)
            before = now()
            k.click(57, 481)
            time.sleep(0.4)
            [k.press(c) for c in keys]
            r.shot(os.environ.get("REAPERTINO_SHOTS", r.dir) + f"/setting-{what}.png")
            k.press("enter")
            T.until("menu, " + what, lambda: has(want), now, 3)
            L("r.Undo_DoUndo2(0)")
            T.until(
                "... one undo step",
                lambda: now() == before,
                now,
                3,
            )
        T.check("without automation nothing was said", message() == "", message())
        automate(2)
        L('r.Undo_OnStateChangeEx2(0,"automated",-1,-1)')
        k.click(57, 481)
        time.sleep(0.4)
        [k.press(c) for c in ("down", "enter")]
        T.until(
            "menu, automation is lost: a hint",
            lambda: has("Arp ReaSynth ReaEQ ReaDelay") and "automation" in message(),
            lambda: (now(), message()),
        )
        L("r.Undo_DoUndo2(0)")
        T.until("... Undo brings it back", lambda: points() == 4, points)


def test_parts(T):
    """the groups of the inspector and what is in them"""
    r, k, q, undo = begin()
    try:
        L = lambda c: r.lua(LUA + c)
        f = lambda c: float(q(c))
        act = lambda n: (L(f"r.Main_OnCommand({n},0)"), time.sleep(0.4))
        click = lambda x, y, w=0.35: (k.click(x, y), time.sleep(w))

        def notes():
            return [
                tuple(int(float(v)) for v in x.split())
                for x in L(
                    'local o={} local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,_,_,a,b,_,p,v=r.MIDI_GetNote(tk,i) o[#o+1]=a.." "..(b-a).." "..v end return table.concat(o,"|")'
                ).split("|")
            ]

        def typed(x, y, *keys):
            double(k, x, y)
            [k.press(c) for c in keys]
            k.press("enter")
            time.sleep(0.4)

        n0 = notes()
        typed(182, 219, "1", "0")
        T.until(
            "Velocity Offset: every note 10 louder",
            lambda: (
                [n[2] for n in notes()] == [min(127, n[2] + 10) for n in n0]
                and undo() == "ReaPertino: Velocity offset"
            ),
            lambda: (n0, notes(), undo()),
        )
        act(40029)
        T.until("... one undo step", lambda: notes() == n0)
        act(40030)
        typed(182, 219, "0")
        T.until(
            "... 0 brings the played velocities back",
            lambda: (
                notes() == n0
                and q(
                    '({r.GetSetMediaItemTakeInfo_String(tk,"P_EXT:reapertino_quantize","",false)})[2]'
                )
                == ""
            ),
            lambda: notes(),
        )
        click(100, 309)
        T.until(
            "More opens",
            lambda: (
                r.lua('return reaper.GetExtState("ReaPertino","inspector_region_general_more")')
                == "1"
            ),
        )
        typed(165, 369, "5", "0")
        T.until(
            "Gate Time 50 %: half as long",
            lambda: all(abs(a[1] * 2 - b[1]) <= 2 for a, b in zip(notes(), n0)),
            lambda: (n0, notes()),
        )
        typed(165, 369, "1", "0", "0")
        T.until("... 100 % brings the length back", lambda: notes() == n0, lambda: notes())
        typed(165, 339, "0")
        v = [n[2] for n in notes()]
        T.check("Dynamics 0 %: all notes equally loud", max(v) - min(v) <= 1, v)
        typed(165, 339, "1", "0", "0")
        T.until("... 100 % brings them back", lambda: notes() == n0, lambda: notes())
        click(100, 309)
        L("r.SetTrackUISolo(r.GetTrack(0,1),1,0)")
        time.sleep(0.3)
        click(191, 1032)
        T.until("S of the output ends all solos", lambda: q("r.AnyTrackSolo(0)") == "false")
        # Details. The message about the lock covers M and S for a while
        click(100, 374)
        pos = 'r.GetMediaItemInfo_Value(it,"D_POSITION")'
        a = f(pos)
        k.drag(142, 464, 142, 444)
        b = f(pos)
        bar = f("r.TimeMap2_beatsToTime(0,0,1)")
        T.check(
            "Position: dragging the first number moves whole bars",
            b > a and abs((b - a) / bar - round((b - a) / bar)) < 1e-6,
            (a, b),
        )
        act(40029)
        T.until("... undone", lambda: abs(f(pos) - a) < 1e-9)
        ln = 'r.GetMediaItemInfo_Value(it,"D_LENGTH")'
        a = f(ln)
        k.drag(142, 494, 142, 484)
        T.until("Length grows", lambda: f(ln) > a, lambda: (a, f(ln)))
        act(40029)
        click(208, 524)
        a = f(pos)
        T.until(
            "Lock Time Position", lambda: int(f('r.GetMediaItemInfo_Value(it,"C_LOCK")')) & 1 == 1
        )
        k.drag(142, 464, 142, 444)
        T.check("... then Position stays", f(pos) == a, (a, f(pos)))
        click(208, 524)
        T.until("... and off", lambda: int(f('r.GetMediaItemInfo_Value(it,"C_LOCK")')) & 1 == 0)
        click(100, 374)
        # group slot, input format, output solo
        gr = 'r.GetSetTrackGroupMembership(t,"VOLUME_LEAD",0,0)'
        click(57, 719)
        k.press("down")
        k.press("down")
        k.press("enter")
        time.sleep(0.4)
        T.until(
            "Group slot joins group 1",
            lambda: (
                f(gr) == 1
                and f('r.GetSetTrackGroupMembership(t,"MUTE_FOLLOW",0,0)') == 1
                and undo() == "ReaPertino: Join group 1"
            ),
            lambda: (q(gr), undo()),
        )
        click(57, 719)
        k.press("down")
        k.press("enter")
        time.sleep(0.4)
        T.until("No Group leaves it", lambda: f(gr) == 0, lambda: q(gr))
        inp = 'r.GetMediaTrackInfo_Value(t,"I_RECINPUT")'
        click(32, 566)
        T.until(
            "two rings: stereo input",
            lambda: f(inp) == 1024 and undo() == "ReaPertino: Input format",
            lambda: (q(inp), undo()),
        )
        click(32, 566)
        T.until("... and mono", lambda: f(inp) == 0, lambda: q(inp))
        # a strip that is higher than its room: the wheel shows the rest
        L('for i=1,9 do r.TrackFX_AddByName(t,"ReaComp",false,-1) end')
        time.sleep(0.6)
        n = int(f("r.TrackFX_GetCount(t)"))
        y = 1074 - (399 + 30 + 9 + n * 21 + 10) + 10
        T.check("its first slot lies under the settings", y < 443, y)
        k.move(57, 800)
        [(k.button(4, 1), k.button(4, 0), time.sleep(0.08)) for _ in range(9)]
        time.sleep(0.4)
        a = r.dir + "/w.png"
        r.shot(a)
        from PIL import Image

        im = Image.open(a).convert("RGB")
        col = [im.getpixel((24, y)) for y in range(450, 1000)]
        T.check(
            "the wheel shows all slots",
            sum(
                1
                for i in range(1, len(col))
                if col[i] == (0, 100, 179) and col[i - 1] != (0, 100, 179)
            )
            >= n,
            col.count((0, 100, 179)),
        )
        restart(r)
        time.sleep(2)
        r.scene()
        time.sleep(1)
        r.rounds()
        T.check(
            "groups are remembered",
            r.lua('return reaper.GetExtState("ReaPertino","inspector_region_details")') == "0",
        )
    finally:
        r.stop()


def test_look(T):
    """places and colours after Logic 13, text in the middle of its field"""
    from PIL import Image

    var = (sys.argv + ["dark13"])[2]
    r = installed(0, variant=var)
    dark = var == "dark13"
    PANEL, BUTTON, FX, FIELD, INST, BOX = (
        ((38, 38, 38), (55, 55, 55), (0, 100, 179), (23, 23, 23), (0, 123, 39), (28, 28, 28))
        if dark
        else (None,) * 6
    )
    try:
        r.start()
        r.close_about()
        r.scene()
        r.lua(
            LUA
            + 'r.TrackFX_AddByName(t,"ReaSynth",false,-1) r.TrackFX_CopyToTrack(t,r.TrackFX_GetCount(t)-1,t,0,true) r.TrackFX_AddByName(t,"ReaComp",false,-1) for _,q in ipairs{t,m} do r.SetMediaTrackInfo_Value(q,"D_VOL",1) r.SetMediaTrackInfo_Value(q,"D_PAN",0) end r.TrackFX_AddByName(m,"ReaEQ",false,-1) r.SetMediaTrackInfo_Value(t,"I_RECMON",0)'
        )
        r.lua(
            'local r=reaper r.SetExtState("ReaPertino","inspector_region","0",true) r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0)'
        )
        time.sleep(1)
        r.lua('local r=reaper r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_INSPECTOR"),0)')
        k = Keys(r.d)
        k.move(900, 500)
        time.sleep(1.2)
        a = r.dir + "/look.png"
        r.shot(a)
        im = Image.open(a).convert("RGB")
        # what stands at the lower edge of the panel: see LOW in common.py
        im = im.crop((0, LOW, *im.size))
        P = im.getpixel
        B = 1074
        edge = min(
            next(x for x in range(200, 300) if P((x, y)) != P((200, y))) for y in (1054, 1072)
        )
        # nothing is drawn between the dark panel and the mixer before 7.68
        gap = 5 if STRIP and dark else 0
        T.check("the panel is as wide as in Logic", 228 <= edge - gap <= 232, edge)
        if PANEL is None:
            PANEL = P((5, 1000))
        near = lambda a, b, t=3: max(abs(p - q) for p, q in zip(a, b)) <= t

        def box(n, x, top, w, h, color=None):
            """the part begins and ends exactly here: inside its colour, around it the panel"""
            c = P((x + w // 2, top + 1)) if color is None else color
            inside = [P((x + q, top + 1)) for q in (8, w - 9)] + [
                P((x + q, top + h - 2)) for q in (8, w - 9)
            ]
            out = [
                P((x + w // 2, top - 1)),
                P((x + w // 2, top + h)),
                P((x - 1, top + h // 2)),
                P((x + w, top + h // 2)),
            ]
            T.check(
                f"{n}: place and colour",
                all(near(q, c) for q in inside) and all(not near(q, c) for q in out),
                (c, inside, out),
            )

        def middle(n, x, top, w, h, tol=1, skip=3):
            """the ink stands in the middle"""
            bg = P((x + skip + 1, top + 3))
            pts = [
                (q, y)
                for y in range(top + 2, top + h - 2)
                for q in range(x + skip, x + w - skip)
                if max(abs(c - d) for c, d in zip(P((q, y)), bg)) > 60
            ]
            if not T.check(n + ": has a text", bool(pts)):
                return
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            dx = (min(xs) + max(xs) + 1) / 2 - (x + w / 2)
            dy = (min(ys) + max(ys) + 1) / 2 - (top + h / 2)
            T.check(n + ": text in the middle", abs(dx) <= tol and abs(dy) <= 1.5, (dx, dy))

        send = 399 + 30
        fx = send + 9 + 3 * 21 + 10
        inst = fx + 28
        midi = inst + 28
        eq = midi + 38
        gain = eq + 12
        setting = gain + 28
        for side, x in (("track", 22), ("output", 137)):
            box(side + " Setting", x, B - setting, 71, 20, BUTTON)
            middle(side + " Setting", x, B - setting, 71, 20)
            for n, x2 in (("M", x), ("S", x + 37)):
                box(f"{side} {n}", x2, B - 52, 34, 20, BUTTON)
                middle(f"{side} {n}", x2, B - 52, 34, 20)
            box(side + " volume", x, B - 266, 34, 20, FIELD)
            box(side + " peak", x + 37, B - 266, 34, 20, FIELD)
            middle(side + " volume", x, B - 266, 34, 20)
            box(side + " automation", x, B - 339, 71, 20, BUTTON)
            middle(side + " automation", x, B - 339, 71, 20)
            box(side + " output", x, B - 391, 71, 20)
            middle(side + " output", x, B - 391, 71, 20)
            # meter, and the cap at 0 dB: its line goes on from the long white line beside it
            bar = P((x + 53, B - 150))
            col = [y for y in range(B - 240, B - 70) if near(P((x + 53, y)), bar)]
            T.check(
                side + " meter: place",
                (col[0], col[-1]) == (B - 223, B - 84) and near(bar, FIELD or bar),
                (B - col[0], B - col[-1]),
            )
            line = [y for y in range(B - 240, B - 70) if min(P((x + 7, y))) > 225]
            cap = [y for y in range(B - 240, B - 70) if min(P((x + 20, y))) > 225]
            T.check(
                side + " fader: its line meets the one of 0 dB",
                len(line) == 1 and (line == cap if dark else True),
                (line, cap),
            )
        box("Bnc", 174, B - 74, 34, 20, BUTTON)
        middle("Bnc", 174, B - 74, 34, 20)
        box("instrument", 22, B - inst, 71, 20, INST)
        middle("instrument", 22, B - inst, 71, 20)
        for i in range(3):
            y = B - fx + i * 21
            c = P((57, y + 1))
            T.check(f"slot {i + 1}: colour", FX is None or near(c, FX), c)
            middle(f"slot {i + 1}", 22, y, 71, 20, 1.5)
            if i:
                T.check(
                    f"slot {i + 1}: one row to the slot above",
                    not near(P((57, y - 1)), c),
                    (c, P((57, y - 1))),
                )
        T.check(
            "the free half slot below",
            near(P((57, B - send - 9 - 5)), (30, 30, 30)) if dark else True,
            P((57, B - send - 9 - 5)),
        )
        split = [x for x in range(100, 130) if P((x, B - 20)) != P((100, B - 20))]
        T.check("the line stands in the middle between the strips", split == [115], split)
        for y, n in (
            (B - send - 5, "sends and plug-ins"),
            (B - fx - 4, "plug-ins and instrument"),
            (B - setting - 4, "Setting and what is above"),
        ):
            T.check("nothing between " + n, all(near(P((x, y)), PANEL) for x in range(20, 95)), y)
    finally:
        r.stop()


if __name__ == "__main__":
    n = sys.argv[1]
    T = Report("inspector " + n)
    globals()["test_" + n](T)
    sys.exit(T.end())
