#!/usr/bin/env python3
"""The plug-ins in the mixer, used with the mouse.
  python3 tests/test_mixer_slots.py move
move   the commands that move the plug-in under the mouse up and down"""

from common import *

PART = (sys.argv + ["move"])[1]
LUA = """local r=reaper local function T(i) return i==0 and r.GetMasterTrack(0) or r.GetTrack(0,i-1) end
local function short(t,i) return (select(2,r.TrackFX_GetFXName(t,i,"")):gsub("^%w+: ",""):gsub(" .*","")) end
local function names(i) local t,o=T(i),{} for k=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=short(t,k) end return table.concat(o," ") end
local function fill(i,list) local t=T(i) for k=r.TrackFX_GetCount(t)-1,0,-1 do r.TrackFX_Delete(t,k) end for n in list:gmatch("%S+") do r.TrackFX_AddByName(t,n,false,-1) end end
"""


class Mixer:
    """a lab with the mixer in a window of its own at the upper left corner"""

    def __init__(s, r, tracks=4, size=(700, 560)):
        s.r = r
        s.keys = Keys(r.d)
        r.close_about()
        s.run(f"for i=1,{tracks} do r.InsertTrackAtIndex(i-1,false) end r.Main_OnCommand(40083,0)")
        time.sleep(0.6)
        s.size(*size)

    def run(s, code, **k):
        return s.r.lua(LUA + code, **k)

    def size(s, width, height):
        s.run(
            f'r.BR_Win32_SetWindowPos(r.BR_Win32_GetMixerHwnd(),"HWND_TOP",0,0,{width},{height},0)'
        )
        time.sleep(0.8)

    def things(s, track):
        """{what REAPER finds there: (x, y)} of a strip, the middle of each. 0: Stereo Out"""
        found = s.run(
            f"""local t,x=T({track}) for i=0,2400,8 do local q,w=r.GetThingFromPoint(i,20) if q==t and w:find("^m") then x=i break end end if not x then return "" end
            local o,last,from={{}} for y=0,1200 do local q,w=r.GetThingFromPoint(x+24,y) w=q==t and w or nil if w~=last then if last then o[#o+1]=last.."="..x+24 .."="..(from+y)//2 end last,from=w,y end end return table.concat(o,"\\n")"""
        )
        return {n: (int(x), int(y)) for n, x, y in (l.split("=") for l in found.split("\n") if l)}

    def point(s, track, what):
        """moves the mouse there"""
        place = s.things(track).get(what)
        if not place:
            raise RuntimeError(f"no {what} on strip {track}: {s.things(track)}")
        s.keys.move(*place)
        time.sleep(0.15)
        return place

    def command(s, name):
        s.run(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_{name}"),0)')
        s.r.rounds()

    def undo_name(s):
        return s.run('return r.Undo_CanUndo2(0) or ""')


# everything that must stay with a plug-in, by its name: settings, bypass, offline, wet, points of its automation, its identity
STATE = """local t=T(%d) local o={} for i=0,r.TrackFX_GetCount(t)-1 do local s={short(t,i),r.TrackFX_GetFXGUID(t,i),tostring(r.TrackFX_GetEnabled(t,i)),tostring(r.TrackFX_GetOffline(t,i))}
  for p=0,math.min(40,r.TrackFX_GetNumParams(t,i))-1 do s[#s+1]=("%%.6f"):format(r.TrackFX_GetParamNormalized(t,i,p)) local e=r.GetFXEnvelope(t,i,p,false)
    if e then for k=0,r.CountEnvelopePoints(e)-1 do local _,a,b=r.GetEnvelopePoint(e,k) s[#s+1]=("p%%d %%.4f %%.4f"):format(p,a,b) end end end
  o[#o+1]=table.concat(s," ") end table.sort(o) return table.concat(o,"\\n")"""


def move(m, T):
    ck = T.check
    eq = lambda what, got, want: ck(what, got == want, f"{got!r}, not {want!r}")
    names = lambda i=1: m.run(f"return names({i})")
    rest = lambda: time.sleep(2.2)  # longer than SAME_MOVE

    m.run("""fill(1,"ReaEQ ReaComp ReaDelay") fill(2,"ReaSynth ReaEQ") fill(0,"ReaEQ ReaLimit")
        local t=T(1) r.TrackFX_SetParamNormalized(t,1,0,.31) r.TrackFX_SetParamNormalized(t,1,1,.62) r.TrackFX_SetEnabled(t,1,false) r.TrackFX_SetParamNormalized(t,0,1,.7)
        local e=r.GetFXEnvelope(t,1,2,true) r.InsertEnvelopePoint(e,1,.25,0,0,false,true) r.InsertEnvelopePoint(e,2,.75,0,0,false,true) r.Envelope_SortPoints(e)
        r.TrackList_AdjustWindows(false) r.Undo_OnStateChangeEx2(0,"before",-1,-1)""")
    time.sleep(0.5)
    state = m.run(STATE % 1)
    ck("the test has automation to lose", "p2 1.0000 0.2500" in state, state[:300])

    m.point(1, "mcp.fxlist 1 fx:1")
    m.command("PLUGIN_UP")
    eq("up", names(), "ReaComp ReaEQ ReaDelay")
    eq("the name of the step", m.undo_name(), "ReaPertino: Move plug-in up")
    eq("settings, bypass and automation stay", m.run(STATE % 1), state)
    m.command("PLUGIN_UP")
    eq("it is the first: nothing happens", names(), "ReaComp ReaEQ ReaDelay")
    m.run("r.Undo_DoUndo2(0)")
    eq("one Undo takes the move back", names(), "ReaEQ ReaComp ReaDelay")
    eq("... and doing nothing has made no step", m.undo_name(), "before")
    eq("... with all settings", m.run(STATE % 1), state)
    m.run("r.Undo_DoRedo2(0)")
    eq("Redo", names(), "ReaComp ReaEQ ReaDelay")
    m.run("r.Undo_DoUndo2(0)")

    rest()
    m.point(1, "mcp.fxlist 0 fx:0")
    m.command("PLUGIN_DOWN")
    eq("down", names(), "ReaComp ReaEQ ReaDelay")
    eq("the name of the step", m.undo_name(), "ReaPertino: Move plug-in down")
    m.command("PLUGIN_DOWN")
    eq("again with a resting mouse: the same plug-in", names(), "ReaComp ReaDelay ReaEQ")
    m.command("PLUGIN_DOWN")
    eq("it is the last: nothing happens", names(), "ReaComp ReaDelay ReaEQ")
    m.command("PLUGIN_UP")
    eq("... and back", names(), "ReaComp ReaEQ ReaDelay")
    eq("settings, bypass and automation stay", m.run(STATE % 1), state)
    rest()
    m.command("PLUGIN_DOWN")
    eq("later it is the one under the mouse", names(), "ReaEQ ReaComp ReaDelay")
    for _ in range(4):
        m.run("r.Undo_DoUndo2(0)")
    eq("four moves were four steps", (names(), m.undo_name()), ("ReaEQ ReaComp ReaDelay", "before"))

    # a mouse that has moved means the plug-in that it is on now
    m.point(1, "mcp.fxlist 0 fx:0")
    m.command("PLUGIN_DOWN")
    m.point(1, "mcp.fxlist 2 fx:2")
    m.command("PLUGIN_UP")
    eq("another plug-in right after the first", names(), "ReaComp ReaDelay ReaEQ")
    m.run("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")

    # nothing under the mouse
    for track, what in (
        (1, "mcp.fxlist 3"),
        (3, "mcp.fxlist 0"),
        (1, "mcp.sendlist 0"),
        (1, "mcp.pan"),
    ):
        m.point(track, what)
        m.command("PLUGIN_UP")
        m.command("PLUGIN_DOWN")
        eq(
            f"on {what} nothing happens",
            (names(), m.undo_name()),
            ("ReaEQ ReaComp ReaDelay", "before"),
        )
    m.keys.move(1000, 700)
    m.command("PLUGIN_DOWN")
    eq("beside the mixer too", (names(), m.undo_name()), ("ReaEQ ReaComp ReaDelay", "before"))

    m.point(0, "mcp.fxlist 0 fx:0")
    m.command("PLUGIN_DOWN")
    eq("Stereo Out", names(0), "ReaLimit ReaEQ")
    m.run("r.Undo_DoUndo2(0)")
    eq("... and one Undo", (names(0), m.undo_name()), ("ReaEQ ReaLimit", "before"))

    # a list that is scrolled
    m.run('fill(3,"ReaEQ ReaComp ReaDelay ReaGate ReaLimit ReaVerbate ReaXcomp ReaTune")')
    time.sleep(0.4)
    m.point(3, "mcp.fxlist 1 fx:1")
    for _ in range(3):
        m.keys.button(5, 1)
        m.keys.button(5, 0)
        time.sleep(0.2)
    ck("the list is scrolled", "mcp.fxlist 0 fx:0" not in m.things(3), m.things(3))
    m.point(3, "mcp.fxlist 6 fx:6")
    m.command("PLUGIN_UP")
    eq(
        "a scrolled list",
        names(3),
        "ReaEQ ReaComp ReaDelay ReaGate ReaLimit ReaXcomp ReaVerbate ReaTune",
    )

    # frozen
    m.run(
        """local t=T(2) local it=r.CreateNewMIDIItemInProj(t,0,1) r.MIDI_InsertNote(r.GetActiveTake(it),false,false,0,900,0,60,90) r.SetOnlyTrackSelected(t) r.Main_OnCommand(41223,0) fill(2,"ReaEQ ReaComp")""",
        timeout=60,
    )
    time.sleep(0.5)
    ck(
        "the track is frozen",
        m.run('return r.GetMediaTrackInfo_Value(T(2),"I_FREEZECOUNT")') == "1.0",
    )
    m.point(2, "mcp.fxlist 0 fx:0")
    before = m.undo_name()
    m.command("PLUGIN_DOWN")
    eq("a frozen track keeps its plug-ins", (names(2), m.undo_name()), ("ReaEQ ReaComp", before))


def main():
    T = Report("mixer slots " + " ".join(sys.argv[1:]))
    with installed(0) as r:
        {"move": move}[PART](Mixer(r), T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
