#!/usr/bin/env python3
"""The freeze button (snowflake) in the track header, used with the mouse: it freezes and unfreezes, lights up, keeps the selection, is one undo step, treats
stacks right, and has its place at every width and height.
  python3 tests/test_freeze.py act|look [classic|dark13] [folder for pictures]"""

from common import *
from PIL import Image

sys.path.insert(0, ROOT + "/theme")
from kit import Ctx

PART = (sys.argv + ["act"])[1] if len(sys.argv) > 1 else "act"
VAR = (sys.argv + [""] * 2)[2] or "dark13"
OUT = sys.argv[3] if len(sys.argv) > 3 else None
LUA = """local r=reaper local function T(i) return r.GetTrack(0,i-1) end local function V(i,k) return math.floor(r.GetMediaTrackInfo_Value(T(i),k)) end
local function add(name,depth,notes,h) local n=r.CountTracks(0) r.InsertTrackAtIndex(n,false) local t=T(n+1) r.GetSetMediaTrackInfo_String(t,"P_NAME",name,true) r.SetMediaTrackInfo_Value(t,"I_FOLDERDEPTH",depth) r.SetMediaTrackInfo_Value(t,"I_HEIGHTOVERRIDE",h or 48)
  if notes then r.TrackFX_AddByName(t,"ReaSynth",false,-1) local it=r.CreateNewMIDIItemInProj(t,0,1) r.MIDI_InsertNote(r.GetActiveTake(it),false,false,0,900,0,60,90) end return t end
"""
# 1 Strings  2 Stack(3 A, 4 B muted, 5 C feeds the reverb)  6 Reverb, no regions  7 Bass  8 Old stack(9 D)
SCENE = """for i=r.CountTracks(0),1,-1 do r.DeleteTrack(T(i)) end add("Strings",0,true) add("Stack",1) add("A",0,true) add("B",0,true) add("C",-1,true) add("Reverb",0) add("Bass",0,true) add("Old stack",1) add("D",-1,true)
r.SetMediaTrackInfo_Value(T(4),"B_MUTE",1) r.CreateTrackSend(T(5),T(6)) r.SetOnlyTrackSelected(T(7)) r.TrackList_AdjustWindows(false) r.UpdateArrange() r.Undo_OnStateChangeEx("scene",-1,-1)"""


def main():
    T = Report(f"freeze {PART} {VAR}")
    ck = T.check
    with installed(0, variant=VAR) as r:
        r.close_about()
        run = lambda c, **k: r.lua(LUA + c, **k)
        run("if r.GetToggleCommandState(40078)==1 then r.Main_OnCommand(40078,0) end " + SCENE)
        time.sleep(1)

        # where things are: asked from REAPER itself
        def place(i, what):
            v = run(f'''local y0,x0 for x=100,500,50 do for y=60,900 do local t,s=r.GetThingFromPoint(x,y) if t==T(1) and s:match("^tcp") then y0=y-V(1,"I_TCPY") break end end if y0 then break end end if not y0 then return "" end
              local a,b,c,d local y1=y0+V({i},"I_TCPY") for y=y1,y1+V({i},"I_TCPH")-1 do for x=0,700 do local t,s=r.GetThingFromPoint(x,y) if t==T({i}) and s:match("^tcp%.([%w%._]+)")=="{what}" then a=math.min(a or x,x) b=math.min(b or y,y) c=math.max(c or x,x) d=math.max(d or y,y) end end end
              return a and a.." "..b.." "..c.." "..d or ""''')
            return tuple(int(x) for x in v.split())

        # REAPER tells the place of its own buttons only. Ours stands beside them: M and S, gap, R and I, gap
        def button(i):
            m = place(i, "mute")
            return m and (m[0] + 84, m[1], m[0] + 101, m[3])

        if PART == "act":
            act(r, ck, run, button)
        else:
            look(r, ck, run, place, button)
    return T.end()


def act(r, ck, run, button):
    k = Keys(r.d)
    B = {i: button(i) for i in range(1, 10)}
    ck("every track has the button", all(B.values()), B)
    if not all(B.values()):
        return

    def click(i):
        a, b, c, d = B[i]
        k.click((a + c) // 2, (b + d) // 2)

    state = lambda: run(
        'local o={} for i=1,r.CountTracks(0) do o[i]=V(i,"I_FREEZECOUNT")..V(i,"B_MUTE") end return table.concat(o," ")'
    )
    sel = lambda: run(
        'local o="" for i=1,r.CountTracks(0) do if V(i,"I_SELECTED")==1 then o=o..i end end return o'
    )
    undo = lambda: run('return r.Undo_CanUndo2(0) or ""')
    fx = lambda i: run(
        f'return r.TrackFX_GetCount(T({i})).." "..r.CountTrackMediaItems(T({i})).." "..tostring(r.TakeIsMIDI(r.GetActiveTake(r.GetTrackMediaItem(T({i}),0))))'
    )

    def until(want):
        return wait(lambda: state() == want, 6, 0.1), state()

    def back():
        run("r.Undo_DoUndo2(0)")

    select = lambda *t: run(
        "r.SetOnlyTrackSelected(T(%d)) " % t[0]
        + " ".join(f"r.SetTrackSelected(T({i}),true)" for i in t[1:])
    )
    S0 = "00 00 00 01 00 00 00 00 00"
    ck("the scene", state() == S0, state())
    select(7)
    click(1)
    ok, s = until("10 " + S0[3:])
    ck("a click freezes the track under the mouse", ok, s)
    ck("... and selects it (REAPER does that for all buttons of a theme)", sel() == "1", sel())
    ck("... it is audio now, without plug-ins", fx(1) == "0 1 false", fx(1))
    ck("... one step with a name", undo() == "ReaPertino: Freeze track", undo())
    click(1)
    ok, s = until(S0)
    ck("another click brings it back", ok, s)
    ck("... MIDI and plug-in are there again", fx(1) == "1 1 true", fx(1))
    ck("... one step", undo() == "ReaPertino: Unfreeze track", undo())
    back()
    ok, s = until("10 " + S0[3:])
    ck("Undo freezes it again", ok, s)
    back()
    ok, s = until(S0)
    ck("a second Undo: as at the beginning", ok and fx(1) == "1 1 true", (s, fx(1)))
    # a stack
    F2 = "00 10 01 01 00 00 00 00 00"
    click(2)
    ok, s = until(F2)
    ck("a stack: its tracks are muted, but not the one that feeds the reverb", ok, s)
    click(2)
    ok, s = until(S0)
    ck("... back: B was muted before and stays muted", ok, s)
    click(2)
    until(F2)
    back()
    ok, s = until(S0)
    ck("... one Undo takes back all of it", ok, s)
    # frozen earlier with REAPER's command, its tracks muted by hand
    run(
        'r.SetOnlyTrackSelected(T(8)) r.Main_OnCommand(41223,0) r.SetMediaTrackInfo_Value(T(9),"B_MUTE",1)'
    )
    click(8)
    ok, s = until(S0)
    ck("a stack that was frozen and muted without the button sounds again", ok, s)
    # nothing to freeze
    u = undo()
    click(6)
    time.sleep(1)
    ck(
        "a track without regions: nothing happens, no step",
        state() == S0 and undo() in (u, "Change track selection"),
        (state(), undo()),
    )
    # nothing to hear: REAPER would show a window "Nothing to render!"
    for what, code in (
        ("only muted regions", 'r.SetMediaItemInfo_Value(r.GetTrackMediaItem(T(1),0),"B_MUTE",%d)'),
        ("a muted track", 'r.SetMediaTrackInfo_Value(T(1),"B_MUTE",%d)'),
    ):
        run(code % 1 + ' r.Undo_OnStateChangeEx("muted",-1,-1)')
        select(1)
        run('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_FREEZE_ON"),0)', timeout=20)
        r.rounds(8)
        ck(
            f"{what}: nothing happens, no step",
            state()[0] == "0" and undo() == "muted",
            (state(), undo()),
        )
        run("r.Undo_DoUndo2(0)")
    # several
    select(1, 7)
    click(7)
    ok, s = until("10 00 00 01 00 00 10 00 00")
    ck("a click on one of the selected tracks freezes all of them", ok, s)
    ck("... they stay selected", sel() == "17", sel())
    click(1)
    ok, s = until(S0)
    ck("... and unfreezes all of them", ok, s)
    select(2, 3)
    click(2)
    ok, s = until(F2)
    ck("stack and a track in it: only the stack is frozen", ok, s)
    click(2)
    ok, s = until(S0)
    ck("... and back", ok, s)
    # without the button
    cmd = lambda n: run(f'r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_FREEZE_{n}"),0)')
    select(2)
    cmd("ON")
    ok, s = until(F2)
    ck("Freeze of the right-click menu does the same with a stack", ok, s)
    u = undo()
    cmd("ON")
    time.sleep(0.5)
    ck("... it does not freeze it twice", state() == F2 and undo() == u, (state(), undo()))
    cmd("OFF")
    ok, s = until(S0)
    ck("... Unfreeze gives the sound back to its tracks", ok, s)
    u = undo()
    cmd("OFF")
    time.sleep(0.5)
    ck("... nothing more to unfreeze: no step", state() == S0 and undo() == u, (state(), undo()))


def look(r, ck, run, place, button):
    C = Ctx(VAR)
    blue = C.track["fx"]
    n = [0]
    near = lambda a, b, t=8: max(abs(p - q) for p, q in zip(a, b)) <= t

    def grab():
        n[0] += 1
        f = f"{OUT or r.dir}/freeze-{VAR}-{n[0]}.png"
        r.shot(f)
        return Image.open(f).convert("RGB")

    a, b, c, d = button(1)
    m = place(1, "mute")
    mon = place(1, "recmon")
    pill = place(1, "volume")
    ck(
        "M is 18 x 17 px, and so is the place of the button",
        (c - a + 1, d - b + 1) == (18, 17),
        (a, b, c, d),
    )
    ck("beside I with a gap of 6 px", mon and a - mon[2] - 1 == 6, (mon, a))
    ck("left of the volume", pill and pill[0] - c >= 6, (pill, c))
    im = grab()
    p = im.load()
    ck("not lit", not near(p[a + 2, b + 3], blue, 20), p[a + 2, b + 3])

    def whole(q):  # a flat button with a light drawing, in exactly this place
        a, b, c, d = q
        f = p[a + 2, b + 3]
        w = [(x, y) for x in range(a, c + 1) for y in range(b, d + 1) if min(p[x, y]) > 150]
        return (
            all(near(p[x, y], f, 6) for x, y in ((a + 9, b), (a + 9, d), (a, b + 8), (c, b + 8)))
            and not any(
                near(p[x, y], f, 3)
                for x, y in ((a + 9, b - 1), (a + 9, d + 1), (a - 1, b + 8), (c + 1, b + 8))
            )
            and len(w) > 12
            and abs((min(x for x, _ in w) + max(x for x, _ in w)) / 2 - (a + c) / 2) <= 1
            and abs((min(y for _, y in w) + max(y for _, y in w)) / 2 - (b + d) / 2) <= 1
        )

    ck("a flat button with a drawing in its middle", whole((a, b, c, d)))
    run("r.SetOnlyTrackSelected(T(1)) r.Main_OnCommand(41223,0) r.SetOnlyTrackSelected(T(7))")
    time.sleep(2.5)
    im = grab()
    p = im.load()
    ck(
        "frozen with a command of REAPER: the button is lit in blue, at the same place",
        near(p[a + 2, b + 3], blue, 20) and whole((a, b, c, d)),
        p[a + 2, b + 3],
    )
    q = button(2)
    ck(
        "the track below is not lit",
        not near(p[q[0] + 2, q[1] + 3], blue, 20),
        p[q[0] + 2, q[1] + 3],
    )
    # every height: inside the track, not over another control
    for h in (24, 30, 37, 38, 50, 66, 100, 130):
        run(
            f'r.SetMediaTrackInfo_Value(T(1),"I_HEIGHTOVERRIDE",{h}) r.TrackList_AdjustWindows(false)'
        )
        time.sleep(0.3)
        q = button(1)
        im = grab()
        p = im.load()
        v = [place(1, e) for e in ("recmon", "volume", "env", "fx", "label")]
        ck(f"{h} px high: whole", q and whole(q), q)
        ck(
            f"{h} px high: over nothing else",
            q and all(not o or o[2] < q[0] or o[0] > q[2] or o[3] < q[1] or o[1] > q[3] for o in v),
            (q, v),
        )


if __name__ == "__main__":
    sys.exit(main())
