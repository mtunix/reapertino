#!/usr/bin/env python3
"""MIDI Transform (scripts/reapertino_transform_*.lua, the window is scripts/reapertino_panel_transform.lua).
test_transform.py sets (presets, limits, a set as text), conditions, operations, presets (each against a calculation in Python, random notes), regions (loops, takes, play rate, pooled and
locked regions, trimmed edges, files, tempo), safe (one undo step or none, controllers byte for byte), panel (mouse, keys and menus), around (the selection, sets of the user, the piano roll), wm (with i3, in a hidden display and with its own configuration; skipped without i3), look [classic] (100, 150 and 200%)"""

from common import *
import contextlib, random, re, struct, subprocess
from PIL import Image
from test_newtracks import I3
from test_lists import CODE, READ, put, raw, stream, unstream

ENGINE = ROOT + "/scripts/reapertino_transform_engine.lua"
Q = 960  # ticks of a quarter note
SETUP = (
    CODE
    + READ
    + f"""
TE=dofile("{ENGINE}") TS=TE.Sets
"""
    + r"""
function TRACK() local n=r.CountTracks(0) r.InsertTrackAtIndex(n,false) return r.GetTrack(0,n) end
-- a region with its notes in quarter notes from the start of the region: {start, length, pitch, velocity, channel, selected}
function REGION(track,q,length,notes) local it=r.CreateNewMIDIItemInProj(track,q,q+length,true) local tk=r.GetActiveTake(it) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0)
  local x0=r.MIDI_GetPPQPosFromProjQN(tk,q) for _,n in ipairs(notes) do r.MIDI_InsertNote(tk,n[6] or false,false,math.floor(x0+n[1]*960+.5),math.floor(x0+(n[1]+n[2])*960+.5),(n[5] or 1)-1,n[3],n[4],true) end r.MIDI_Sort(tk) return it,tk end
function NOTES(tk) local o={} local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,s,m,a,b,c,p,v=r.MIDI_GetNote(tk,i) o[#o+1]=("%d %d %d %d %d%s"):format(a//1,(b-a)//1,p,v,c+1,s and "*" or "") end table.sort(o,function(x,y) return tonumber(x:match("%d+"))*1000+tonumber(x:match("%d+ %d+ (%d+)"))<tonumber(y:match("%d+"))*1000+tonumber(y:match("%d+ %d+ (%d+)")) end) return table.concat(o,"\n") end
function GO(text,what,seed,scope) local set=TS.from_text(text) local plan local before=r.Undo_CanUndo2(0) STEP("MIDI Transform",function() local ok,p=TE.apply(scope or "regions",set,what,seed or 1) plan=p DONE=ok return ok end)
  return ("%s %d %d %d %d"):format(tostring(DONE),plan.selected,plan.changed,plan.stays,plan.behind) end
function ONLY(...) r.SelectAllMediaItems(0,false) for _,it in ipairs{...} do r.SetMediaItemSelected(it,true) end end
function FRESH() EMPTY() T1=TRACK() T2=TRACK() r.GetSet_LoopTimeRange2(0,true,true,0,0,false) end
"""
)


@contextlib.contextmanager
def engine():
    with lab(sws=True, ini={"undomaxmem": 100, "undomask": 0, "midioctoffs": 0}) as r:
        r.close_about()
        r.lua(SETUP)
        yield r


def region(r, notes, q=0, length=16):
    """a new project with one selected region IT/TK. notes: see REGION"""
    lua = ",".join(
        "{%s}" % ",".join(str(v).lower() if isinstance(v, bool) else repr(v) for v in n)
        for n in notes
    )
    r.lua(
        f'FRESH() IT,TK=REGION(T1,{q},{length},{{{lua}}}) ONLY(IT) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
    )


def notes(r, tk="TK"):
    """[(tick, ticks, pitch, velocity, channel, selected)]"""
    text = r.lua(f"return NOTES({tk})")
    return [
        (*map(int, line.rstrip("*").split()), line.endswith("*"))
        for line in text.split("\n")
        if line
    ]


def go(r, text, what="both", seed=1, scope="regions"):
    """(changed the project, taken, changed, stay, behind the end)"""
    done, *numbers = r.lua(f'return GO("{text}","{what}",{seed},"{scope}")').split()
    return done == "true", *map(int, numbers)


# four quarter notes, C3 E3 G3 C4, louder and louder, the last one on channel 2
FOUR = [(0, 0.5, 60, 40), (1, 0.5, 64, 60), (2, 1, 67, 80), (3, 1, 72, 100, 2)]

# a file with two notes, 480 ticks to a quarter
TRACK = bytes.fromhex("00903c508360803c0000903e508360803e0000ff2f00")
MIDI_FILE = (
    b"MThd" + struct.pack(">IHHH", 6, 0, 1, 480) + b"MTrk" + struct.pack(">I", len(TRACK)) + TRACK
)


def test_sets(T):
    with engine() as r:
        text = r.lua(
            'local o={} for _,p in ipairs(TS.PRESETS) do local s=TS.new(p.id,{left=4,right=12,lowest=50,highest=70}) o[#o+1]=p.name.."|"..TS.as_text(s).."|"..tostring(TS.as_text(TS.from_text(TS.as_text(s)))==TS.as_text(s)) end return table.concat(o,"\\n")'
        ).split("\n")
        T.check("seventeen presets", len(text) == 17, len(text))
        for line in text:
            name, _, same = line.split("|")
            T.check(f"{name}: the same after a way through text", same == "true", line)
        there = dict(line.split("|")[:2] for line in text)
        T.check(
            "Crescendo: works in the range",
            there["Crescendo"] == "c.position=inside,4,12;o.velocity=crescendo,40,110;",
            there["Crescendo"],
        )
        T.check(
            "Random Pitch: between the lowest and the highest note",
            there["Random Pitch"] == "o.pitch=random,50,70;",
            there["Random Pitch"],
        )
        for what, bad, good in (
            ("an unknown column", "o.colour=fix,3;", ""),
            ("an unknown operation", "o.pitch=twist,3;", ""),
            ("an operation of another column", "o.channel=crescendo,3,4;", ""),
            ("a value too few", "o.velocity=range,3;", ""),
            ("a value too many", "o.velocity=fix,3,4;", "o.velocity=fix,3;"),
            ("no number", "o.velocity=fix,x;", ""),
            ("nan", "o.velocity=fix,nan;", ""),
            (
                "beyond the limits",
                "o.velocity=fix,300;c.channel=equal,0;",
                "c.channel=equal,1;o.velocity=fix,127;",
            ),
            ("not whole", "o.pitch=add,2.6;", "o.pitch=add,3;"),
            ("rubbish", 'x;;=,"', ""),
        ):
            got = r.lua(f"return TS.as_text(TS.from_text([[{bad}]]))")
            T.check(f"a text with {what}", got == good, got)
        bad = r.lua(
            """local o={} for _,area in ipairs{"conditions","operations"} do for _,c in ipairs(TS.COLUMNS) do for _,h in ipairs(TS.choices(area,c)) do
            local rule=TS.rule(area,c,h.id,{left=4,right=12}) local k=TS.kinds(area,c,h.id) for i,f in ipairs{"a","b"} do if (rule[f]~=nil)~=(k[i]~=nil) or k[i] and TS.clamp(k[i],rule[f])~=rule[f] then o[#o+1]=area.." "..c.." "..h.id end end
            if not h.name then o[#o+1]="no name "..h.id end end end end return table.concat(o,"; ")"""
        )
        T.check("every choice of the menus starts with good values", bad == "", bad)


def test_conditions(T):
    with engine() as r:

        def select(what, text, want):
            region(r, FOUR)
            before = [n[:5] for n in notes(r)]
            got = go(r, text, "select")
            chosen = [i for i, n in enumerate(notes(r)) if n[5]]
            T.check(what, chosen == want and got[1] == len(want), (got, chosen))
            T.check(f"{what}: nothing else", [n[:5] for n in notes(r)] == before)

        select("all", "", [0, 1, 2, 3])
        for column, value, hits in (
            ("position", 1, 1),
            ("channel", 2, 3),
            ("pitch", 67, 2),
            ("velocity", 80, 2),
        ):
            every = [0, 1, 2, 3]
            equal = [hits]
            select(f"{column} =", f"c.{column}=equal,{value};", equal)
            select(
                f"{column} Unequal", f"c.{column}=unequal,{value};", [i for i in every if i != hits]
            )
        select("length =", "c.length=equal,1;", [2, 3])
        select("length Unequal", "c.length=unequal,1;", [0, 1])
        select("length <=", "c.length=most,0.5;", [0, 1])
        select("length >=", "c.length=least,0.6;", [2, 3])
        select("length Inside", "c.length=inside,0.5,0.9;", [0, 1])
        select("length Outside", "c.length=outside,0.5,0.9;", [2, 3])
        select("position <=", "c.position=most,1;", [0, 1])
        select("position >=", "c.position=least,1;", [1, 2, 3])
        select("position Inside: without its end", "c.position=inside,1,3;", [1, 2])
        select("position Inside, turned round", "c.position=inside,3,1;", [1, 2])
        select("position Outside", "c.position=outside,1,3;", [0, 3])
        select("pitch <=", "c.pitch=most,64;", [0, 1])
        select("pitch >=", "c.pitch=least,67;", [2, 3])
        select("pitch Inside: with both ends", "c.pitch=inside,64,67;", [1, 2])
        select("velocity Outside: without both ends", "c.velocity=outside,60,80;", [0, 3])
        select(
            "several: all of them have to be met",
            "c.velocity=least,60;c.length=equal,1;c.channel=equal,1;",
            [2],
        )
        select("none", "c.pitch=equal,1;", [])


def test_operations(T):
    with engine() as r:

        def change(what, text, want, numbers=None, start=FOUR, q=0, length=16):
            """want: {number of the note: {field: value}}, in ticks from the start of the region"""
            region(r, start, q, length)
            before = notes(r)
            fields = {"tick": 0, "ticks": 1, "pitch": 2, "velocity": 3, "channel": 4}
            goal = [list(n) for n in before]
            for i, edit in want.items():
                for field, value in edit.items():
                    goal[i][fields[field]] = value
            for n in goal:
                n[5] = True
            got = go(r, text)
            after = notes(r)
            T.check(what, sorted(after) == sorted(map(tuple, goal)), (got, after))
            if numbers:
                T.check(f"{what}: the numbers", got[1:] == numbers, got)

        every = range(4)
        P, V = (60, 64, 67, 72), (40, 60, 80, 100)
        change("nothing", "", {}, (4, 0, 0, 0))
        # numbers
        change("pitch Fix", "o.pitch=fix,50;", {i: {"pitch": 50} for i in every}, (4, 4, 0, 0))
        change("pitch Add", "o.pitch=add,12;", {i: {"pitch": P[i] + 12} for i in every})
        change("pitch Add, down", "o.pitch=add,-5;", {i: {"pitch": P[i] - 5} for i in every})
        change("pitch Sub", "o.pitch=sub,5;", {i: {"pitch": P[i] - 5} for i in every})
        change(
            "pitch Add stops at 127",
            "o.pitch=add,60;",
            {i: {"pitch": min(127, P[i] + 60)} for i in every},
        )
        change("pitch Min", "o.pitch=min,66;", {0: {"pitch": 66}, 1: {"pitch": 66}}, (4, 2, 0, 0))
        change("pitch Max", "o.pitch=max,66;", {2: {"pitch": 66}, 3: {"pitch": 66}})
        change("pitch Range", "o.pitch=range,62,70;", {0: {"pitch": 62}, 3: {"pitch": 70}})
        change(
            "pitch Flip: E3 at C3 is G#2",
            "o.pitch=flip,60;",
            {i: {"pitch": 120 - P[i]} for i in every},
            (4, 3, 0, 0),
        )
        change(
            "pitch Crescendo",
            "o.pitch=crescendo,36,66;",
            {i: {"pitch": 36 + 10 * i} for i in every},
        )
        change(
            "velocity Mul",
            "o.velocity=mul,1.5;",
            {i: {"velocity": min(127, int(V[i] * 1.5))} for i in every},
        )
        change("velocity Div", "o.velocity=div,2;", {i: {"velocity": V[i] // 2} for i in every})
        change(
            "velocity Scale",
            "o.velocity=scale,0.5,30;",
            {i: {"velocity": V[i] // 2 + 30} for i in every},
        )
        change(
            "velocity Sub is never 0",
            "o.velocity=sub,70;",
            {i: {"velocity": max(1, V[i] - 70)} for i in every},
        )
        change("velocity Max", "o.velocity=max,70;", {2: {"velocity": 70}, 3: {"velocity": 70}})
        change("velocity Flip", "o.velocity=flip,64;", {i: {"velocity": 128 - V[i]} for i in every})
        change(
            "velocity Crescendo, from the first to the last note",
            "o.velocity=crescendo,10,100;",
            {i: {"velocity": 10 + 30 * i} for i in every},
        )
        change(
            "velocity Diminuendo",
            "o.velocity=crescendo,100,10;",
            {i: {"velocity": 100 - 30 * i} for i in every},
        )
        change("channel Fix", "o.channel=fix,5;", {i: {"channel": 5} for i in every})
        change("channel Add stops at 16", "o.channel=add,15;", {i: {"channel": 16} for i in every})
        # lengths
        change("length Fix", "o.length=fix,0.25;", {i: {"ticks": 240} for i in every})
        change(
            "length Add",
            "o.length=add,0.25;",
            {i: {"ticks": (480, 480, 960, 960)[i] + 240} for i in every},
        )
        change(
            "length Sub stops at one tick",
            "o.length=sub,0.75;",
            {0: {"ticks": 1}, 1: {"ticks": 1}, 2: {"ticks": 240}, 3: {"ticks": 240}},
        )
        change("length Min", "o.length=min,0.75;", {0: {"ticks": 720}, 1: {"ticks": 720}})
        change("length Max", "o.length=max,0.75;", {2: {"ticks": 720}, 3: {"ticks": 720}})
        change(
            "length Mul",
            "o.length=mul,1.5;",
            {i: {"ticks": (720, 720, 1440, 1440)[i]} for i in every},
        )
        change(
            "length Quantize: a multiple of the step",
            "o.length=quantize,0.75;",
            {i: {"ticks": 720} for i in every},
        )
        change(
            "length Quantize: at least one step",
            "o.length=quantize,2;",
            {i: {"ticks": 1920} for i in every},
        )
        # places
        change("position Add", "o.position=add,0.25;", {i: {"tick": i * Q + 240} for i in every})
        change(
            "position Sub: the first one stays",
            "o.position=sub,0.25;",
            {i: {"tick": i * Q - 240} for i in (1, 2, 3)},
            (4, 3, 1, 0),
        )
        change("position Flip", "o.position=flip,3;", {i: {"tick": (6 - i) * Q} for i in every})
        change(
            "position Reverse in the region",
            "o.position=reverse;",
            {
                0: {"tick": 15.5 * Q},
                1: {"tick": 14.5 * Q},
                2: {"tick": 13 * Q},
                3: {"tick": 12 * Q},
            },
        )
        change(
            "position Quantize",
            "o.position=quantize,0.25;",
            {0: {"tick": 0}, 1: {"tick": 240}, 2: {"tick": 720}},
            (3, 3, 0, 0),
            start=[(0.05, 0.1, 60, 50), (0.2, 0.1, 61, 50), (0.7, 0.1, 62, 50)],
        )
        change(
            "Double Speed",
            "o.position=div,2;o.length=div,2;",
            {i: {"tick": i * 480, "ticks": (240, 240, 480, 480)[i]} for i in every},
        )
        change(
            "Half Speed",
            "o.position=mul,2;o.length=mul,2;",
            {i: {"tick": i * 1920, "ticks": (960, 960, 1920, 1920)[i]} for i in every},
            (4, 4, 0, 0),
        )
        change(
            "Half Speed in a region at bar 3",
            "o.position=mul,2;o.length=mul,2;",
            {i: {"tick": i * 1920, "ticks": (960, 960, 1920, 1920)[i]} for i in every},
            (4, 4, 0, 0),
            q=8,
        )

        # the range of the position: only what is inside
        region(r, FOUR, 4)
        go(r, "c.position=inside,5,7;o.velocity=crescendo,20,100;")
        T.check(
            "Crescendo in a range: by the place in it",
            [n[3] for n in notes(r)] == [40, 20, 60, 100],
            notes(r),
        )
        region(r, FOUR, 4)
        got = go(r, "c.position=inside,4,8;o.position=reverse;")
        T.check(
            "Reverse in a range: the bar backwards",
            [(n[0], n[1], n[2]) for n in notes(r)]
            == [(0, 960, 72), (960, 960, 67), (2400, 480, 64), (3360, 480, 60)],
            (got, notes(r)),
        )
        region(r, FOUR, 4)
        go(r, "c.position=inside,6,8;o.position=div,2;")
        T.check(
            "Div in a range: from its start",
            [n[0] for n in notes(r)] == [0, 960, 1920, 2400],
            notes(r),
        )

        # what is too long for the source
        region(r, FOUR, 0, 4)
        got = go(r, "o.position=mul,2;o.length=mul,2;")
        T.check(
            "Half Speed: no note is lost",
            [(n[0], n[1]) for n in notes(r)] == [(0, 960), (1920, 960), (3840, 1920), (5760, 1920)],
            notes(r),
        )
        T.check("Half Speed: two notes lie behind the end", got == (True, 4, 4, 0, 2), got)
        size = r.lua(
            'return ("%.3f %.3f"):format(r.GetMediaItemInfo_Value(IT,"D_LENGTH"),TE.read("regions").groups[1][1].stop)'
        )
        T.check(
            "Half Speed: the region stays, its source is twice as long",
            size == "2.000 7680.000",
            size,
        )
        region(r, FOUR, 0, 4)
        got = go(r, "o.position=add,2;")
        T.check(
            "Add: what would leave the region stays",
            [n[0] for n in notes(r)] == [1920, 1920, 2880, 2880] and got == (True, 4, 2, 2, 0),
            (got, notes(r)),
        )
        region(r, FOUR, 0, 4)
        go(r, "o.length=fix,8;")
        T.check(
            "a length ends with the source", [n[0] + n[1] for n in notes(r)] == [3840] * 4, notes(r)
        )

        # one pitch
        region(r, [(0, 0.5, 60, 50), (1, 0.5, 60, 50), (2, 0.5, 60, 50)])
        go(r, "o.length=fix,2;")
        T.check(
            "notes of one pitch end where the next begins",
            [(n[0], n[1]) for n in notes(r)] == [(0, 960), (960, 960), (1920, 1920)],
            notes(r),
        )

        # by hand
        region(
            r,
            [(0, 0.5, 60, 40, 1, True), (1, 0.5, 64, 60), (2, 1, 67, 80, 1, True), (3, 1, 72, 100)],
        )
        got = go(r, "c.pitch=equal,64;o.velocity=fix,7;", "operate")
        T.check(
            "Operate Only: the selected notes, not the conditions",
            [n[3] for n in notes(r)] == [7, 60, 7, 100] and got[1:3] == (2, 2),
            (got, notes(r)),
        )
        T.check(
            "Operate Only: the selection stays",
            [n[5] for n in notes(r)] == [True, False, True, False],
        )
        got = go(r, "c.pitch=equal,64;o.velocity=fix,9;")
        T.check(
            "Select and Operate: the notes of the conditions",
            [n[3] for n in notes(r)] == [7, 9, 7, 100] and got[1:3] == (1, 1),
            (got, notes(r)),
        )
        T.check(
            "Select and Operate: they are selected afterwards",
            [n[5] for n in notes(r)] == [False, True, False, False],
        )


def test_random(T):
    with engine() as r:
        many = [(i * 0.25, 0.2, 40 + i % 40, 1 + i % 127) for i in range(4, 200)]
        for what, text, at, low, high in (
            ("Random Pitch", "o.pitch=random,50,60;", 2, 50, 60),
            ("Random Pitch, turned round", "o.pitch=random,60,50;", 2, 50, 60),
            ("Random Velocity", "o.velocity=random,100,127;", 3, 100, 127),
            ("Random Length", "o.length=random,0.1,0.2;", 1, 96, 192),
        ):
            region(r, many, 0, 64)
            before = notes(r)
            go(r, text)
            after = notes(r)
            values = [n[at] for n in after]
            T.check(
                f"{what}: from the first to the last value",
                min(values) >= low and max(values) <= high,
                (min(values), max(values)),
            )
            T.check(
                f"{what}: both ends come up, or nearly",
                min(values) <= low + 2 and max(values) >= high - 2,
                (min(values), max(values)),
            )
            others = [i for i in range(5) if i != at]
            T.check(
                f"{what}: the rest stays",
                [[n[i] for i in others] for n in after] == [[n[i] for i in others] for n in before],
            )
        # Humanize
        region(r, many, 0, 64)
        before = notes(r)
        text = "o.position=spread,0.0104166666667;o.velocity=spread,10;o.length=spread,0.0104166666667;"
        plan = r.lua(
            f'local p=TE.plan(TE.read("regions"),TS.from_text("{text}"),"both",5) return p.selected.." "..p.changed'
        )
        got = go(r, text, seed=5)
        after = notes(r)
        T.check(
            "the numbers before are those of the change", plan == f"{got[1]} {got[2]}", (plan, got)
        )
        for at, name, most in ((0, "place", 10), (1, "length", 10), (3, "velocity", 10)):
            way = [b[at] - a[at] for a, b in zip(before, after)]
            T.check(f"Humanize: the {name} by at most {most}", max(map(abs, way)) <= most, way)
            T.check(
                f"Humanize: the {name} both ways",
                min(way) < -5 and max(way) > 5 and len(set(way)) > 10,
                way,
            )
        first = after
        region(r, many, 0, 64)
        go(r, text, seed=5)
        T.check("the same seed gives the same notes", notes(r) == first)
        region(r, many, 0, 64)
        go(r, text, seed=6)
        T.check("another seed gives others", notes(r) != first)
        region(r, [(0, 0.5, 60, 127), (3.999, 0.001, 62, 1)], 0, 4)
        for seed in range(12):
            go(r, "o.position=spread,1;o.velocity=spread,100;", seed=seed)
            T.check(
                f"+-Random stops at the edges {seed}",
                all(0 <= n[0] < 3840 and n[0] + n[1] <= 3840 and 1 <= n[3] <= 127 for n in notes(r))
                and len(notes(r)) == 2,
                notes(r),
            )


def test_regions(T):
    with engine() as r:
        # a loop: one bar, played four times, from bar 2 on
        def loop(offset=0, rate=1):
            r.lua(
                f'FRESH() IT,TK=REGION(T1,4,4,{{{{0,.5,60,40}},{{1,.5,64,60}},{{2,.5,67,80}},{{3,.5,72,100}}}}) r.SetMediaItemInfo_Value(IT,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(IT,"D_LENGTH",8) r.SetMediaItemTakeInfo_Value(TK,"D_STARTOFFS",{offset}) r.SetMediaItemTakeInfo_Value(TK,"D_PLAYRATE",{rate}) ONLY(IT) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
            )

        loop()
        got = go(r, "c.position=inside,8,10;o.velocity=fix,1;")
        T.check(
            "loop: a range in the second round finds its notes",
            [n[3] for n in notes(r)] == [1, 1, 80, 100] and got[1] == 2,
            (got, notes(r)),
        )
        loop()
        got = go(r, "c.position=equal,17;o.velocity=fix,1;")
        T.check(
            "loop: a place in the last round",
            [n[3] for n in notes(r)] == [40, 1, 80, 100],
            (got, notes(r)),
        )
        loop()
        got = go(r, "c.position=least,20;", "select")
        T.check("loop: behind its end is nothing", got[1] == 0, got)
        loop()
        got = go(r, "o.position=add,1.5;")
        T.check(
            "loop: what leaves a round comes into the next",
            [(n[0], n[2]) for n in notes(r)] == [(480, 72), (1440, 60), (2400, 64), (3360, 67)]
            and got[3] == 0,
            (got, notes(r)),
        )
        loop()
        got = go(r, "o.position=mul,2;o.length=mul,2;")
        stop = r.lua('return TE.read("regions").groups[1][1].stop//1')
        T.check(
            "loop: Half Speed makes the round twice as long",
            [(n[0], n[1]) for n in notes(r)] == [(i * 1920, 960) for i in range(4)]
            and stop == "7680"
            and got[4] == 0,
            (got, stop, notes(r)),
        )
        loop()
        go(r, "o.position=reverse;")
        T.check(
            "loop: Reverse stays in the round",
            [(n[0], n[2]) for n in notes(r)] == [(480, 72), (1440, 67), (2400, 64), (3360, 60)],
            notes(r),
        )
        # it begins at beat 3 of its source: the notes of beat 1 and 2 are heard later in the round
        loop(offset=1)
        got = go(r, "c.position=inside,4,6;o.velocity=fix,1;")
        T.check(
            "loop with another start: beat 3 and 4 come first",
            [n[3] for n in notes(r)] == [40, 60, 1, 1],
            (got, notes(r)),
        )
        loop(offset=1)
        got = go(r, "o.velocity=crescendo,10,100;")
        T.check(
            "loop with another start: a crescendo in the order that is heard",
            [n[3] for n in notes(r)] == [70, 100, 10, 40],
            (got, notes(r)),
        )

        # play rate: at double speed a quarter note of the source is an eighth of the project
        region(r, FOUR, 0, 16)
        r.lua(
            'r.SetMediaItemTakeInfo_Value(TK,"D_PLAYRATE",2) r.SetMediaItemInfo_Value(IT,"D_LENGTH",4)'
        )
        got = go(r, "c.position=equal,0.5;", "select")
        T.check(
            "play rate: the place is that of the project",
            [n[5] for n in notes(r)] == [False, True, False, False],
            (got, notes(r)),
        )
        got = go(r, "c.length=equal,0.5;", "select")
        T.check(
            "play rate: so is the length",
            [n[5] for n in notes(r)] == [False, False, True, True],
            (got, notes(r)),
        )
        go(r, "o.length=fix,0.25;o.position=add,0.25;")
        T.check(
            "play rate: what is written, too",
            [(n[0], n[1]) for n in notes(r)] == [(i * 960 + 480, 480) for i in range(4)],
            notes(r),
        )

        # trimmed: only what the region plays
        region(r, FOUR, 0, 4)
        r.lua(
            'r.SetMediaItemInfo_Value(IT,"D_POSITION",.5) r.SetMediaItemInfo_Value(IT,"D_LENGTH",1) r.SetMediaItemTakeInfo_Value(TK,"D_STARTOFFS",.5)'
        )
        got = go(r, "o.velocity=fix,1;")
        T.check(
            "trimmed at both ends: the hidden notes stay",
            [n[3] for n in notes(r)] == [40, 1, 1, 100] and got[1] == 2,
            (got, notes(r)),
        )
        got = go(r, "o.position=sub,1;")
        T.check(
            "trimmed: nothing goes in front of the start",
            [n[0] for n in notes(r)] == [0, 960, 960, 2880] and got[3] == 1,
            (got, notes(r)),
        )

        # takes: the active one
        r.lua(
            "FRESH() REGION(T1,0,4,{{0,.5,60,40},{1,.5,64,60},{2,1,67,80},{3,1,72,100}}) REGION(T1,0,4,{{0,.5,50,50}}) ONLY(r.GetTrackMediaItem(T1,0),r.GetTrackMediaItem(T1,1)) r.Main_OnCommand(40543,0) IT=r.GetTrackMediaItem(T1,0) for i=0,1 do local tk=r.GetTake(IT,i) if select(2,r.MIDI_CountEvts(tk))==4 then TK=tk else TB=tk end end r.SetActiveTake(TK)"
        )
        got = go(r, "o.pitch=add,1;")
        T.check(
            "takes: the active one changes",
            [n[2] for n in notes(r)] == [61, 65, 68, 73] and [n[2] for n in notes(r, "TB")] == [50],
            (got, notes(r, "TB")),
        )
        r.lua("r.SetActiveTake(TB)")
        before = notes(r)
        go(r, "o.pitch=add,1;")
        T.check(
            "takes: ... and then the other",
            notes(r) == before and [n[2] for n in notes(r, "TB")] == [51],
            notes(r, "TB"),
        )

        # several regions
        r.lua(
            'FRESH() IT,TK=REGION(T1,0,4,{{0,1,60,50},{2,1,61,50}}) IB,TB=REGION(T2,4,4,{{0,1,62,50},{3,1,63,50}}) IA=r.AddMediaItemToTrack(T2) r.SetMediaItemInfo_Value(IA,"D_POSITION",20) r.SetMediaItemInfo_Value(IA,"D_LENGTH",1) ONLY(IT,IB,IA) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
        )
        got = go(r, "o.velocity=crescendo,10,80;")
        T.check(
            "two regions: one crescendo over both, an empty region does not matter",
            [n[3] for n in notes(r) + notes(r, "TB")] == [10, 30, 50, 80] and got[1] == 4,
            (got, notes(r), notes(r, "TB")),
        )
        r.lua('r.SetMediaItemInfo_Value(IB,"C_LOCK",1)')
        before = notes(r, "TB")
        got = go(r, "o.velocity=fix,3;")
        locked = r.lua('local m=TE.read("regions") return m.regions.." "..m.locked')
        T.check(
            "a locked region is left out",
            notes(r, "TB") == before and got[1] == 2 and locked == "1 1",
            (got, locked),
        )

        # pooled: the copy shares the notes
        for sws in (True, False):
            r.lua(
                'FRESH() IT,TK=REGION(T1,0,4,{{0,1,60,50},{2,1,61,50}}) ONLY(IT) r.SetEditCurPos2(0,2,false,false) r.SetOnlyTrackSelected(T1) r.Main_OnCommand(40698,0) r.Main_OnCommand(41072,0) IB=r.GetTrackMediaItem(T1,1) TB=r.GetActiveTake(IB) ONLY(IT,IB) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
                + ("" if sws else " KEEP=r.BR_GetMidiTakePoolGUID r.BR_GetMidiTakePoolGUID=nil")
            )
            how = "with SWS" if sws else "without SWS"
            place = r.lua('return ("%.2f"):format(r.GetMediaItemInfo_Value(IB,"D_POSITION"))')
            got = go(r, "o.pitch=add,12;")
            T.check(f"pooled {how}: the copy is there", place == "2.00", place)
            T.check(
                f"pooled {how}: the notes change once",
                [n[2] for n in notes(r)] == [72, 73] and notes(r) == notes(r, "TB") and got[1] == 2,
                (got, notes(r), notes(r, "TB")),
            )
            got = go(r, "c.position=inside,6,7;o.velocity=fix,9;")
            T.check(
                f"pooled {how}: a range in the second region",
                [n[3] for n in notes(r)] == [50, 9],
                (got, notes(r)),
            )
            r.lua("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0)")
            r.lua("IT=r.GetTrackMediaItem(T1,0) TK=r.GetActiveTake(IT)")
            T.check(f"pooled {how}: two times Undo", [n[2] for n in notes(r)] == [60, 61], notes(r))
        r.lua("r.BR_GetMidiTakePoolGUID=KEEP")
        # equal, but not shared
        r.lua(
            'FRESH() IT,TK=REGION(T1,0,4,{{0,1,60,50}}) IB,TB=REGION(T2,0,4,{{0,1,60,50}}) ONLY(IT,IB) r.Undo_OnStateChangeEx2(0,"start",-1,-1)'
        )
        got = go(r, "o.pitch=add,1;")
        T.check(
            "equal notes that are not pooled: both change",
            [n[2] for n in notes(r) + notes(r, "TB")] == [61, 61] and got[1] == 2,
            got,
        )

        # a change of tempo and of the signature inside of the region
        r.lua(
            "FRESH() r.SetTempoTimeSigMarker(0,-1,-1,1,0,60,3,4,false) r.UpdateTimeline() IT,TK=REGION(T1,0,16,{{0,1,60,50},{4.1,.5,61,50},{6.9,.5,62,50}}) ONLY(IT)"
        )
        go(r, "o.position=quantize,1;o.length=fix,2;")
        T.check(
            "tempo and signature: the grid counts from the bar",
            [(n[0], n[1]) for n in notes(r)] == [(0, 1920), (3840, 1920), (6720, 1920)],
            notes(r),
        )

        # the piano roll
        r.lua(
            "FRESH() IT,TK=REGION(T1,0,4,{{0,1,60,50}}) IB,TB=REGION(T2,0,4,{{0,1,70,50}}) ONLY(IB) r.Main_OnCommand(40153,0) ONLY(IT)"
        )
        scope = r.lua(
            'local _,s,h=TE.takes("editor") return s.." "..tostring(h.editor).." "..tostring(h.regions)'
        )
        got = go(r, "o.velocity=fix,9;", scope="editor")
        T.check(
            "piano roll: its region, not the selected one",
            [n[3] for n in notes(r) + notes(r, "TB")] == [50, 9] and scope == "editor true true",
            (got, scope, notes(r), notes(r, "TB")),
        )
        go(r, "o.velocity=fix,8;", scope="regions")
        T.check(
            "regions: the selected one, not the piano roll",
            [n[3] for n in notes(r) + notes(r, "TB")] == [8, 9],
            (notes(r), notes(r, "TB")),
        )
        r.lua("ONLY()")
        T.check(
            "nothing is selected: the piano roll counts",
            r.lua('local _,s=TE.takes("regions") return s') == "editor",
        )
        r.lua("r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),2) ONLY(IT)")
        T.check(
            "no piano roll: the regions count",
            r.lua('local _,s=TE.takes("editor") return s') == "regions",
        )
        r.lua("ONLY()")
        got = go(r, "o.velocity=fix,8;")
        T.check("neither: nothing happens", got == (False, 0, 0, 0, 0), got)

        # a region that refers to a file
        r.put("song.mid", MIDI_FILE)
        r.lua(
            'FRESH() IT=r.AddMediaItemToTrack(T1) TK=r.AddTakeToMediaItem(IT) r.SetMediaItemTake_Source(TK,r.PCM_Source_CreateFromFile(os.getenv("RP_OUT").."/song.mid")) r.SetMediaItemInfo_Value(IT,"D_LENGTH",2) ONLY(IT)'
        )
        got = go(r, "o.velocity=fix,9;")
        r.lua("TK=r.GetActiveTake(r.GetTrackMediaItem(T1,0))")
        T.check(
            "a .mid file: its notes come into the project and change",
            [n[3] for n in notes(r)] == [9, 9] and got[1] == 2,
            (got, notes(r)),
        )


# notes between controllers with curves, texts, notation, bends, some of them selected
MIXED = [
    (0, 0, b"\xc0\x05"),
    (0, 1, b"\xb0\x01\x40"),
    (0, 0, b"\x90\x3c\x50"),
    (0, 0, b"\xff\x0fNOTE 0 60 custom x"),
    (240, 0x50, b"\xb0\x07\x10"),
    (240, 0, b"\xff\x0fCCBZ \0\0\0\x80\x3e"),
    (480, 0, b"\x80\x3c\x40"),
    (480, 2, b"\x91\x3e\x20"),
    (500, 0, b"\xe0\x10\x50"),
    (700, 1, b"\xff\x05la"),
    (900, 2, b"\x81\x3e\x00"),
    (960, 1, b"\x90\x43\x60"),
    (960, 0, b"\xf0\x01\x02\xf7"),
    (1000, 0, b"\xd0\x22"),
    (1000, 0, b"\xa0\x43\x21"),
    (1900, 1, b"\x80\x43\x00"),
    (3840, 0, b"\xb0\x7b\x00"),
]


def test_safe(T):
    with engine() as r:

        def others(events):
            """everything but notes and what belongs to them; the selection does not count"""
            return [
                (t, f & ~1, m)
                for t, f, m in events
                if not (m[0] >> 4 in (8, 9)) and not m.startswith(b"\xff\x0fNOTE")
            ]

        def fresh():
            r.lua("FRESH() IT,TK=REGION(T1,0,4,{}) ONLY(IT)")
            put(r, MIXED)
            r.lua('r.Undo_OnStateChangeEx2(0,"events",-1,-1)')

        texts = r.lua(
            'local o={} for _,p in ipairs(TS.PRESETS) do o[#o+1]=TS.as_text(TS.new(p.id,{left=0,right=2,lowest=50,highest=70})) end return table.concat(o,"\\n")'
        ).split("\n")
        for text in texts:
            fresh()
            before = raw(r)
            got = go(r, text)
            after = raw(r)
            a, b = (unstream(bytes.fromhex(x)) for x in (before, after))
            T.check(
                f"{text} the other events stay",
                others(a)[:-1] == others(b)[:-1],
                (others(a), others(b)),
            )
            T.check(
                f"{text} three notes before and after", sum(m[0] >> 4 == 9 for _, _, m in b) == 3, b
            )
            T.check(
                f"{text} the muted note stays muted",
                sum(m[0] >> 4 == 9 and f & 2 != 0 for _, f, m in b) == 1,
            )
            step = r.lua("return r.Undo_CanUndo2(0)")
            T.check(
                f"{text} one undo step",
                step == "ReaPertino: MIDI Transform" if got[0] else step == "events",
                (got, step),
            )
            r.lua(
                "r.Undo_DoUndo2(0) IT=r.GetTrackMediaItem(r.GetTrack(0,0),0) TK=r.GetActiveTake(IT)"
            )
            T.check(
                f"{text} Undo brings back every byte",
                raw(r) == before and r.lua("return r.Undo_CanUndo2(0)") == "events",
            )
            r.lua("r.Undo_DoRedo2(0) TK=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),0))")
            # REAPER itself may put events of one tick in another order
            again = unstream(bytes.fromhex(raw(r)))
            T.check(f"{text} Redo as well", sorted(again) == sorted(b), (again, b))

        # none
        fresh()
        go(r, "", "select")
        T.check(
            "Select Only: one step",
            r.lua("return r.Undo_CanUndo2(0)") == "ReaPertino: MIDI Transform",
        )
        T.check(
            "Select Only: controllers are no longer selected",
            all(
                f & 1 == (m[0] >> 4 in (8, 9))
                for _, f, m in unstream(bytes.fromhex(raw(r)))
                if m[0] < 0xF0 and m[:2] != b"\xb0\x7b"
            ),
            unstream(bytes.fromhex(raw(r))),
        )
        r.lua(
            'r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(IT,"D_VOL",.5) r.Undo_EndBlock2(0,"mark",-1)'
        )
        before = raw(r)
        for what, text, how in (
            ("the same selection again", "", "select"),
            ("nothing to do", "", "both"),
            ("the value is there already", "o.pitch=add,0;", "both"),
            ("Operate Only with Thru", "", "operate"),
        ):
            got = go(r, text, how)
            T.check(
                f"{what}: no step, nothing changes",
                not got[0] and r.lua("return r.Undo_CanUndo2(0)") == "mark" and raw(r) == before,
                got,
            )
        go(r, "c.pitch=equal,1;", "select")
        T.check(
            "nothing meets the conditions: nothing is selected",
            go(r, "o.velocity=fix,1;", "operate")[1] == 0,
        )

        # random sets on random notes against a slow calculation
        rnd = random.Random(11)
        bad = 0
        for trial in range(120):
            start, busy = [], set()
            for _ in range(rnd.randrange(1, 25)):
                p, k = rnd.randrange(30, 100), rnd.randrange(0, 60)
                if p in busy:
                    continue
                busy.add(p)
                start.append(
                    (
                        k * 0.25,
                        rnd.choice((0.1, 0.25, 0.5, 1)),
                        p,
                        rnd.randrange(1, 128),
                        rnd.randrange(1, 17),
                        rnd.random() < 0.4,
                    )
                )
            region(r, start, rnd.choice((0, 4, 12)), 16)
            before = notes(r)
            while True:
                text, taken, change = random_set(rnd)
                # notes that come to one pitch shorten each other: that is another test
                if len({(change(n)[2], change(n)[4]) for n in before}) == len(before):
                    break
            how = rnd.choice(("select", "operate", "both"))
            want = []
            for n in before:
                hit = n[5] if how == "operate" else taken(n)
                m = change(n) if hit and how != "select" else n
                want.append((*m[:5], n[5] if how == "operate" else hit))
            got = go(r, text, how)
            if sorted(notes(r)) != sorted(want):
                bad += 1
                T.check(
                    f"random set {trial} {how} {text}",
                    False,
                    (
                        got,
                        [x for x in notes(r) if x not in want][:3],
                        [x for x in want if x not in notes(r)][:3],
                    ),
                )
        T.check("random sets as calculated in Python", bad == 0, bad)


def random_set(rnd):
    """(text, does it take this note, the note afterwards) for the columns that need no place"""
    limits = {"pitch": (2, 0, 127), "velocity": (3, 1, 127), "channel": (4, 1, 16)}
    tests, edits, text = [], [], ""
    for column in rnd.sample(list(limits), rnd.randrange(0, 3)):
        at, low, high = limits[column]
        how = rnd.choice(("equal", "unequal", "most", "least", "inside", "outside"))
        a, b = rnd.randint(low, high), rnd.randint(low, high)
        two = how in ("inside", "outside")
        text += f"c.{column}={how},{a}{f',{b}' if two else ''};"
        lo, hi = min(a, b), max(a, b)
        test = {
            "equal": lambda v, a=a: v == a,
            "unequal": lambda v, a=a: v != a,
            "most": lambda v, a=a: v <= a,
            "least": lambda v, a=a: v >= a,
            "inside": lambda v, lo=lo, hi=hi: lo <= v <= hi,
            "outside": lambda v, lo=lo, hi=hi: not lo <= v <= hi,
        }[how]
        tests.append((at, test))
    for column in rnd.sample(list(limits), rnd.randrange(1, 4)):
        at, low, high = limits[column]
        how = rnd.choice(
            ("fix", "add", "sub", *(() if column == "channel" else ("min", "max", "flip", "range")))
        )
        a, b = rnd.randint(low, high), rnd.randint(low, high)
        if how in ("add", "sub"):
            a = rnd.randint(-15, 15)
        text += f"o.{column}={how},{a}{f',{b}' if how == 'range' else ''};"
        lo, hi = min(a, b), max(a, b)
        edit = {
            "fix": lambda v, a=a: a,
            "add": lambda v, a=a: v + a,
            "sub": lambda v, a=a: v - a,
            "min": lambda v, a=a: max(v, a),
            "max": lambda v, a=a: min(v, a),
            "flip": lambda v, a=a: 2 * a - v,
            "range": lambda v, lo=lo, hi=hi: max(lo, min(hi, v)),
        }[how]
        edits.append((at, lambda v, edit=edit, low=low, high=high: max(low, min(high, edit(v)))))

    def change(n):
        n = list(n)
        for at, edit in edits:
            n[at] = edit(n[at])
        return tuple(n)

    return text, lambda n: all(test(n[at]) for at, test in tests), change


TITLE = "MIDI Transform"
FIND = """function RECT() if not r.BR_Win32_FindWindowEx then return "" end local h=r.BR_Win32_FindWindowEx("0","0","","MIDI Transform",false,true) if not h then return "" end local _,a,b,c,d=r.BR_Win32_GetWindowRect(h) return ("%d %d %d %d"):format(a,b,c,d) end
function STATE() return r.GetToggleCommandState(r.NamedCommandLookup("_RSREAPERTINO_TRANSFORM")) end"""


class Panel:
    """the panel in an installed copy. Places are pixels at 100% from its corner, see the sizes in the script"""

    X = dict(position=85, channel=210, pitch=316, velocity=426, length=555)
    Y = dict(c=102, ca=130, cb=156, o=226, oa=254, ob=280)
    AT = dict(
        preset=(150, 24),
        regions=(470, 24),
        editor=(580, 24),
        select=(290, 376),
        operate=(410, 376),
        both=(550, 376),
    )

    def __init__(s, r, scale=1):
        s.r, s.k = r, scale
        r.close_about()
        r.lua(SETUP + FIND)
        s.K = Keys(r.d, r)
        s.K.numlock()

    def rect(s):
        text = s.r.lua("return RECT()")
        return tuple(map(int, text.split())) if text else None

    def is_open(s):
        return s.r.lua("return STATE()") == "1"

    def open(s, key="cmd+9"):
        s.K.press(key, seen=False)
        ok = wait(s.is_open, 8) and wait(s.rect, 8)
        time.sleep(0.6)
        s.K.seen()
        return ok

    def close(s, key="cmd+9"):
        s.K.press(key, seen=False)
        ok = wait(lambda: not s.is_open(), 8)
        time.sleep(0.3)
        return ok

    def place(s, name):
        """a name of AT, or "velocity oa": column and row"""
        if name in s.AT:
            x, y = s.AT[name]
        else:
            column, row = name.split()
            x, y = s.X[column], s.Y[row]
        left, top, *_ = s.rect()
        return left + x * s.k, top + y * s.k

    def click(s, name):
        s.K.click(*s.place(name))
        time.sleep(0.15)
        s.K.seen()

    def fresh(s):
        """a new project. There is no window manager here, so the main window covers the panel then: it opens again"""
        was_open = s.is_open()
        if was_open:
            s.close()
        region(s.r, FOUR)
        s.r.lua("r.SetCursorContext(1,nil) r.BR_Win32_SetFocus(r.GetMainHwnd())")
        if was_open:
            s.open()

    def velocities(s, tk="TK"):
        return [n[3] for n in notes(s.r, tk)]

    def undo(s):
        return s.r.lua("return r.Undo_CanUndo2(0)")

    def menu(s, name, *keys):
        s.K.click(*s.place(name))
        time.sleep(0.4)
        for key in keys:
            s.K.press(key, seen=False)
            time.sleep(0.04)
        s.K.press("enter", seen=False)
        time.sleep(0.3)
        s.K.seen()

    def drag(s, name, up):
        x, y = s.place(name)
        s.K.drag(x, y, x, y - up * s.k)
        time.sleep(0.15)
        s.K.seen()

    def type(s, name, text):
        panel_double(s.K, *s.place(name))
        for key in text:
            s.K.press(
                {" ": "space", "#": "shift+3", "-": "minus", ".": "period"}.get(key, key),
                seen=False,
            )
            time.sleep(0.03)
        s.K.press("enter")
        s.K.seen()


def test_panel(T, variant="dark13"):
    with installed(variant=variant, ini={"dockheight": 398, "undomaxmem": 100, "undomask": 0}) as r:
        p = Panel(r)

        fresh, values, undo = p.fresh, p.velocities, p.undo
        fresh()
        T.check("the key opens it", p.open())
        x, y, x2, y2 = p.rect()
        T.check(
            "size, and in the middle of the screen",
            (x2 - x, y2 - y) == (640, 404) and abs(x + x2 - 1920) < 4 and abs(y + y2 - 1080) < 40,
            (x, y, x2, y2),
        )
        T.check("opening it changes nothing", undo() == "start", undo())
        T.check("the key closes it", p.close())
        T.check("opened again", p.open())

        # Humanize is there at first
        p.click("both")
        before = [(0, 480, 60, 40), (960, 480, 64, 60), (1920, 960, 67, 80), (2880, 960, 72, 100)]
        after = notes(r)
        T.check(
            "Humanize: a little of everything",
            all(abs(a[i] - b[i]) <= 10 for a, b in zip(after, before) for i in (0, 1, 3))
            and [n[:4] for n in after] != before,
            after,
        )
        T.check("Humanize: the pitch stays", [n[2] for n in after] == [60, 64, 67, 72])
        T.check("one undo step", undo() == "ReaPertino: MIDI Transform", undo())
        r.lua("r.Undo_DoUndo2(0) TK=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,0),0))")
        T.check(
            "... takes it back",
            [n[:4] for n in notes(r)] == before and undo() == "start",
            (undo(), notes(r)),
        )
        p.K.seen(6)
        p.click("both")
        T.check("other random numbers the next time", notes(r) != after, after)

        # Fixed Velocity: the first preset
        fresh()
        p.K.seen(6)
        p.menu("preset", "down")
        p.click("both")
        T.check("Fixed Velocity from the menu", values() == [80] * 4, values())
        p.drag("velocity oa", 20)
        p.click("both")
        T.check("a value dragged up: half a step for a pixel", values() == [90] * 4, values())
        x, y = p.place("velocity oa")
        p.K.move(x, y)
        p.K.button(5, 1)
        p.K.button(5, 0)
        p.K.seen(4)
        p.click("both")
        T.check("the wheel: one step", values() == [89] * 4, values())
        p.type("velocity oa", "33")
        p.click("both")
        T.check("typed", values() == [33] * 4, values())
        p.type("velocity oa", "900")
        p.click("both")
        T.check("typed, too much: the highest value", values() == [127] * 4, values())
        p.type("velocity oa", "x")
        p.click("both")
        T.check(
            "typed, no number: it stays",
            values() == [127] * 4 and undo().endswith("MIDI Transform"),
            values(),
        )

        # conditions: Pitch = the first one that needs a value
        fresh()
        p.K.seen(6)
        p.menu("pitch c", "down", "down")
        p.type("pitch ca", "e3")
        p.type("velocity oa", "127")
        p.click("select")
        T.check(
            "Select Only: E3",
            [n[5] for n in notes(r)] == [False, True, False, False]
            and undo() == "ReaPertino: Select notes",
            (undo(), notes(r)),
        )
        T.check("Select Only: nothing else changes", [n[:4] for n in notes(r)] == before)
        p.click("both")
        T.check("Select and Operate: only E3", values() == [40, 127, 80, 100], values())
        r.lua(
            "local _,n=r.MIDI_CountEvts(TK) for i=0,n-1 do r.MIDI_SetNote(TK,i,i>1,nil,nil,nil,nil,nil,nil,true) end r.MIDI_Sort(TK) r.Undo_OnStateChange_Item(0,'by hand',IT)"
        )
        p.K.seen(8)
        p.click("operate")
        T.check(
            "Operate Only: the notes selected by hand", values() == [40, 127, 127, 127], values()
        )
        # a place in four parts: position Inside
        fresh()
        p.K.seen(6)
        p.menu("pitch c", "down")
        p.menu("position c", *["down"] * 6)
        p.type("position ca", "1 2")
        p.type("position cb", "1 4")
        p.click("both")
        T.check("Position Inside, typed as beats", values() == [40, 127, 127, 100], values())
        # the bar of the end is the first quarter of the field
        x, y = p.place("position cb")
        p.K.drag(x - 46, y, x - 46, y - 13)
        p.K.seen(4)
        p.click("both")
        T.check("... its end dragged on by two bars", values() == [40, 127, 127, 127], values())


def test_around(T):
    """what is around the panel: the selection, the sets of the user, the piano roll"""
    with installed(ini={"dockheight": 398, "undomaxmem": 100, "undomask": 0}) as r:
        p = Panel(r)
        fresh, values, undo = p.fresh, p.velocities, p.undo
        fresh()
        p.open()
        p.menu("preset", "down")
        # the panel follows the selection
        r.lua("IB,TB=REGION(T2,0,4,{{0,1,50,50}}) ONLY(IB) r.Undo_OnStateChangeEx2(0,'two',-1,-1)")
        p.K.seen(8)
        p.click("both")
        T.check(
            "another region is selected: its notes",
            values("TB") == [80] and values() == [40, 60, 80, 100],
            (values(), values("TB")),
        )
        r.lua("r.SelectAllMediaItems(0,false)")
        p.K.seen(8)
        r.lua(
            'r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(IT,"D_VOL",.5) r.Undo_EndBlock2(0,"mark",-1)'
        )
        p.K.seen(8)
        p.click("both")
        T.check("nothing is selected: the button does nothing", undo() == "mark", undo())

        # a set of the user
        r.lua("ONLY(IT)")
        p.K.seen(8)
        p.type("velocity oa", "21")
        p.menu("preset", *["down"] * 19)
        for key in "soft":
            p.K.press(key, seen=False)
        p.K.press("enter")
        p.K.seen(4)
        own = 'return select(2,r.GetProjExtState(0,"ReaPertino","transform_sets"))'
        T.check(
            "Save Transform Set: in the project",
            r.lua(own) == "soft\to.velocity=fix,21;",
            repr(r.lua(own)),
        )
        T.check("... and the project wants to be saved", r.lua("return r.IsProjectDirty(0)") != "0")
        p.menu("preset", *["down"] * 18)
        p.click("both")
        T.check("No Preset does nothing", values() == [40, 60, 80, 100], values())
        p.menu("preset", *["down"] * 19)
        p.click("both")
        T.check("the own set from the menu", values() == [21] * 4, values())
        T.check("closed", p.close())
        r.lua(
            "r.MIDI_SetNote(TK,0,nil,nil,nil,nil,nil,nil,99,false) r.Undo_OnStateChange_Item(0,'x',IT)"
        )
        p.open()
        p.click("both")
        T.check("opened again: the set is still there", values() == [21] * 4, values())
        # the cycle range as a condition
        r.lua("r.GetSet_LoopTimeRange2(0,true,true,.5,1.5,false)")
        p.K.seen(4)
        p.menu("position c", *["down"] * 8)
        p.type("velocity oa", "50")
        p.click("both")
        T.check("Inside Locators", values() == [21, 50, 50, 21], values())
        p.menu("preset", *["down"] * 21)
        T.check("Delete Transform Set", r.lua(own) == "", repr(r.lua(own)))
        p.close()

        # from the piano roll
        r.lua("ONLY(IB) r.Main_OnCommand(40153,0) r.SelectAllMediaItems(0,false)")
        time.sleep(0.8)
        r.lua("r.BR_Win32_SetFocus(r.MIDIEditor_GetActive())")
        time.sleep(0.2)
        T.check("the key opens it in the piano roll, too", p.open())
        p.menu("position c", "down")
        p.click("both")
        T.check(
            "... and it begins with the notes there",
            values("TB") == [50] and values() == [21, 50, 50, 21],
            (values(), values("TB")),
        )
        # the piano roll shows the selected region, so it follows as well
        r.lua("ONLY(IT)")
        p.K.seen(8)
        p.click("regions")
        p.K.seen(4)
        p.click("both")
        T.check("the switch: now the selected region", values() == [50] * 4, values())
        r.lua("r.BR_Win32_SetFocus(r.MIDIEditor_GetActive())")
        T.check("the key closes it from the piano roll", p.close())
        T.check("no fault", "ReaScript" not in str(r.windows()), r.windows())


def test_wm(T):
    """under a window manager, which leaves the keyboard where the click was"""
    if subprocess.run("command -v i3", shell=True, capture_output=True).returncode:
        print("no i3 here: skipped")
        return
    with installed(ini={"dockheight": 398, "undomaxmem": 100, "undomask": 0}) as r:
        p = Panel(r)
        i = I3(r)
        try:
            time.sleep(1)
            i.msg('[title=" - REAPER v"] focus')
            region(r, FOUR)
            r.lua("r.SetCursorContext(1,nil)")
            T.check("opens", p.open())
            window = i.windows().get(TITLE)
            T.check(
                "floats and has its size",
                window and window["float"] and p.rect()[2] - p.rect()[0] == 640,
                window,
            )
            p.menu("preset", "down")
            p.click("both")
            T.check("Fixed Velocity", [n[3] for n in notes(r)] == [80] * 4, notes(r))
            p.K.press("cmd+z", seen=False)
            T.check(
                "Ctrl+Z after a click: undone",
                wait(lambda: r.lua("return r.Undo_CanUndo2(0)") == "start", 5),
                r.lua("return r.Undo_CanUndo2(0)"),
            )
            p.K.press("space", seen=False)
            T.check("Space plays", wait(lambda: r.lua("return r.GetPlayState()") == "1", 5))
            p.K.press("space", seen=False)
            wait(lambda: r.lua("return r.GetPlayState()") == "0", 5)
            p.K.press("delete", seen=False)
            time.sleep(0.4)
            T.check("Delete deletes no region", r.lua("return r.CountMediaItems(0)") == "1")
            p.click("select")
            T.check("the key closes it after a click", p.close(), i.windows().keys())
        finally:
            i.p.terminate()
            i.p.wait(5)


def test_look(T, variant="dark13"):
    for scale in (1, 1.5, 2):
        with installed(
            variant=variant, ini={"dockheight": 398}, **({} if scale == 1 else {"scale": scale})
        ) as r:
            p = Panel(r, scale)
            region(r, FOUR)
            r.lua("r.SetCursorContext(1,nil)")
            name = f"{scale * 100:.0f}%"
            T.check(f"{name}: opens", p.open())
            p.close()
            T.check(f"{name}: opens again", p.open())
            left, top, right, bottom = p.rect()
            T.check(
                f"{name}: all of it is on the screen",
                left >= 0 and top >= 0 and right <= 1920 and bottom <= 1080,
                p.rect(),
            )
            T.check(
                f"{name}: its size",
                (right - left, bottom - top) == (640 * scale, 404 * scale),
                p.rect(),
            )
            p.K.move(5, 5)
            time.sleep(0.4)
            path = os.environ.get("REAPERTINO_LOOK", r.dir)
            file = f"{path}/transform-{variant}-{scale}.png"
            r.shot(file)
            image = Image.open(file).convert("RGB").crop((left, top, right, bottom))

            def ink(x0, y0, x1, y1, base):
                """the box of what is not background, in pixels at 100%"""
                box = [round(v * scale) for v in (x0, y0, x1, y1)]
                back = image.getpixel((round(base[0] * scale), round(base[1] * scale)))
                there = [
                    (x, y)
                    for x in range(box[0], box[2])
                    for y in range(box[1], box[3])
                    if sum(abs(a - b) for a, b in zip(image.getpixel((x, y)), back)) > 150
                ]
                if not there:
                    return None
                return (
                    min(x for x, _ in there) / scale,
                    min(y for _, y in there) / scale,
                    (max(x for x, _ in there) + 1) / scale,
                    (max(y for _, y in there) + 1) / scale,
                )

            for text, x0, x1 in (("Select Only", 240, 340), ("Select and Operate", 484, 616)):
                box = ink(x0, 366, x1, 386, (x0 + 1, 376))
                T.check(
                    f"{name}: {text} in the middle of its button",
                    box and abs(box[0] + box[2] - x0 - x1) <= 3 and abs(box[1] + box[3] - 752) <= 5,
                    box,
                )
            for column, x in Panel.X.items():
                box = ink(x - 40, 73, x + 40, 87, (4, 60))
                T.check(
                    f"{name}: {column} above its column",
                    box and abs(box[0] + box[2] - 2 * x) <= 5,
                    (box, x),
                )
            for text, y in (("the first line of numbers", 320), ("the second", 336)):
                box = ink(8, y - 8, 632, y + 8, (4, 60))
                T.check(f"{name}: {text} fits", box and 14 <= box[0] <= 20 and box[2] < 620, box)


def main():
    T = Report(" ".join(["transform", *sys.argv[1:]]))
    names = sys.argv[1:] or ["sets"]
    globals()["test_" + names[0]](T, *names[1:])
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
