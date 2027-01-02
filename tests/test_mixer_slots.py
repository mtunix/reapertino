#!/usr/bin/env python3
"""The plug-ins in the mixer, used with the mouse.
  python3 tests/test_mixer_slots.py move|sort|live|old
  python3 tests/test_mixer_slots.py click|look [classic]
  python3 tests/test_mixer_slots.py click without-keys
  python3 tests/test_mixer_slots.py look [classic] [1.5|2]
move   the commands that move the plug-in under the mouse up and down
sort   MIDI effects, instrument and Audio FX get their slots: order, settings, bypass, automation, Undo
click  the names in the empty slots: a click opens our menu, a plug-in can be dropped on them. without-keys: in an
       installation that leaves our keys out
live   the effect of Live Loops stays in front of all others
old    what an older REAPER does
look   the names stand only in empty slots and never on a plug-in, whatever the height and division of the lists"""

from common import *
from PIL import Image, ImageChops

PART = (sys.argv + ["move"])[1]
# what MANUAL.md says of REAPER before 7.75: there GetThingFromPoint does not tell the rows either
HAS_SLOTS = VERSION >= 7075
NO_SLOTS = "no options for empty slots in the lists of plug-ins and sends"
NO_MOVING = "They need REAPER 7.75 or newer"
LUA = """local MIDI={Live="JS:ReaPertino/reapertino_live_loops.jsfx",Arp="JS: MIDI Arpeggiator",Vel="JS: MIDI Velocity Control",Key="JS: MIDI Snap To Key"} for k,v in pairs({Arp="JS: MIDI Arpeggiator",Vel="JS: MIDI Velocity Control",Key="JS: MIDI Snap To Key"}) do MIDI[v]=k end
local r=reaper local function T(i) return i==0 and r.GetMasterTrack(0) or r.GetTrack(0,i-1) end
local function short(t,i) return (select(2,r.TrackFX_GetFXName(t,i,"")):gsub("^%w+: ",""):gsub(" .*","")) end
local function names(i) local t,o=T(i),{} for k=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=short(t,k) end return table.concat(o," ") end
local function fill(i,list) local t=T(i) for k=r.TrackFX_GetCount(t)-1,0,-1 do r.TrackFX_Delete(t,k) end for n in list:gmatch("%S+") do r.TrackFX_AddByName(t,MIDI[n] or n,false,-1) end end
local function slots(i) local t,o=T(i),{} for k=0,r.TrackFX_GetCount(t)-1 do o[#o+1]=(MIDI[short(t,k)=="MIDI" and select(2,r.TrackFX_GetFXName(t,k,"")) or ""] or short(t,k)).."@"..select(2,r.TrackFX_GetNamedConfigParm(t,k,"chain_index_to_slot")) end return table.concat(o," ") end
local function hint(i,k,slot) r.TrackFX_SetNamedConfigParm(T(i),k,"slot_hint",tostring(slot)) end
local function midi_input(i,on) r.SetMediaTrackInfo_Value(T(i),"I_RECINPUT",on and 4096+(63<<5) or 0) end
local function only(i) r.SetOnlyTrackSelected(T(i)) end
"""


def in_order(slots):
    """the names with their slots, as Lua's slots() gives them. Without slots only their order counts"""
    return slots if HAS_SLOTS else re.sub(r"@\d*", "", slots)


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


def sort(m, T):
    ck = T.check
    eq = lambda what, got, want: ck(what, got == want, f"{got!r}, not {want!r}")
    slots = lambda i=1: m.run(f"return slots({i})")
    undo = lambda: m.run("r.Undo_DoUndo2(0)")
    # without a change there is no step
    note = lambda: m.run(
        'NOTES=(NOTES or 0)+1 r.SetMediaTrackInfo_Value(T(4),"D_VOL",.5+NOTES/1000) r.Undo_OnStateChangeEx2(0,"before",-1,-1)'
    )

    def sorted_as(what, plugins, midi, want):
        m.run(f'fill(1,"{plugins}") midi_input(1,{str(midi).lower()}) only(1)')
        note()
        before = slots()
        m.command("PLUGINS_SORT")
        eq(what, slots(), want)
        if before != want:
            eq(what + ": one step", m.undo_name(), "ReaPertino: Sort plug-ins")
            undo()
            eq(what + ": Undo", slots(), before)
            m.run("r.Undo_DoRedo2(0)")
            eq(what + ": Redo", slots(), want)
            note()
        m.command("PLUGINS_SORT")
        eq(what + ": sorted already, no step", (slots(), m.undo_name()), (want, "before"))

    sorted_as("instrument alone", "ReaSynth", False, "ReaSynth@1")
    sorted_as("no MIDI effect", "ReaSynth ReaEQ ReaComp", True, "ReaSynth@1 ReaEQ@2 ReaComp@3")
    sorted_as("one", "Arp ReaSynth ReaEQ", True, "Arp@0 ReaSynth@1 ReaEQ@2")
    sorted_as("three", "Arp Vel Key ReaSynth ReaEQ", True, "Arp@0 Vel@1 Key@2 ReaSynth@3 ReaEQ@4")
    sorted_as(
        "two instruments: the first counts",
        "ReaSynth ReaEQ ReaSynth",
        True,
        "ReaSynth@1 ReaEQ@2 ReaSynth@3",
    )
    sorted_as("no instrument yet", "ReaEQ ReaComp", True, "ReaEQ@2 ReaComp@3")
    sorted_as("MIDI effects without an instrument", "Arp Vel ReaEQ", True, "Arp@0 Vel@1 ReaEQ@3")
    sorted_as("audio track", "ReaEQ ReaComp", False, "ReaEQ@0 ReaComp@1")
    sorted_as("empty track", "", True, "")

    # gaps and wrong places that somebody left
    m.run('fill(1,"ReaEQ ReaComp ReaDelay") midi_input(1,false) hint(1,0,1) hint(1,1,4) only(1)')
    eq("an audio track with gaps", slots(), "ReaEQ@1 ReaComp@4 ReaDelay@5")
    m.command("PLUGINS_SORT")
    eq("... has none afterwards", slots(), "ReaEQ@0 ReaComp@1 ReaDelay@2")
    m.run('fill(1,"Arp ReaSynth ReaEQ") hint(1,0,2) hint(1,2,7)')
    m.command("PLUGINS_SORT")
    eq("an instrument track with gaps", slots(), "Arp@0 ReaSynth@1 ReaEQ@2")
    m.run('fill(1,"ReaSynth ReaEQ ReaComp") hint(1,1,3) r.TrackFX_SetOffline(T(1),0,true)')
    m.command("PLUGINS_SORT")
    eq(
        "offline: it cannot leave its slot, the others follow it",
        slots(),
        "ReaSynth@0 ReaEQ@2 ReaComp@3",
    )
    note()
    m.command("PLUGINS_SORT")
    eq("... and that is not tried for ever", m.undo_name(), "before")

    # everything stays with its plug-in
    m.run("""fill(1,"Arp ReaSynth ReaEQ ReaComp") hint(1,2,5) hint(1,0,1)
        local t=T(1) r.TrackFX_SetParamNormalized(t,3,0,.31) r.TrackFX_SetParamNormalized(t,1,1,.62) r.TrackFX_SetEnabled(t,3,false)
        local e=r.GetFXEnvelope(t,3,2,true) r.InsertEnvelopePoint(e,1,.25,0,0,false,true) r.InsertEnvelopePoint(e,2,.75,0,0,false,true) r.Envelope_SortPoints(e)""")
    note()
    state, order = m.run(STATE % 1), m.run("return names(1)")
    ck("there is automation to lose", "p2 1.0000 0.2500" in state, state[:300])
    before = slots()
    m.command("PLUGINS_SORT")
    eq("sorted", slots(), "Arp@0 ReaSynth@1 ReaEQ@2 ReaComp@3")
    eq("the order stays", m.run("return names(1)"), order)
    eq("settings, bypass and automation stay", m.run(STATE % 1), state)
    undo()
    eq("... also after Undo", (slots(), m.run(STATE % 1)), (before, state))

    # an effect that does not count: here ReaGate, which belongs to the plug-in in front of it
    m.run('fill(1,"ReaEQ ReaGate ReaComp ReaDelay ReaGate ReaLimit")')
    ways = m.run("""local s=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_plugins.lua").slots
        s.that_count=function() return {0,2,3,5} end local o={}
        for i=0,5 do for _,d in ipairs{-1,1} do local a,b=s.past_neighbour(T(1),i,d) o[#o+1]=a..">"..tostring(b) end end return table.concat(o," ")""")
    eq(
        "a hidden effect is no neighbour, and stands for the one before it",
        ways,
        "0>nil 0>2 0>nil 0>2 2>0 2>4 3>2 3>5 3>2 3>5 5>3 5>nil",
    )

    # which tracks
    m.run('for i=1,4 do fill(i,"ReaSynth ReaEQ") end only(2)')
    m.command("PLUGINS_SORT")
    eq(
        "only the selected track",
        [slots(i) for i in (1, 2, 3)],
        ["ReaSynth@0 ReaEQ@1", "ReaSynth@1 ReaEQ@2", "ReaSynth@0 ReaEQ@1"],
    )
    m.run("r.Main_OnCommand(40297,0)")
    m.command("PLUGINS_SORT")
    eq("none selected: all", [slots(i) for i in (1, 2, 3, 4)], ["ReaSynth@1 ReaEQ@2"] * 4)
    undo()
    eq(
        "... in one step",
        [slots(i) for i in (1, 2, 3, 4)],
        ["ReaSynth@0 ReaEQ@1", "ReaSynth@1 ReaEQ@2", "ReaSynth@0 ReaEQ@1", "ReaSynth@0 ReaEQ@1"],
    )

    # moving a plug-in sorts in the same step
    m.run('fill(1,"Arp ReaSynth ReaEQ ReaComp") midi_input(1,true) only(1)')
    m.command("PLUGINS_SORT")
    note()
    m.point(1, "mcp.fxlist 0 fx:0")
    m.command("PLUGIN_DOWN")
    eq(
        "a MIDI effect moved behind the instrument leaves its slot free",
        slots(),
        "ReaSynth@1 Arp@2 ReaEQ@3 ReaComp@4",
    )
    eq("... one step", m.undo_name(), "ReaPertino: Move plug-in down")
    undo()
    eq(
        "... Undo takes both back",
        (slots(), m.undo_name()),
        ("Arp@0 ReaSynth@1 ReaEQ@2 ReaComp@3", "before"),
    )
    time.sleep(2.2)
    m.point(1, "mcp.fxlist 3 fx:3")
    m.command("PLUGIN_UP")
    eq("Audio FX moved among themselves", slots(), "Arp@0 ReaSynth@1 ReaComp@2 ReaEQ@3")

    # switched off: nothing is touched
    m.run('fill(1,"ReaSynth ReaEQ") r.Main_OnCommand(40267,0)')
    note()
    m.command("PLUGINS_SORT")
    eq(
        "sends grouped with the plug-ins: no slots",
        (slots(), m.undo_name()),
        ("ReaSynth@0 ReaEQ@1", "before"),
    )
    m.run("r.Main_OnCommand(40267,0) r.Main_OnCommand(40147,0)")
    m.command("PLUGINS_SORT")
    eq("the option is off", (slots(), m.undo_name()), ("ReaSynth@0 ReaEQ@1", "before"))
    m.run("r.Main_OnCommand(40147,0)")

    # what is saved comes back
    m.command("PLUGINS_SORT")
    path = m.run(
        'local p=r.GetResourcePath().."/slots.RPP" r.Main_SaveProjectEx(0,p,8) r.Main_openProject("noprompt:"..p) return p'
    )
    time.sleep(1)
    eq("a saved project keeps the slots", slots(), "ReaSynth@1 ReaEQ@2")
    os.remove(path)
    m.run("r.Main_OnCommand(40147,0)")
    time.sleep(0.4)
    rows = [what for what in m.things(1) if " fx:" in what]
    eq("without the option there are no gaps", rows, ["mcp.fxlist 0 fx:0", "mcp.fxlist 1 fx:1"])
    m.run("r.Main_OnCommand(40147,0)")
    eq("... and with it the slots are back", slots(), "ReaSynth@1 ReaEQ@2")


def click(m, T):
    ck = T.check
    eq = lambda what, got, want: ck(what, got == want, f"{got!r}, not {want!r}")
    slots = lambda i: m.run(f"return slots({i})")
    windows = lambda: re.findall(r"\(\d+, '(.*?)'\)", m.r.windows())
    menu_is_open = lambda: "menu" in windows()

    def places(i):
        """of all rows, also of those with a name. The free rows below tell where the first one is"""
        m.r.xkey("focus:Mixer")
        found = m.things(i)
        x, last = next(place for what, place in found.items() if what.startswith("mcp.fxlist 4"))
        height = round(16 * m.scale)
        return [(x, last - height * (4 - row)) for row in range(5)]

    def hover(place, seconds=0.5):
        # without a window manager the main window comes in front when a menu closes
        m.r.xkey("focus:Mixer")
        m.keys.move(*place)
        time.sleep(seconds)

    def choose(*keys):
        ck("... a menu opens", wait(menu_is_open), windows())
        time.sleep(0.2)
        for key in keys:
            m.keys.press(key, seen=False)
            time.sleep(0.15)
        ck("... and closes", wait(lambda: not menu_is_open()), windows())
        time.sleep(0.6)

    def undo():
        """REAPER itself makes a step when a script closes the window of a plug-in"""
        while m.undo_name().startswith("Close FX"):
            m.run("r.Undo_DoUndo2(0)")
        m.run("r.Undo_DoUndo2(0)")

    def sort_plugins():
        """registers the script first, because only our keys bring its command"""
        m.run(
            'r.Main_OnCommand(r.AddRemoveReaScript(true,0,r.GetResourcePath().."/Scripts/ReaPertino/reapertino_plugins_sort.lua",true),0)'
        )
        m.r.rounds()

    close = "for t=1,4 do for k=0,r.TrackFX_GetCount(T(t))-1 do r.TrackFX_Show(T(t),k,2) end end "

    m.run(
        'for i=1,4 do midi_input(i,true) end fill(1,"ReaEQ ReaComp ReaDelay") fill(3,"ReaSynth") only(1)'
    )
    sort_plugins()
    time.sleep(0.5)
    row = places(2)
    far = (1000, 700)

    hover(far)
    hover(row[1])
    m.keys.click(*row[1])
    choose("Down", "Return")
    eq("Instrument: into its slot, on the strip under the mouse", slots(2), "ReaSamplOmatic5000@1")
    eq("... the name of the step", m.undo_name(), "ReaPertino: Insert ReaSamplOmatic5000")
    eq(
        "... no other track",
        (slots(1), slots(3), slots(4)),
        ("ReaEQ@2 ReaComp@3 ReaDelay@4", "ReaSynth@0", ""),
    )
    m.run(close)
    hover(far)
    hover(row[0])
    m.keys.click(*row[0])
    choose("Down", "Return")
    ck(
        "MIDI FX: in front of the instrument",
        re.fullmatch(r"\S+@0 ReaSamplOmatic5000@1", slots(2)),
        slots(2),
    )
    undo()
    eq("one Undo takes it away", slots(2), "ReaSamplOmatic5000@1")
    undo()
    eq("... the next one the instrument", slots(2), "")

    before = m.undo_name()
    hover(far)
    hover(row[0])
    m.keys.click(*row[0])
    choose("Escape")
    eq("a menu closed without a choice", (slots(2), m.undo_name()), ("", before))

    hover(row[3])
    m.keys.click(*row[3])
    ck(
        "a free row without a name: REAPER's own window",
        wait(lambda: "Add FX to Track 2" in windows()),
        windows(),
    )
    ck("... and not our menu", not menu_is_open())
    m.r.xkey("focus:Add FX to Track 2", "Escape")
    wait(lambda: "Add FX to Track 2" not in windows())

    # dropping a plug-in on a name. A copy, as everywhere in REAPER
    from_row = places(1)

    def drag(start, end, rest):
        m.r.xkey("focus:Mixer")
        m.keys.move(*start)
        time.sleep(0.6)
        m.keys.button(1, 1)
        for i in range(1, 11):
            m.keys.move(*(a + (b - a) * i // 10 for a, b in zip(start, end)))
            time.sleep(0.03)
        time.sleep(rest)
        m.keys.button(1, 0)
        time.sleep(0.6)

    for rest in (0.1, 0.5, 2.5):
        m.run('fill(2,"")')
        time.sleep(0.5)
        drag(from_row[2], row[1], rest)
        eq(f"dropped on Instrument after {rest} s", slots(2), "ReaEQ@1")
        m.run('fill(2,"")')
        time.sleep(0.5)
        drag(from_row[3], row[0], rest)
        eq(f"dropped on MIDI FX after {rest} s", slots(2), "ReaComp@0")
    drag(from_row[2], from_row[0], 0.5)
    eq("on a name of the same strip", slots(1), "ReaEQ@0 ReaComp@1 ReaDelay@2")
    sort_plugins()
    m.run('fill(2,"")')
    time.sleep(0.5)

    # the mouse came over a plug-in, but nothing was dragged
    hover(from_row[2])
    hover(row[1], 1.2)
    m.keys.click(*row[1])
    choose("Escape")

    # out of the FX browser
    m.run("r.Main_OnCommand(40271,0)")
    browser = lambda: "Add FX to Track 2" in windows()
    ck("the FX browser is open", wait(browser), windows())
    X, Y = 750, 400
    m.run(
        f'r.BR_Win32_SetWindowPos(r.BR_Win32_FindWindowEx("0","0","","Add FX to Track 2",false,true),"HWND_TOP",{X},{Y},742,366,0)'
    )
    time.sleep(0.6)
    third_plugin = (X + 230, Y + 103)
    for row_there, rest in ((1, 0.2), (0, 1.5)):
        drag(third_plugin, row[row_there], rest)
        eq(f"dragged out of the FX browser on row {row_there}", slots(2), f"ReaCast@{row_there}")
        m.run(close + 'fill(2,"")')
        time.sleep(0.5)
    m.r.xkey("focus:Add FX to Track 2", "Escape")
    wait(lambda: not browser())

    # a frozen track cannot change its plug-ins
    m.run(
        """fill(2,"ReaSynth") local t=T(2) local it=r.CreateNewMIDIItemInProj(t,0,1) r.MIDI_InsertNote(r.GetActiveTake(it),false,false,0,900,0,60,90) r.SetOnlyTrackSelected(t) r.Main_OnCommand(41223,0)""",
        timeout=60,
    )
    time.sleep(0.8)
    frozen, before = slots(2), m.undo_name()
    hover(row[0])
    m.command("SLOT_MIDI")
    time.sleep(0.5)
    eq(
        "frozen: nothing changes",
        (slots(2), m.undo_name(), menu_is_open()),
        (frozen, before, False),
    )


CHAINS = {  # track: plug-ins, MIDI input, which names stand there when there is room, rows above the line
    1: ("", True, "MIDI FX, Instrument", 2),
    2: ("ReaSynth", False, "MIDI FX", 2),
    3: ("Arp ReaSynth ReaEQ", True, "", 2),
    4: ("Arp Vel Key ReaSynth", True, "", 4),
    5: ("ReaEQ ReaComp", False, "", 0),
    6: ("ReaEQ ReaComp", True, "MIDI FX, Instrument", 2),
    7: ("ReaSynth ReaEQ ReaComp ReaDelay ReaGate ReaLimit ReaVerbate ReaXcomp", True, "MIDI FX", 2),
    8: ("Live ReaSynth ReaEQ", False, "MIDI FX", 3),  # the effect of Live Loops has the first row
}


def look(m, T):
    ck = T.check
    eq = lambda what, got, want: ck(what, got == want, f"{got!r}, not {want!r}")
    scale = m.scale
    away = (int(1900 * scale), int(1000 * scale))
    shot_file = os.path.join(m.r.dir, "slots.png")
    # the helper ends, and the test calls its job itself: so it knows when the picture is right
    m.run('r.SetExtState("ReaPertinoLive","ControlBarState","test",false)')
    time.sleep(0.5)
    m.run("for i=1,4 do r.InsertTrackAtIndex(4,false) end")

    def fill_tracks():
        m.run(
            " ".join(
                f'fill({i},"{plugins}") midi_input({i},{str(midi).lower()})'
                for i, (plugins, midi, *_) in CHAINS.items()
            )
            + " r.Main_OnCommand(40297,0) r.TrackList_AdjustWindows(false)"
        )
        m.command("PLUGINS_SORT")

    fill_tracks()
    m.keys.move(*away)

    def picture():
        time.sleep(0.4)
        m.r.shot(shot_file)
        return Image.open(shot_file).convert("RGB")

    def update():
        """{track: number that the theme gets}"""
        numbers = m.run("""NAMES=NAMES or dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_mixer_names.lua") NAMES.update(true)
            local o={} for i=0,499 do local n,_,v=r.ThemeLayout_GetParameter(i) if not n then break end local k=n:match("^lgSlots(%d+)$") if k and tonumber(k)>=1 and tonumber(k)<=8 then o[#o+1]=k.."="..v end end return table.concat(o," ")""")
        return {int(k): int(v) for k, v in (x.split("=") for x in numbers.split())}

    def without_names():
        m.run(
            'for i=0,499 do local n=r.ThemeLayout_GetParameter(i) if not n then break end if n:find("^lgSlots") then r.ThemeLayout_SetParameter(i,0,false) end end r.TrackList_AdjustWindows(false)'
        )

    def rows_of(track):
        """{row: (x, y, plug-in or None)}"""
        rows = {}
        for what, place in m.things(track).items():
            row = re.match(r"mcp\.fxlist (\d+)(?: fx:(\d+))?$", what)
            if row:
                rows[int(row[1])] = (*place, row[2])
        return rows

    lists_scrolled = set()

    def look_for_names(what):
        """({track: {rows with a name}}, [(track, row with a plug-in behind a name)]), as the numbers in the theme are now"""
        with_names = picture()
        without_names()
        plain = picture()
        seen, covered = {}, []
        half = int(6 * scale)
        for track in CHAINS:
            seen[track] = set()
            for row, (x, y, plugin) in rows_of(track).items():
                box = (x - int(16 * scale), y - half, x + int(24 * scale), y + half)
                if ImageChops.difference(with_names.crop(box), plain.crop(box)).getbbox():
                    seen[track].add(row)
                    if plugin:
                        covered.append((track, row))
            # where REAPER finds the list but no row of it is the scroll bar
            bar = m.run(
                f"""local _,p=r.GetSetMediaTrackInfo_String(T({track}),"P_UI_RECT:mcp.custom.slotPlace","",false) local x,y,w=p:match("(%d+) (%d+) (%d+)") if not x then return "" end
                local o={{}} for i=x,x+w-1 do local _,t=r.GetThingFromPoint(i,y) if t=="mcp.fxlist" then o[#o+1]=math.floor(i) end end return (o[1] or "").." "..(o[#o] or "").." "..y"""
            ).split()
            if len(bar) == 3:
                left, right, top = map(int, bar)
                box = (left, top, right + 1, top + int(30 * scale))
                if ImageChops.difference(with_names.crop(box), plain.crop(box)).getbbox():
                    covered.append((track, "scroll bar"))
        if covered and os.environ.get("KEEP"):
            both = Image.new("RGB", (with_names.width, 700))
            both.paste(with_names.crop((0, 0, with_names.width, 350)), (0, 0))
            both.paste(plain.crop((0, 0, plain.width, 350)), (0, 350))
            both.save(f"{os.environ['KEEP']}/{what}.png".replace(" ", "_"))
        return seen, covered

    def turn_wheel(tracks, button):
        for track in tracks:
            rows = rows_of(track)
            x, y, _ = rows[max(rows)]
            m.keys.move(x, y)
            for _ in range(4):
                m.keys.button(button, 1)
                m.keys.button(button, 0)
                time.sleep(0.05)
        time.sleep(0.2)
        m.keys.move(*away)

    def check(what, full=False):
        """full: there is room for the names of all tracks but the long one"""
        numbers = update()
        seen, covered = look_for_names(what)
        eq(f"{what}: no name on a plug-in", covered, [])
        if full:
            for track, (_, _, names, above) in CHAINS.items():
                if track == 7:
                    continue
                want = {1 if track == 8 else 0} if "MIDI" in names else set()
                want |= {above - 1} if "Instrument" in names else set()
                eq(f"{what}: names on track {track}", seen[track], want)
                eq(f"{what}: rows above the line on track {track}", numbers[track] & 31, above)
        # when a list has been scrolled its names go, and they come back with the first row
        tracks = [t for t in CHAINS if seen[t]]
        before = {t: rows_of(t) for t in tracks}
        turn_wheel(tracks, 5)
        scrolled = [t for t in tracks if rows_of(t) != before[t]]
        eq(
            f"{what}: the lists with a scroll bar are known",
            [t for t in tracks if numbers[t] & 262144],
            scrolled,
        )
        if scrolled:
            lists_scrolled.add(len(scrolled))
            update()
            now, covered = look_for_names(what + ", scrolled")
            eq(f"{what}, scrolled: no name on a plug-in", covered, [])
            eq(f"{what}, scrolled: no names", [t for t in scrolled if now[t]], [])
            turn_wheel(scrolled, 4)
            eq(f"{what}: back again", update(), numbers)
        return seen

    def size(height):
        m.size(int(860 * scale), int(height * scale))

    def share(value):
        m.run(
            f'for i=1,8 do r.SetMediaTrackInfo_Value(T(i),"F_MCP_SENDRGN_SCALE",{value}) end r.TrackList_AdjustWindows(false)'
        )
        time.sleep(0.3)

    for layout in ("", "Narrow"):
        m.run(
            f'for i=1,8 do r.GetSetMediaTrackInfo_String(T(i),"P_MCP_LAYOUT","{layout}",true) end'
        )
        name = layout or "normal"
        full_height = 560
        size(full_height)
        share(0.5)
        check(f"{name}", full=True)
        if not layout:
            names_at_some_height = set()
            for height in (300, 340, 380, 420, 460, 500):
                size(height)
                seen = check(f"{name}, {height} high")
                names_at_some_height.add(bool(seen[1]))
            ck("low strips have no names, higher ones do", len(names_at_some_height) == 2)
            size(full_height)
        for part in (0.15, 0.35, 0.65, 0.85):
            share(part)
            check(f"{name}, sends {part}")
        share(0.5)
    ck("some lists with names could be scrolled", lists_scrolled)

    # every track has a number of its own in the theme, up to track 269. Every second one has a name
    m.size(int(1240 * scale), int(560 * scale))
    for before in (0, 90, 247):
        m.run(
            f"""r.PreventUIRefresh(1) for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end for i=1,{before}+24 do r.InsertTrackAtIndex(i-1,false)
            if i<={before} then r.SetMediaTrackInfo_Value(T(i),"B_SHOWINMIXER",0) else r.GetSetMediaTrackInfo_String(T(i),"P_MCP_LAYOUT","Narrow",true) midi_input(i,i%2==1) end end r.PreventUIRefresh(-1) r.TrackList_AdjustWindows(false)""",
            timeout=60,
        )
        time.sleep(1)
        update()
        with_names = picture()
        without_names()
        plain = picture()
        y = m.things(before + 1)["mcp.fxlist 3"][1] - 3 * int(16 * scale)
        step = int((50 if m.variant == "classic" else 49) * scale)
        seen = [
            before + 1 + i
            for i in range(24)
            if ImageChops.difference(
                *(
                    p.crop((i * step + 8, y - 5, (i + 1) * step - 8, y + 5))
                    for p in (with_names, plain)
                )
            ).getbbox()
        ]
        want = [i for i in range(before + 1, before + 25) if i % 2 and i <= 269]
        eq(f"tracks {before + 1} to {before + 24}: the right ones", seen, want)
    m.run(
        "for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end for i=1,8 do r.InsertTrackAtIndex(i-1,false) end"
    )
    fill_tracks()
    m.keys.move(*away)

    # views where the rows are not what we think: no names at all
    size(560)
    m.run('for i=1,8 do r.GetSetMediaTrackInfo_String(T(i),"P_MCP_LAYOUT","",true) end')
    for action, what in (
        (40549, "without plug-ins"),
        (40910, "with parameters of plug-ins"),
        (40267, "sends grouped with the plug-ins"),
        (40147, "without the option for empty slots"),
    ):
        m.run(f"r.Main_OnCommand({action},0)")
        time.sleep(0.3)
        eq(what + ": nothing", set(update().values()), {0})
        m.run(f"r.Main_OnCommand({action},0)")
    m.run("r.Main_OnCommand(40557,0)")
    time.sleep(0.4)
    check("without sends", full=True)


def live(m, T):
    def eq(what, got, want):
        if isinstance(want, str):
            got, want = in_order(got), in_order(want)
        T.check(what, got == want, f"{got!r}, not {want!r}")

    slots = lambda track: m.run(f"return slots({track})")
    P = 'local P=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_plugins.lua") '

    m.run(
        """fill(1,"Live ReaEQ ReaComp") fill(2,"Live ReaSynth ReaEQ") fill(3,"Live Arp Vel ReaSynth ReaEQ") fill(4,"Live ReaEQ")
        midi_input(4,true) r.Main_OnCommand(40297,0)"""
    )
    m.command("PLUGINS_SORT")
    eq("an audio track", slots(1), "Live@0 ReaEQ@1 ReaComp@2")
    eq("an instrument, the slot for MIDI FX is free", slots(2), "Live@0 ReaSynth@2 ReaEQ@3")
    eq("with MIDI effects", slots(3), "Live@0 Arp@1 Vel@2 ReaSynth@3 ReaEQ@4")
    eq("a MIDI input without an instrument", slots(4), "Live@0 ReaEQ@3")

    def move(track, plugin, direction):
        things = m.things(track)
        thing = next(t for t in things if t.endswith(f" fx:{plugin}"))
        m.keys.move(24, 300)
        m.keys.move(*things[thing])
        time.sleep(0.2)
        m.command("PLUGIN_" + direction)
        return m.run(f"return names({track})")

    if HAS_SLOTS:
        before = m.undo_name()
        eq("nothing moves past it", move(1, 1, "UP"), "Live ReaEQ ReaComp")
        eq("it does not move itself", move(1, 0, "DOWN"), "Live ReaEQ ReaComp")
        eq("... without a step", m.undo_name(), before)
        eq("the others move", move(1, 1, "DOWN"), "Live ReaComp ReaEQ")
        eq("... and back", move(1, 2, "UP"), "Live ReaEQ ReaComp")
        eq("a MIDI effect stays behind it", move(3, 2, "UP"), "Live MIDI MIDI ReaSynth ReaEQ")
        eq("... in the first slot for MIDI FX", slots(3), "Live@0 Vel@1 Arp@2 ReaSynth@3 ReaEQ@4")
    else:
        T.skip("moving the others with the mouse over them", NO_MOVING)

    # a plug-in that is added at the first place, as by the Inspector
    m.run(P + 'P.slots.add(T(2),"JS: MIDI Arpeggiator",0)')
    eq("a new one goes behind it", slots(2), "Live@0 Arp@1 ReaSynth@2 ReaEQ@3")
    m.run(P + 'P.slots.add(T(4),"JS: MIDI Arpeggiator",P.slots.places(T(4)).midi_effects)')
    eq("... also without an instrument", slots(4), "Live@0 Arp@1 ReaEQ@3")
    eq("the place for an instrument", m.run(P + "return P.behind_midi_effects(T(4),0)"), "2")
    m.run('fill(1,"ReaEQ Live ReaComp") ' + P + "P.slots.settle(T(1))")
    eq("one that was moved comes back", slots(1), "Live@0 ReaEQ@1 ReaComp@2")
    m.run("r.TrackFX_SetOffline(T(1),0,true)")
    eq("offline it is known too", m.run(P + "return P.slots.first_place(T(1))"), "1")
    m.run("r.TrackFX_SetOffline(T(1),0,false)")

    # channel strip settings
    m.run(P + 'P.save(T(1),"with cells") P.load(T(4),"with cells.RfxChain","all")')
    text = open(m.r.dir + "/FXChains/with cells.RfxChain").read()
    eq("a setting is saved without it", ("live_loops" in text, "ReaEQ" in text), (False, True))
    eq("it stays when a setting is loaded", m.run("return names(4)"), "Live ReaEQ ReaComp")
    eq(
        "it is not among the plug-ins to choose from",
        m.run(
            P
            + 'for _,p in ipairs(P.all(true)) do if p.short:find("Live Loops") then return "listed" end end return "no"'
        ),
        "no",
    )
    eq(
        "the Smart Controls have no part for it",
        m.run(
            'local E=dofile(r.GetResourcePath().."/Scripts/ReaPertino/reapertino_smart_engine.lua") local o={} for _,b in ipairs(E.layout(T(1)).blocks) do o[#o+1]=b.name end return table.concat(o," ")'
        ),
        "ReaEQ ReaComp",
    )


def old(m, T):
    """any REAPER: before 7.75 there are no names, and the commands change nothing"""
    has_slots = m.run("return r.GetToggleCommandState(40147)") == "1"
    time.sleep(0.5)
    m.run('fill(1,"ReaSynth ReaEQ") midi_input(1,true) midi_input(2,true) only(1)')
    before = m.undo_name()
    time.sleep(1)
    numbers = m.run(
        'local n=0 for i=0,499 do local k,_,v=r.ThemeLayout_GetParameter(i) if not k then break end if k:find("^lgSlots") and v~=0 then n=n+1 end end return n'
    )
    T.check("names only where the lists have slots", (numbers == "2") == has_slots, numbers)
    m.command("PLUGINS_SORT")
    T.check(
        "sorting makes a step only there",
        (m.undo_name() == "ReaPertino: Sort plug-ins") == has_slots
        and (has_slots or m.undo_name() == before),
        m.undo_name(),
    )
    T.check("the plug-ins stay in order", m.run("return names(1)") == "ReaSynth ReaEQ")
    m.keys.move(24, 60)
    for command in ("PLUGIN_UP", "PLUGIN_DOWN", "PLUGIN_DOWN"):
        m.command(command)
    if not has_slots:
        T.check("moving is not possible", m.run("return names(1)") == "ReaSynth ReaEQ")
        T.check("... without a step", m.undo_name() == before, m.undo_name())


def main():
    T = Report("mixer slots " + " ".join(sys.argv[1:]))
    options = sys.argv[2:]
    scale = next((float(x) for x in options if x[0].isdigit()), None)
    variant = "classic" if "classic" in options else "dark13"
    big = {"scale": scale, "size": (int(1920 * scale), int(1080 * scale))} if scale else {}
    parts = ("--no-keys",) if "without-keys" in options else ()
    if not HAS_SLOTS and PART in ("move", "sort", "click", "look"):
        T.skip("all of it", NO_MOVING if PART == "move" else NO_SLOTS)
        return T.end()
    with installed(0, variant=variant, more=parts, **big) as r:
        m = Mixer(r)
        m.scale, m.variant = scale or 1, variant
        {"move": move, "sort": sort, "live": live, "click": click, "look": look, "old": old}[PART](
            m, T
        )
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
