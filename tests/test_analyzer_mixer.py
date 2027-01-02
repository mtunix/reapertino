#!/usr/bin/env python3
"""The Analyzer of a ReaEQ together with what else knows plug-ins and tracks: test_analyzer_mixer.py
move     the commands for the plug-in under the mouse pass over it, and on its row they move its ReaEQ
slots    MIDI effects, instrument and Audio FX keep their slots, the wishes for slots stay with their plug-ins
names    the names in the empty slots are those of a track without one, at 100 %, 125 % and 200 %: names [classic] [scale]
midi     our MIDI effects work beside it, and the script that ends their notes leaves it alone
stacks   Follow Track Stacks and the repair both write the text of the same stack after Stop"""

import test_mixer_slots
import test_track_stacks
from common import *
from PIL import Image

PART = (sys.argv + ["move"])[1]
# P: the plug-ins as our scripts see them. order(i): the names with "a" for an Analyzer
LUA = f"""P=P or dofile("{ROOT}/scripts/reapertino_plugins.lua") A=P.analyzer
local function order(i) local t,o=i==0 and r.GetMasterTrack(0) or r.GetTrack(0,i-1),{{}} for k=0,r.TrackFX_GetCount(t)-1 do local n=select(2,r.TrackFX_GetFXName(t,k,"")):gsub("^%w+: ",""):gsub(" .*","") o[#o+1]=A.is_ours(t,k) and "a" or n end return table.concat(o," ") end
local function find(t,name) for k=0,r.TrackFX_GetCount(t)-1 do if not A.is_ours(t,k) and select(2,r.TrackFX_GetFXName(t,k,"")):find(name,1,true) then return k end end end
local function in_step(f) r.Undo_BeginBlock2(0) f() r.Undo_EndBlock2(0,"ours",-1) end
local function switch(i,name,on) local t=r.GetTrack(0,i-1) in_step(function() if on then A.switch_on(t,find(t,name)) else A.switch_off(t,find(t,name)) end P.slots.settle(t) end) end
"""


def move(T):
    with installed(0, ini={"undomaxmem": 100}) as r:
        m = test_mixer_slots.Mixer(r)
        run = lambda code: m.run(LUA + code)
        order = lambda: run("return order(1)")
        rest = lambda: time.sleep(2.2)  # longer than SAME_MOVE in reapertino_core_mixer.lua
        eq = lambda what, got, want: T.check(what, got == want, f"{got!r}, not {want!r}")
        run(
            'fill(1,"ReaGate ReaEQ ReaDelay ReaComp") switch(1,"ReaEQ",true) r.TrackList_AdjustWindows(false) r.Undo_OnStateChangeEx2(0,"before",-1,-1)'
        )
        time.sleep(0.5)
        eq("the beginning", order(), "ReaGate ReaEQ a ReaDelay ReaComp")
        begun = m.undo_name()

        def moves(what, row, commands, want, name):
            rest()
            m.point(1, f"mcp.fxlist {row} fx:{row}")
            for command in commands:
                m.command("PLUGIN_" + command)
            eq(what, order(), want)
            eq(what + ": the step", m.undo_name(), "ReaPertino: Move plug-in " + name)
            for _ in commands:
                run("r.Undo_DoUndo2(0)")
            eq(
                what + ": one Undo each",
                (order(), m.undo_name()),
                ("ReaGate ReaEQ a ReaDelay ReaComp", begun),
            )

        moves("the ReaEQ goes down", 1, ["DOWN"], "ReaGate ReaDelay ReaEQ a ReaComp", "down")
        moves("twice, to the end", 1, ["DOWN", "DOWN"], "ReaGate ReaDelay ReaComp ReaEQ a", "down")
        moves("and up", 1, ["UP"], "ReaEQ a ReaGate ReaDelay ReaComp", "up")
        moves(
            "on the row of the Analyzer: its ReaEQ",
            2,
            ["UP"],
            "ReaEQ a ReaGate ReaDelay ReaComp",
            "up",
        )
        moves("and down", 2, ["DOWN"], "ReaGate ReaDelay ReaEQ a ReaComp", "down")
        moves(
            "the one behind passes over both", 3, ["UP"], "ReaGate ReaDelay ReaEQ a ReaComp", "up"
        )
        moves("the one before too", 0, ["DOWN"], "ReaEQ a ReaGate ReaDelay ReaComp", "down")
        rest()
        run("r.TrackFX_Delete(r.GetTrack(0,0),4) r.TrackFX_Delete(r.GetTrack(0,0),3)")
        time.sleep(0.5)
        begun = m.undo_name()
        m.point(1, "mcp.fxlist 2 fx:2")
        m.command("PLUGIN_DOWN")
        eq(
            "it is the last for the user: nothing happens",
            (order(), m.undo_name()),
            ("ReaGate ReaEQ a", begun),
        )


def slots(T):
    in_order = test_mixer_slots.in_order
    with installed(0, ini={"undomaxmem": 100}) as r:
        m = test_mixer_slots.Mixer(r)
        run = lambda code: m.run(LUA + code)

        def eq(what, got, want):
            got, want = in_order(got), in_order(want)
            T.check(what, got == want, f"{got!r}, not {want!r}")

        now = lambda i=1: in_order(run(f"return slots({i})"))
        scene = lambda i, list_: run(
            f'fill({i},"{list_}") P.slots.settle(T({i})) r.Undo_OnStateChangeEx2(0,"before",-1,-1)'
        )
        scene(1, "ReaSynth ReaEQ ReaDelay")
        eq("sorted", now(), "ReaSynth@1 ReaEQ@2 ReaDelay@3")
        run('switch(1,"ReaEQ",true)')
        on = "ReaSynth@1 ReaEQ@2 Analyzer@3 ReaDelay@4"
        eq("switched on: it has the slot behind its ReaEQ", now(), on)
        run('switch(1,"ReaEQ",false)')
        eq("off: no gap is left", now(), "ReaSynth@1 ReaEQ@2 ReaDelay@3")
        run('switch(1,"ReaEQ",true)')
        eq(
            "a MIDI effect is added",
            run("in_step(function() P.slots.add(T(1),MIDI.Arp,0) end) return slots(1)"),
            "Arp@0 ReaSynth@1 ReaEQ@2 Analyzer@3 ReaDelay@4",
        )
        run("r.Undo_DoUndo2(0)")
        eq("Undo", now(), on)
        eq(
            "a plug-in is added between the two",
            run(
                'local at in_step(function() at=P.slots.add(T(1),"ReaComp",2) end) return at.." "..slots(1)'
            ),
            "3 ReaSynth@1 ReaEQ@2 Analyzer@3 ReaComp@4 ReaDelay@5",
        )
        run("r.Undo_DoUndo2(0)")
        eq("a second Sort changes nothing", run("return tostring(P.slots.sort(T(1)))"), "false")

        # REAPER moves, the helper puts it right: gaps that the user has made stay
        run('hint(1,1,4) hint(1,2,6) hint(1,3,9) r.Undo_OnStateChangeEx2(0,"gaps",-1,-1)')
        eq("with gaps", now(), "ReaSynth@1 ReaEQ@4 Analyzer@6 ReaDelay@9")
        run("r.TrackFX_Delete(T(1),1)")
        T.until("the ReaEQ is deleted", lambda: now() == in_order("ReaSynth@1 ReaDelay@9"), now, 6)
        run("r.Undo_DoUndo2(0)")
        gaps = in_order("ReaSynth@1 ReaEQ@4 Analyzer@6 ReaDelay@9")
        T.until("Undo of that", lambda: now() == gaps, now, 6)
        run("r.TrackFX_CopyToTrack(T(1),1,T(1),3,true)")
        T.until(
            "moved to the end: the others keep their slots",
            lambda: re.sub("@1[01]", "", now()) == in_order("ReaSynth@1 ReaDelay@9 ReaEQ Analyzer"),
            now,
            6,
        )
        run("r.Undo_DoUndo2(0)")

        # settings
        run('assert(P.save(T(1),"Gaps"))')
        with open(r.dir + "/FXChains/Gaps.RfxChain") as f:
            text = f.read()
        T.check(
            "a setting has no line of it",
            "nalyzer" not in text and "HINT 6" not in text,
            text[:600],
        )
        what = "the wishes of the others are in it"
        if test_mixer_slots.HAS_SLOTS:
            T.check(what, "HINT 4" in text and "HINT 9" in text)
        else:
            T.skip(what, test_mixer_slots.NO_SLOTS)
        run('in_step(function() assert(P.load(T(2),"Gaps.RfxChain")) end)')
        eq("loaded and sorted", now(2), "ReaSynth@1 ReaEQ@2 ReaDelay@3")


def names(T):
    options = sys.argv[2:]
    scale = next((float(x) for x in options if x[0].isdigit()), 1)
    variant = "classic" if "classic" in options else "dark13"
    big = {"scale": scale, "size": (int(1920 * scale), int(1080 * scale))} if scale != 1 else {}
    with installed(0, variant=variant, ini={"undomaxmem": 100}, **big) as r:
        m = test_mixer_slots.Mixer(r, tracks=6, size=(int(700 * scale), int(700 * scale)))
        run = lambda code: m.run(LUA + code)
        pairs = {1: "ReaSynth ReaEQ ReaDelay", 3: "ReaEQ ReaDelay", 5: "Arp ReaSynth ReaEQ"}
        for i, chain in pairs.items():
            for track in (i, i + 1):
                run(f'fill({track},"{chain}") midi_input({track},true) P.slots.settle(T({track}))')
            run(f'switch({i},"ReaEQ",true)')
        run("r.Main_OnCommand(40297,0) r.TrackList_AdjustWindows(false)")
        m.keys.move(int(1900 * scale), int(1000 * scale))
        time.sleep(1.5)

        def numbers():
            text = run(
                'local o={} for i=0,499 do local n,_,v=r.ThemeLayout_GetParameter(i) if not n then break end local k=n:match("^lgSlots(%d+)$") if k and tonumber(k)<=6 then o[#o+1]=k.."="..v end end return table.concat(o," ")'
            )
            return {int(k): int(v) for k, v in (x.split("=") for x in text.split())}

        NAMES_AND_LINE = 127  # the lower bits: see reapertino_mixer_names.lua
        found = {k: v & NAMES_AND_LINE for k, v in numbers().items()}
        for i, chain in pairs.items():
            T.check(
                f"{chain}: names and line as without it",
                found[i] == found[i + 1] and found[i] > 0,
                (found[i], found[i + 1], numbers()),
            )
        path = os.environ.get("ANALYZER_SHOTS", r.dir) + f"/mixer-{variant}-{scale:g}.png"
        r.shot(path)
        shot = Image.open(path).convert("RGB")
        rows = m.things(1)
        eq_x, eq_y = rows["mcp.fxlist 2 fx:1"]
        our_x, our_y = rows["mcp.fxlist 3 fx:2"]
        half = int(20 * scale)
        ground = lambda x, y: shot.getpixel((x - half, y - int(5 * scale)))
        T.check(
            "its row looks like that of a plug-in",
            ground(eq_x, eq_y) == ground(our_x, our_y),
            (ground(eq_x, eq_y), ground(our_x, our_y)),
        )


def midi(T):
    with installed(0, ini={"undomaxmem": 100}) as r:
        m = test_mixer_slots.Mixer(r)
        run = lambda code: m.run(LUA + code)
        ours = 'local ARP="JS:ReaPertino/reapertino_arpeggiator.jsfx" '
        run(
            ours
            + 'fill(1,"ReaSynth ReaEQ") r.TrackFX_AddByName(T(1),ARP,false,-1000) switch(1,"ReaEQ",true) midi_input(1,true) only(1) local k=r.GetActiveTake(r.CreateNewMIDIItemInProj(T(1),0,60)) for _,p in ipairs{60,64,67} do r.MIDI_InsertNote(k,false,false,100,50000,0,p,90,false) end r.Undo_OnStateChangeEx2(0,"before",-1,-1)'
        )
        T.check(
            "the order", run("return order(1)").endswith("ReaSynth ReaEQ a"), run("return order(1)")
        )
        T.check(
            "two plug-ins and a MIDI effect count", run("return #P.slots.that_count(T(1))") == "3"
        )
        T.check("one MIDI effect", run("return P.slots.places(T(1)).midi_effects") == "1")
        peak = lambda: float(run("return r.Track_GetPeakInfo(T(1),0)"))
        # the Analyzer is bypassed too: only the arpeggiator may be switched on for a moment
        run(
            """SWITCHED={} local old=r.TrackFX_SetEnabled r.TrackFX_SetEnabled=function(t,i,on) SWITCHED[#SWITCHED+1]=(A.is_ours(t,i) and "a" or "other") return old(t,i,on) end
            old(T(1),3,false) r.SetEditCurPos(0,false,true) r.OnPlayButton()"""
        )
        T.until("it plays", lambda: peak() > 0.01, peak, 6)
        silent = 0
        for _ in range(4):
            time.sleep(0.6)
            run("r.TrackFX_SetEnabled(T(1),0,false)")
            time.sleep(1.2)
            run("r.TrackFX_SetEnabled(T(1),0,true)")
            silent += 1
        run("r.OnStopButton()")
        switched = run('return table.concat(SWITCHED," ")')
        T.check(
            "the script has switched the arpeggiator for a moment",
            switched.count("other") > 2 * silent,
            switched,
        )
        T.check("nobody has touched the Analyzer", "a" not in switched.split(), switched)
        T.check(
            "it is still bypassed", run("return tostring(r.TrackFX_GetEnabled(T(1),3))") == "false"
        )


def stacks(T):
    with test_track_stacks.lab_with_stacks(0) as r:
        s = test_track_stacks.Stage(T, r)
        run = lambda code, **k: s.L(LUA.replace("local function", "function") + code, **k)
        plugins = lambda: run("return order(7)")
        s.tree()
        tone = 'local k=r.GetActiveTake(r.CreateNewMIDIItemInProj(track("C"),0,60)) for i=0,9 do r.MIDI_InsertNote(k,false,false,200+i*4000,3000+i*4000,0,60,90,false) end '
        run(
            tone
            + 'local t=track("C") for _,n in ipairs{"ReaSynth","ReaEQ","ReaDelay"} do r.TrackFX_AddByName(t,n,false,-1) end A.switch_on(t,1) local u=track("c1") for _,n in ipairs{"ReaEQ","ReaDelay"} do r.TrackFX_AddByName(u,n,false,-1) end A.switch_on(u,0) r.Undo_OnStateChangeEx2(0,"before",-1,-1)'
        )
        s.calm()
        T.check("the beginning", plugins() == "ReaSynth ReaEQ a ReaDelay", plugins())
        T.check("C is the seventh track", run('return tostring(track("C")==T(7))') == "true")
        run(test_track_stacks.COUNT_READS)
        MOVE = 'r.TrackFX_CopyToTrack(track("C"),1,track("C"),3,true) '
        CLOSE = 'step("close",function() list("C",2) end) '
        moved = "ReaSynth ReaDelay ReaEQ a"
        values = lambda: run(
            'local t=track("C") local e=find(t,"ReaEQ") return r.TrackFX_GetFXGUID(t,e).." "..("%.5f"):format(r.TrackFX_GetParam(t,e,1))'
        )
        run(
            'local t=track("C") r.TrackFX_SetParam(t,1,1,.37) r.Undo_OnStateChangeEx2(0,"value",-1,-1)'
        )
        for what, first, second in (
            ("moved, then closed", MOVE, CLOSE),
            ("closed, then moved", CLOSE, MOVE),
        ):
            run('list("C",0) Writes=0')
            s.shows(what + ": (open)", "C00")
            before = values()
            run("r.SetEditCurPos(0,false,true) r.OnPlayButton()")
            time.sleep(1)
            run("Writes=0 " + first)
            time.sleep(0.4)
            run(second)
            time.sleep(0.8)
            got = (plugins(), s.sides("C"), run("return Writes"))
            T.check(
                what + ": while it plays nothing is written",
                got == ("ReaSynth a ReaDelay ReaEQ", "C20", "0"),
                got,
            )
            run("r.OnStopButton()")
            T.until(
                what + ": after Stop both have followed",
                lambda: (plugins(), s.sides("C")) == (moved, "C21"),
                lambda: (plugins(), s.sides("C")),
                12,
            )
            time.sleep(1.5)
            got = (plugins(), s.sides("C"), run("return Writes"))
            T.check(what + ": each wrote once, and it stays so", got == (moved, "C21", "2"), got)
            T.check(what + ": the ReaEQ is the same", values() == before, (values(), before))
            for _ in range(2):
                run("r.Undo_DoUndo2(0)")
                time.sleep(1.2)
            T.until(
                what + ": two steps back",
                lambda: (plugins(), s.sides("C")) == ("ReaSynth ReaEQ a ReaDelay", "C00"),
                lambda: (plugins(), s.sides("C")),
                8,
            )
            for _ in range(2):
                T.check(
                    what + ": Redo is there", run("return tostring(r.Undo_CanRedo2(0))") != "nil"
                )
                run("r.Undo_DoRedo2(0)")
                time.sleep(1.2)
            T.until(
                what + ": and forward again",
                lambda: (plugins(), s.sides("C")) == (moved, "C21"),
                lambda: (plugins(), s.sides("C")),
                8,
            )
            for _ in range(2):
                run("r.Undo_DoUndo2(0)")
                time.sleep(1.2)

        # a subtrack that is hidden in the mixer
        run('list("C",2)')
        s.shows("closed", "C21")
        run('r.TrackFX_CopyToTrack(track("c1"),0,track("c1"),2,true)')
        T.until(
            "in a closed stack it is put right too",
            lambda: run("return order(8)") == "ReaDelay ReaEQ a",
            lambda: run("return order(8)"),
            8,
        )
        s.stays("and the stack stays closed", "C21")
        run("Writes=0")
        time.sleep(2)
        T.check("at rest nobody writes", run("return Writes") == "0")


if __name__ == "__main__":
    T = Report("analyzer mixer " + " ".join(sys.argv[1:]))
    if not test_mixer_slots.HAS_SLOTS and PART in ("move", "names"):
        limits = {"move": test_mixer_slots.NO_MOVING, "names": test_mixer_slots.NO_SLOTS}
        T.skip("all of it", limits[PART])
        sys.exit(T.end())
    {"move": move, "slots": slots, "names": names, "midi": midi, "stacks": stacks}[PART](T)
    sys.exit(T.end())
