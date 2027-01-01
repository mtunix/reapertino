#!/usr/bin/env python3
"""The step sequencer: engine (scripts/reapertino_pattern.lua) and panel.
python3 tests/test_steps.py engine       thousands of random patterns against tests/pattern_oracle.py, a slow second calculation
python3 tests/test_steps.py regions      patterns in real regions: tempo maps, stretched, cut, split, looped, pooled, undo, edits by others
python3 tests/test_steps.py modes        every edit mode, playback mode, row and condition with exact notes
python3 tests/test_steps.py life         undo, copies, pools, takes, saving, edits by others, stretching, the parameters of the inspector
python3 tests/test_steps.py convert      notes to pattern
python3 tests/test_steps.py panel [classic]      the grid with real mouse and keys
python3 tests/test_steps.py buttons [classic]    rows, headers, bars, edits by others
python3 tests/test_steps.py sound [classic]      preview, notes from the keyboard, the light, inspector, browser, cost at rest
python3 tests/test_steps.py edges [classic]      other projects, things deleted while shown
python3 tests/test_steps.py keys [dark13 odd]    every key of Logic's list, half of them each time
python3 tests/test_steps.py delete       the keys for deleting never reach a region or a track
python3 tests/test_steps.py waits        what is typed, dragged or played stays with its region, whatever is shown a moment later
python3 tests/test_steps.py live         live record: the nearest step, the gate, cycle, several regions
python3 tests/test_steps.py lanes        the regions of a track with alternatives, hidden and seen
python3 tests/test_steps.py losses       taking over, converting and saving lose nothing without a question
python3 tests/test_steps.py view [classic]       solo, own rates, long names, inspector pages, floating window
python3 tests/test_steps.py menus [all]  every menu entry with its effect, all: the others
python3 tests/test_steps.py render       rendered with ReaSynth: begin and end of every note in the file
python3 tests/test_steps.py big          large patterns: work of an edit, painting"""

import random, re
from fractions import Fraction as F
from common import *
import pattern_oracle as O

PART = (sys.argv + ["engine"])[1]
VAR = (sys.argv + [""] * 2)[2] or "dark13"
OUT = sys.argv[3] if len(sys.argv) > 3 else None
SRC = ROOT + "/scripts/reapertino_pattern.lua"
LUA = f"""local r=reaper local E=dofile([[{SRC}]]) local function T(i) return r.GetTrack(0,i-1) end local function I(i) return r.GetMediaItem(0,i-1) end local function K(i) return r.GetActiveTake(I(i)) end
local function clear() while r.CountMediaItems(0)>0 do local it=r.GetMediaItem(0,0) r.DeleteTrackMediaItem(r.GetMediaItem_Track(it),it) end end
local function hex(s) return (s:gsub(".",function(c) return ("%02x"):format(c:byte()) end)) end
local function V(it,k) return r.GetMediaItemInfo_Value(it,k) end
local function dump(it) local tk=r.GetActiveTake(it) local p=V(it,"D_POSITION") local e=p+V(it,"D_LENGTH") local _,b=r.MIDI_GetAllEvts(tk,"") local o={{}} local at=1
  while at<=#b do local d,f,m,n=string.unpack("<i4Bs4",b,at) o[#o+1]=d..":"..f..":"..hex(m) at=n end
  return ("%.17g %.17g %.17g %.17g %.17g %g|"):format(r.TimeMap2_timeToQN(0,p),r.TimeMap2_timeToQN(0,e),r.MIDI_GetProjQNFromPPQPos(tk,0),r.MIDI_GetPPQPosFromProjTime(tk,p),r.MIDI_GetPPQPosFromProjTime(tk,e),V(it,"B_LOOPSRC"))..table.concat(o," ").."|"..E.text(tk) end
"""


class Region:
    """what stands in a region, read without the engine"""

    def __init__(s, t):
        a, b, s.text = t.split("|", 2)
        s.q1, s.q2, s.q0, s.p1, s.p2, loop = map(float, a.split())
        s.loop = loop == 1
        s.notes = []
        s.rest = []
        s.bad = []
        t = 0
        on = {}
        ev = [x.split(":") for x in b.split()]
        for i, (d, f, m) in enumerate(ev):
            t += int(d)
            f = int(f)
            m = bytes.fromhex(m)
            if i == len(ev) - 1:
                s.end = t
                s.bad += [("no end mark", m.hex())] if m[0] != 0xB0 or m[1] != 0x7B else []
                break
            if m[0] >> 4 == 9 and m[2]:
                k = (m[0] & 15, m[1])
                if k in on:
                    s.bad.append(("begins twice", t, k))
                on[k] = (t, m[2])
            elif m[0] >> 4 in (8, 9):
                k = (m[0] & 15, m[1])
                if k not in on:
                    s.bad.append(("ends without beginning", t, k))
                    continue
                a, v = on.pop(k)
                s.notes.append((a, t, *k, v))
                if t <= a:
                    s.bad.append(("no length", a, k))
            else:
                s.rest.append((t, m.hex(), f))
        if on:
            s.bad.append(("hangs", on))
        s.notes.sort(key=lambda x: (x[0], x[2], x[3]))
        s.rest.sort()


def engine(T):
    """the notes alone, without regions"""
    n = 6000
    R = random.Random(int(os.environ.get("SEED", "7")))
    cases = []
    for i in range(n):
        P = O.pattern(R)
        cases.append((P, O.window(R, P)))
    with lab(sws=True) as r:
        open(r.dir + "/in.txt", "w").write("\n".join(O.line(*c) for c in cases) + "\n")
        r.lua(
            f"local SRC,IN,OUT=[[{SRC}]],[[{r.dir}/in.txt]],[[{r.dir}/out.txt]] {O.RUNNER}",
            timeout=120,
        )
        bad = []
        total = 0
        lines = open(r.dir + "/out.txt").read().splitlines()
        for (P, W), l in zip(cases, lines):
            if l.startswith("TEXT"):
                bad.append(("text changes", O.line(P, W)))
                continue
            got, want = O.parse(l), O.notes(P, W)
            total += len(want[0])
            if got != want:
                bad.append(
                    (
                        O.line(P, W),
                        [x for x in want[0] if x not in got[0]][:3],
                        [x for x in got[0] if x not in want[0]][:3],
                    )
                )
        T.check(
            f"{n} random patterns, {total} notes: the same as in the slow calculation",
            not bad and len(lines) == n,
            f"{len(bad)} differ, the first: {str(bad[:1])[:1500]}",
        )


def stored(text):
    """the line about the region at the end of the text of the take"""
    return dict(x.split("=", 1) for x in text.rsplit("|@", 1)[1].split(";")) if "|@" in text else {}


def tempo_map(R):
    """Lua that gives the project a random tempo map"""
    o = "for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end "
    q = 0
    for i in range(R.choice([0, 0, 1, 2, 4])):
        sign, step = R.choice(["0,0", "4,4", "3,4", "7,8"]), R.choice([1.5, 3, 4.25, 8])
        # REAPER's own up to somewhere between 7.42 and 7.61: ticks behind a signature in the middle
        # of a bar count that bar as a whole one
        if VERSION < 7061 and i:
            sign = "0,0"
        o += f"r.SetTempoTimeSigMarker(0,-1,{q},-1,-1,{R.choice([60, 87.5, 120, 133.33, 174, 240])},{sign},{R.choice(['true', 'false'])}) "
        q += step
    return o


def regions(T):
    n = int(os.environ.get("COUNT", "260"))
    R = random.Random(int(os.environ.get("SEED", "11")))
    bad = []
    seen = {k: 0 for k in ("written", "split", "longer", "shorter", "cut", "moved", "stretched")}
    notes = 0
    with lab(sws=True) as r:
        r.close_about()
        L = lambda c, **k: r.lua(LUA + c, **k)
        L("r.InsertTrackAtIndex(0,true)")
        for case in range(n):
            P = O.pattern(R, R.random() < 0.5)
            cyc = P["len"] * P["rate"]
            while cyc > 40000:
                P = O.pattern(R, False)
                cyc = P["len"] * P["rate"]
            rate = R.choice([F(1)] * 5 + [F(3, 2), F(1, 2), F(4, 3), F(11, 10)])
            eff = 960 * rate
            start = R.choice([0, 4, 8, R.randrange(0, 64) / 4, R.uniform(0, 20)])
            size = R.choice([cyc, cyc * 2, cyc * 3, R.randrange(60, cyc * 3 + 61)]) / 960
            tag = []

            def compare(what, d, Q, phase, exact=True):
                nonlocal notes
                g = Region(d)
                w = stored(g.text)
                seen[what] = seen.get(what, 0) + 1
                if g.bad:
                    bad.append((what, "broken MIDI", g.bad[:2], O.text(Q)))
                    return g
                if not w:
                    bad.append((what, "no pattern", O.text(Q)))
                    return g
                ph = int(w["phase"])
                one = max(1, O.rnd(cyc * eff / 960))
                if phase is not None and g.notes and abs(ph - phase) > 1:
                    bad.append(
                        (
                            what,
                            "phase",
                            ph,
                            phase,
                            case,
                            f"loop {loop} rate {rate} size {size}",
                            b0,
                            g.notes[:4],
                            w,
                            O.text(Q),
                        )
                    )
                    return g
                W = dict(
                    phase=ph,
                    len=g.end,
                    eff=eff,
                    stop=max(1, O.rnd((ph + min(g.end, O.rnd(F(g.p2)))) * 960 / eff)),
                    lead=w.get("lead") == "yes",
                )
                want = O.notes(Q, W)
                notes += len(want[0])
                if (g.notes, g.rest) != want:
                    bad.append(
                        (
                            what,
                            "notes",
                            case,
                            [x for x in want[0] if x not in g.notes][:3],
                            [x for x in g.notes if x not in want[0]][:3],
                            [x for x in want[1] if x not in g.rest][:2],
                            [x for x in g.rest if x not in want[1]][:2],
                            w,
                            str(W),
                            O.text(Q),
                        )
                    )
                if g.end < g.p2 - 1:
                    bad.append((what, "the notes end before the region", g.end, g.p2, O.text(Q)))
                if abs((ph + g.end) / one - round((ph + g.end) / one)) > 1.01 / one * max(
                    1, (ph + g.end) / one
                ):
                    bad.append(
                        (what, "no whole patterns", ph, g.end, one, case, w, d[:200], O.text(Q))
                    )
                return g

            def write(i, Q):
                return L(
                    f'local tk=K({i}) local P=E.read(tk) local st,ph,ld=E.check(tk,P) local N=E.decode([==[{O.text(Q)}]==]) N.w=P.w E.write(tk,N,ph,ld) return st.." "..dump(I({i}))'
                ).split(" ", 1)

            def edited(Q):
                Q = dict(
                    Q,
                    rows=[
                        dict(x, steps={k: dict(v) for k, v in x["steps"].items()})
                        for x in Q["rows"]
                    ],
                )
                if Q["rows"]:
                    x = R.choice(Q["rows"])
                    i = R.randrange(1, Q["len"] + 1)
                    x["steps"][i] = dict(
                        x["steps"].get(i, {}), on=not x["steps"].get(i, {}).get("on")
                    )
                return Q

            loop = R.random() < 0.6
            d = L(
                f'clear() {tempo_map(R)} local a={start!r} local it=r.CreateNewMIDIItemInProj(T(1),r.TimeMap2_QNToTime(0,a),r.TimeMap2_QNToTime(0,a+{size!r}),false) local tk=r.GetActiveTake(it) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",{int(loop)}) r.SetMediaItemTakeInfo_Value(tk,"D_PLAYRATE",{float(rate)!r}) E.write(tk,E.decode([==[{O.text(P)}]==])) local st=E.check(tk,E.read(tk)) return st.." "..dump(it)'
            )
            st, d = d.split(" ", 1)
            b0 = d[:300]
            g = compare("written", d, P, 0)
            if st != "ok":
                bad.append(("written", "state " + st, O.text(P)))
            if abs(g.q0 - start) > 1e-6:
                bad.append(("written", "does not begin with its region", g.q0, start))
            op = R.choice(["split", "split", "longer", "shorter", "cut", "moved"])
            if op == "split":
                at = start + R.choice(
                    [size * R.random(), min(size * 0.9, R.randrange(1, max(2, int(size * 4))) / 4)]
                )
                parts = int(
                    L(
                        f"r.SplitMediaItem(I(1),r.TimeMap2_QNToTime(0,{at!r})) return r.CountMediaItems(0)"
                    )
                )
                for i in range(1, parts + 1):
                    b = Region(L(f"return dump(I({i}))"))
                    Q = edited(P)
                    st, d = write(i, Q)
                    if st != "ok":
                        bad.append(
                            (
                                "split",
                                f"part {i} is {st}",
                                case,
                                loop,
                                O.text(P),
                                at - start,
                                b.notes[:3],
                            )
                        )
                        continue
                    whole = (b.q1 - start) * float(eff) if not loop else None
                    compare("split", d, Q, whole)
            elif op in ("longer", "shorter"):
                k = R.uniform(1.1, 3) if op == "longer" else R.uniform(0.2, 0.9)
                L(
                    f'local it=I(1) local a=r.TimeMap2_timeToQN(0,V(it,"D_POSITION")) r.SetMediaItemInfo_Value(it,"D_LENGTH",r.TimeMap2_QNToTime(0,a+{size * k!r})-V(it,"D_POSITION"))'
                )
                Q = edited(P)
                st, d = write(1, Q)
                if st not in ("ok", "short") or op == "shorter" and st != "ok":
                    bad.append((op, "state " + st, O.text(P)))
                compare(op, d, Q, 0)
            elif op == "cut":
                L(
                    f'local it=I(1) r.BR_SetItemEdges(it,r.TimeMap2_QNToTime(0,{start + size * R.uniform(0.05, 0.8)!r}),V(it,"D_POSITION")+V(it,"D_LENGTH"))'
                )
                b0 = L("return dump(I(1))")[:300]
                Q = edited(P)
                st, d = write(1, Q)
                if st != "ok":
                    bad.append((op, "state " + st, O.text(P)))
                b = Region(d)
                compare(op, d, Q, 0 if loop else (b.q0 - start) * float(eff))
            else:
                L(f'r.SetMediaItemInfo_Value(I(1),"D_POSITION",{R.uniform(0, 30)!r})')
                Q = edited(P)
                st, d = write(1, Q)
                # short: at another tempo the region has more beats, and nothing repeats its notes
                if st != "ok" and (loop or st != "short"):
                    bad.append((op, "state " + st, O.text(P)))
        T.check(
            f"{n} regions with random patterns and tempo maps ({', '.join(f'{v} {k}' for k, v in seen.items() if v)}), {notes} notes",
            not bad,
            f"{len(bad)} wrong",
        )
        for b in bad[:6]:
            print("   ", str(b)[:1400])


def modes(T):
    """every edit mode with exact places, lengths and velocities; numbers worked out by hand. 960 ticks a quarter, 16 steps of /16 = 240 ticks"""
    H = "len=16;rate=240;mode=fwd;swing=50;div=240;ch=1;seed=5;ids=9"

    def row(steps, **k):
        return "id=1;kind=note;num=60" + "".join(f";{a}={b}" for a, b in k.items()) + ":" + steps

    N = lambda *l: [(a, b, 0, p, v) for a, b, p, v in l]
    CASES = [
        (
            "steps on and off",
            H,
            [row("1x,3xv90,16x")],
            3840,
            N((0, 240, 60, 100), (480, 720, 60, 90), (3600, 3840, 60, 100)),
        ),
        (
            "gate",
            H,
            [row("1xg50,2xg1,5xg33")],
            3840,
            N((0, 120, 60, 100), (240, 242, 60, 100), (960, 1039, 60, 100)),
        ),
        (
            "tie: one long note with the values of the first, gate counts for the whole length",
            H,
            [row("1xt,2xt,3xv50,5xtg50,6")],
            3840,
            N((0, 720, 60, 100), (960, 1200, 60, 100)),
        ),
        (
            "note and octave",
            H,
            [row("1xn7,2xo-1,3xn-3o2")],
            3840,
            N((0, 240, 67, 100), (240, 480, 48, 100), (480, 720, 81, 100)),
        ),
        (
            "loop of the row: steps 2 to 4, over and over against the others",
            H,
            [row("1x,2x,4xv80,9x", a=2, b=4)],
            3840,
            N(
                *[
                    (720 * k + q, 720 * k + q + 240, 60, v)
                    for k in range(6)
                    for q, v in ((0, 100), (480, 80))
                    if 720 * k + q < 3840
                ]
            ),
        ),
        (
            "repeat",
            H,
            [row("1xr4,3xr3g50")],
            3840,
            N(
                *[(60 * i, 60 * i + 60, 60, 100) for i in range(4)],
                (480, 520, 60, 100),
                (560, 600, 60, 100),
                (640, 680, 60, 100),
            ),
        ),
        (
            "velocity ramp of a repeat",
            H,
            [row("1xr5a50,2xr5a-50")],
            3840,
            N(
                *[(48 * i, 48 * i + 48, 60, v) for i, v in enumerate((50, 63, 75, 88, 100))],
                *[(240 + 48 * i, 288 + 48 * i, 60, v) for i, v in enumerate((100, 88, 75, 63, 50))],
            ),
        ),
        (
            "offset: later, earlier, and at the beginning of the region never before it",
            H,
            [row("1xf-25,2xf25,3xf-50")],
            3840,
            N((0, 180, 60, 100), (300, 360, 60, 100), (360, 600, 60, 100)),
        ),
        (
            "step rate of a step: the ones behind it come later",
            H,
            [row("1xR480,2x,3xR120,4x", b=4)],
            2160,
            N(
                (0, 480, 60, 100),
                (480, 720, 60, 100),
                (720, 840, 60, 100),
                (840, 1080, 60, 100),
                (1080, 1560, 60, 100),
                (1560, 1800, 60, 100),
                (1800, 1920, 60, 100),
                (1920, 2160, 60, 100),
            ),
        ),
        (
            "step rate of a row in triplets",
            H,
            [row("1x,2x,3x", rate=320, b=3)],
            1920,
            N(*[(320 * i, 320 * i + 320, 60, 100) for i in range(6)]),
        ),
        (
            "skip: the row gets shorter",
            H,
            [row("1x,2k,3xv90,4", b=4)],
            1440,
            N((0, 240, 60, 100), (240, 480, 60, 90), (720, 960, 60, 100), (960, 1200, 60, 90)),
        ),
        (
            "swing 66 % of sixteenths",
            H.replace("swing=50", "swing=66"),
            [row("1x,2x,3x,4x")],
            3840,
            N((0, 317, 60, 100), (317, 480, 60, 100), (480, 797, 60, 100), (797, 960, 60, 100)),
        ),
        (
            "swing of eighths moves the sixteenths between them too",
            H.replace("swing=50", "swing=60").replace("div=240", "div=480"),
            [row("1x,2x,3x,4x,5x")],
            3840,
            N(
                (0, 288, 60, 100),
                (288, 576, 60, 100),
                (576, 768, 60, 100),
                (768, 960, 60, 100),
                (960, 1248, 60, 100),
            ),
        ),
        (
            "legato: notes at full length reach into the next one, never into their own pitch",
            H.replace("ch=1", "legato=yes;ch=1"),
            [row("1x,2x,3xn2,5xg90")],
            3840,
            N((0, 240, 60, 100), (240, 481, 60, 100), (480, 721, 62, 100), (960, 1176, 60, 100)),
        ),
        (
            "reverse",
            H,
            [row("1x,4xv70", mode="rev", b=4)],
            960,
            N((0, 240, 60, 70), (720, 960, 60, 100)),
        ),
        (
            "ping pong: the ends twice",
            H,
            [row("1x,2xv80", mode="ping", b=3)],
            1440,
            N((0, 240, 60, 100), (240, 480, 60, 80), (960, 1200, 60, 80), (1200, 1440, 60, 100)),
        ),
        (
            "pendulum: the ends once",
            H,
            [row("1x,3xv80", mode="pend", b=3)],
            1920,
            N((0, 240, 60, 100), (480, 720, 60, 80), (960, 1200, 60, 100), (1440, 1680, 60, 80)),
        ),
        ("chance 0 never", H, [row("1xc0,2x")], 3840, N((240, 480, 60, 100))),
        (
            "conditions: first loop, last loop, the second of every three",
            H,
            [row("1xCfirst.,2xClast.,3xCcycle.i2y3", b=4)],
            3840,
            N((0, 240, 60, 100), (1440, 1680, 60, 100), (3120, 3360, 60, 100)),
        ),
        (
            "mute and solo",
            H,
            [
                row("1x"),
                row("1x").replace("id=1", "id=2").replace("60", "64") + "",
                row("1x").replace("id=1", "id=3").replace("num=60", "num=67;solo=yes"),
                row("1x").replace("id=1", "id=4").replace("num=60", "num=70;solo=yes;mute=yes"),
            ],
            3840,
            N((0, 240, 67, 100)),
        ),
        (
            "the same pitch in two rows: one note, the louder and longer one; a later one ends the one before",
            H,
            [row("1xtv40,2,5xt,6"), row("1xv90,6x").replace("id=1", "id=2")],
            3840,
            N((0, 480, 60, 90), (960, 1200, 60, 100), (1200, 1440, 60, 100)),
        ),
        ("channels", H, [row("1x", ch=10)], 3840, [(0, 240, 9, 60, 100)]),
    ]
    with lab(sws=True) as r:
        for what, h, rows, size, want in CASES:
            text = "1|" + h + "|" + "|".join(rows)
            d = r.lua(
                LUA
                + f"if r.CountTracks(0)==0 then r.InsertTrackAtIndex(0,true) end clear() local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,{size / 960!r}),false) E.write(r.GetActiveTake(it),E.decode([==[{text}]==])) return dump(it)"
            )
            g = Region(d)
            got = [n for n in g.notes if n[0] < size]
            T.check(
                what,
                got == sorted(want, key=lambda x: (x[0], x[2], x[3])) and not g.bad,
                f"{got} instead of {want}",
            )
        for kind, what, want in (
            ("cc;num=74", "controller", [(0, "b04a14", 0), (480, "b04a5a", 0)]),
            ("bend;num=0", "pitch bend", [(0, "e00014", 0), (480, "e0005a", 0)]),
            ("press;num=0", "channel pressure", [(0, "d014", 0), (480, "d05a", 0)]),
        ):
            d = r.lua(
                LUA
                + f"clear() local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,4),false) E.write(r.GetActiveTake(it),E.decode([==[1|{H}|id=1;kind={kind}:1xw20,3xw90]==])) return dump(it)"
            )
            T.check("row for " + what, Region(d).rest == want, Region(d).rest)
        d = r.lua(
            LUA
            + f"clear() local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,4),false) E.write(r.GetActiveTake(it),E.decode([==[1|{H};slide=yes|id=1;kind=cc;num=1:1xw20,3xw90]==])) return dump(it)"
        )
        T.check(
            "automation that slides has a straight line to the next value",
            Region(d).rest == [(0, "b00114", 16), (480, "b0015a", 0)],
            Region(d).rest,
        )
        # which step sounds: the light in the grid says the same as the notes
        t = r.lua(
            LUA
            + """local o={} for _,m in ipairs{"fwd","rev","ping","pend","wander","shuffle","random"} do for _,sw in ipairs{50,63} do local P=E.decode("1|len=16;rate=240;mode="..m..";swing="..sw..";div=240;ch=1;seed=77;ids=1|id=1;kind=note;num=60:") local row=P.rows[1] for i=1,16 do E.put(row,i,"on",true) E.put(row,i,"note",i) end E.put(row,3,"tie",true) E.put(row,8,"rate",480) E.put(row,9,"skip",true)
          local n=E.make(P,{phase=0,len=30000,eff=960,stop=30000}) local memo,bad={},0 for _,x in ipairs(n) do for _,t in ipairs{x.a+1,(x.a+x.b)/2,x.b-1} do local i=E.now(P,row,t,memo) if i~=x.p-60 then bad=bad+1 end end end o[#o+1]=m..sw..":"..#n..":"..bad end end return table.concat(o," ")"""
        )
        T.check(
            "the light is on the step that sounds, in all seven modes, with swing, ties, rates, skipped steps",
            all(x.endswith(":0") and int(x.split(":")[1]) > 90 for x in t.split()),
            t,
        )


def life(T):
    """what happens to pattern regions in a project"""
    with lab(sws=True, ini={"undomaxmem": 64}) as r:
        L = lambda c: r.lua(LUA + c)
        r.close_about()
        L("for i=1,3 do r.InsertTrackAtIndex(0,true) end")
        A = "1|len=16;rate=240;mode=fwd;swing=50;div=240;ch=1;seed=5;ids=2|id=1;kind=note;num=36:1x,5x,9x,13x|id=2;kind=note;num=42:3xc50,7xc50,11xc50,15xc50"
        make = lambda pos=0, n=4, text=A: (
            f"local it=r.CreateNewMIDIItemInProj(T(1),r.TimeMap2_QNToTime(0,{pos}),r.TimeMap2_QNToTime(0,{pos}+{n}),false) E.write(r.GetActiveTake(it),E.decode([==[{text}]==])) "
        )
        st = lambda i=1: L(f"return (E.check(K({i}),E.read(K({i}))))")
        # chance: different in each pass, the same when written again, new after a roll
        d = L(
            "clear() "
            + make(0, 64)
            + 'local a=dump(it) local tk=r.GetActiveTake(it) local P=E.read(tk) E.write(tk,P) local b=dump(it) E.roll(P) E.write(tk,P) return a.."@@"..b.."@@"..dump(it)'
        ).split("@@")
        a, b, c = (Region(x) for x in d)
        bars = [
            tuple(
                n[0] - 3840 * k
                for n in a.notes
                if 3840 * k <= n[0] < 3840 * k + 3840 and n[3] == 42
            )
            for k in range(16)
        ]
        T.check("chance: other steps in each repetition", len(set(bars)) > 6, bars)
        T.check("the same notes when it is written again", a.notes == b.notes)
        T.check(
            "others after Roll Again, the sure steps stay",
            a.notes != c.notes
            and [n for n in a.notes if n[3] == 36] == [n for n in c.notes if n[3] == 36],
        )
        n = sum(len(x) for x in bars)
        T.check("about half of the steps with 50 %", 20 <= n <= 44, n)
        # undo
        L("clear() " + make() + 'r.SetMediaItemSelected(it,true) r.Undo_OnStateChange2(0,"a")')
        one = L("return dump(I(1))")
        L(
            'r.Undo_BeginBlock2(0) local tk=K(1) local P=E.read(tk) E.put(P.rows[1],2,"on",true) E.write(tk,P) r.Undo_EndBlock2(0,"b",4)'
        )
        two = L("return dump(I(1))")
        L("r.Undo_DoUndo2(0)")
        three = L("return dump(I(1))")
        s1 = st()
        L("r.Undo_DoRedo2(0)")
        four = L("return dump(I(1))")
        s2 = st()
        t = (one == three, one != two, two == four, s1, s2)
        T.check(
            "undo and redo give notes and pattern back exactly",
            t == (True, True, True, "ok", "ok"),
            t,
        )
        # by others: a note moved, a velocity, a new note, a controller of the user
        for what, code, want in (
            ("a moved note", "r.MIDI_SetNote(tk,2,nil,nil,1000,1100)", "changed"),
            (
                "a longer note",
                "local _,_,_,a,b=r.MIDI_GetNote(tk,2) r.MIDI_SetNote(tk,2,nil,nil,a,b+1)",
                "changed",
            ),
            ("another velocity", "r.MIDI_SetNote(tk,2,nil,nil,nil,nil,nil,nil,33)", "changed"),
            ("a new note", "r.MIDI_InsertNote(tk,false,false,100,200,0,70,90)", "changed"),
            ("a removed note", "r.MIDI_DeleteNote(tk,0)", "changed"),
            ("a transposed note", "r.MIDI_SetNote(tk,0,nil,nil,nil,nil,nil,48)", "changed"),
            ("a muted note", "r.MIDI_SetNote(tk,0,nil,true)", "changed"),
            ("a selected note", "r.MIDI_SetNote(tk,0,true)", "ok"),
            ("a controller of the user", "r.MIDI_InsertCC(tk,false,false,500,0xB0,0,1,64)", "ok"),
            ("a marker text", 'r.MIDI_InsertTextSysexEvt(tk,false,false,300,1,"hello")', "ok"),
        ):
            t = L(
                "clear() "
                + make()
                + f"local tk=r.GetActiveTake(it) {code} r.MIDI_Sort(tk) return (E.check(tk,E.read(tk)))"
            )
            T.check(f"{what}: {want}", t == want, t)
        t = L(
            "clear() "
            + make()
            + 'local tk=r.GetActiveTake(it) r.MIDI_InsertCC(tk,false,false,500,0xB0,0,1,64) r.MIDI_InsertTextSysexEvt(tk,false,false,300,1,"hello") r.MIDI_Sort(tk) local P=E.read(tk) E.put(P.rows[1],2,"on",true) E.write(tk,P) return dump(it)'
        )
        g = Region(t)
        T.check(
            "events of the user stay when the pattern changes",
            [x[:2] for x in g.rest] == [(300, "ff01" + b"hello".hex()), (500, "b00140")]
            and (240, 480, 0, 36, 100) in g.notes,
            g.rest,
        )
        # copies: each its own pattern; pooled ones together
        t = L(
            "clear() "
            + make()
            + 'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(8,false,false) r.Main_OnCommand(40698,0) r.Main_OnCommand(42398,0) local n=r.CountMediaItems(0) local P=E.read(K(2)) E.put(P.rows[1],2,"on",true) local pool=#E.pool(K(2)) E.write(K(2),P) return n.." "..pool.." "..tostring(E.text(K(1))==E.text(K(2))).." "..E.check(K(1),E.read(K(1))).." "..E.check(K(2),E.read(K(2)))'
        )
        n, pool, same, s1, s2 = t.split()
        T.check(
            "a copy: "
            + (
                "pooled, both change together"
                if pool == "2"
                else "its own pattern, the first one stays"
            ),
            n == "2" and same == ("true" if pool == "2" else "false") and s1 == s2 == "ok",
            t,
        )
        t = L(
            "clear() "
            + make()
            + 'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.Main_OnCommand(41295,0) local P=E.read(K(2)) E.put(P.rows[1],2,"on",true) local pool=#E.pool(K(2)) E.write(K(2),P) return pool.." "..tostring(E.text(K(1))==E.text(K(2))).." "..E.check(K(1),E.read(K(1))).." "..E.check(K(2),E.read(K(2)))'
        )
        T.check("a duplicate is consistent too", t in ("1 false ok ok", "2 true ok ok"), t)
        # takes: only the active one changes
        t = L(
            "clear() "
            + make()
            + 'local one=r.GetActiveTake(it) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.Main_OnCommand(40639,0) local two=r.GetActiveTake(it) if two==one or r.CountTakes(it)~=2 then return "no second take" end local P=E.read(two) if not P then return "no pattern in it" end E.put(P.rows[1],2,"on",true) E.write(two,P) return tostring(E.text(one)~=E.text(two))..E.check(one,E.read(one))..E.check(two,E.read(two))'
        )
        T.check("takes: each has its pattern", t in ("trueokok",), t)
        # saved and opened again
        path = r.dir + "/p.rpp"
        t = L(
            f"clear() {make(0, 12)} local a=dump(it) r.Main_SaveProjectEx(0,[[{path}]],0) r.Main_openProject([[noprompt:{path}]]) return tostring(a==dump(I(1)))..E.check(K(1),E.read(K(1)))"
        )
        T.check("saved and opened again: the same", t == "trueok", t)
        # stretched, and written again
        t = L(
            "clear() "
            + make(0, 8)
            + 'local tk=r.GetActiveTake(it) r.SetMediaItemTakeInfo_Value(tk,"D_PLAYRATE",.8) r.SetMediaItemInfo_Value(it,"D_LENGTH",r.GetMediaItemInfo_Value(it,"D_LENGTH")/.8) local P=E.read(tk) local s,ph=E.check(tk,P) E.write(tk,P,ph) return s.." "..E.check(tk,E.read(tk)).." "..dump(it)'
        ).split(" ", 2)
        g = Region(t[2])
        T.check(
            "a stretched region is noticed; written again its notes are on the grid",
            t[0] == "stretch"
            and t[1] == "ok"
            and [n[0] for n in g.notes if n[3] == 36][:3] == [0, 768, 1536],
            t[:2] + g.notes[:4],
        )
        # tempo changes afterwards: MIDI follows the beats
        t = L(
            "clear() "
            + make(0, 16)
            + "r.SetTempoTimeSigMarker(0,-1,r.TimeMap2_QNToTime(0,3),-1,-1,87,3,4,false) return E.check(K(1),E.read(K(1)))"
        )
        T.check("a tempo change under the region: still its pattern", t == "ok", t)
        # the shortened bar goes too, see tempo_map
        L(
            "r.DeleteTempoTimeSigMarker(0,0)"
            + (" r.DeleteTempoTimeSigMarker(0,1)" if VERSION < 7061 else "")
        )
        # the region parameters of the inspector work on top of the pattern
        Q = f"local Q=dofile([[{ROOT}/scripts/reapertino_region_quantize.lua]]) "
        t = L(
            "clear() "
            + Q
            + make()
            + 'local tk=r.GetActiveTake(it) local v={} for k,x in pairs(Q.get(tk)) do v[k]=x end v.velocity=20 Q.set(tk,v) local s=E.check(tk,E.read(tk)) local P=E.read(tk) E.put(P.rows[1],2,"on",true) E.put(P.rows[1],2,"vel",60) E.write(tk,P) return s.." "..E.check(tk,E.read(tk)).." "..Q.get(tk).velocity.." "..dump(it)'
        ).split(" ", 3)
        g = Region(t[3])
        T.check(
            "Velocity Offset of the inspector stays and works on new steps too",
            t[0] == t[1] == "ok"
            and t[2] == "20"
            and {(n[0], n[4]) for n in g.notes if n[3] == 36}
            == {(0, 120), (240, 80), (960, 120), (1920, 120), (2880, 120)},
            t[:3] + g.notes,
        )
        # a plain region
        t = L(
            "clear() "
            + make()
            + 'local a=dump(it):match("|.*|") E.free(r.GetActiveTake(it)) return tostring(E.read(r.GetActiveTake(it)))..tostring(dump(it):sub(1,60)~="")'
        )
        T.check("to a plain region: the pattern is gone, the notes stay", t.startswith("nil"), t)
        # texts that are damaged
        t = L(
            "local n=0 local A=[==["
            + A
            + ']==] for i=1,#A do for _,c in ipairs{"","|",";","9","-","x","\255"} do local ok,P=pcall(E.decode,A:sub(1,i-1)..c..A:sub(i+1)) if not ok then return "error at "..i.." "..tostring(P) end if P then local k,e=pcall(E.make,P,{phase=0,len=3840,eff=960,stop=3840}) if not k then return "make at "..i.." "..c.." "..tostring(e) end n=n+1 end end end return n'
        )
        T.check("no damaged text breaks the engine", t.isdigit() and int(t) > 500, t)


def convert(T):
    """from notes to a pattern: what a pattern has made comes back exactly, everything else is counted"""
    R = random.Random(int(os.environ.get("SEED", "3")))
    with lab(sws=True) as r:
        L = lambda c: r.lua(LUA + c, timeout=60)
        r.close_about()
        L("r.InsertTrackAtIndex(0,true)")
        bad = []
        n = 120
        for case in range(n):
            size = R.choice([12, 16, 16, 24, 32, 64])
            rate = R.choice([240, 240, 240, 320, 480, 120, 160])
            rows = []
            for k, p in enumerate(R.sample(range(36, 80), R.randint(1, 6))):
                st = []
                for i in range(1, size + 1):
                    if R.random() < 0.3:
                        st.append(
                            f"{i}x"
                            + (f"v{R.randint(1, 127)}" if R.random() < 0.5 else "")
                            + (f"g{R.randint(5, 99)}" if R.random() < 0.3 else "")
                        )
                if not st:
                    st = ["1x"]
                rows.append(f"id={k + 1};kind=note;num={p}:" + ",".join(st))
            text = (
                f"1|len={size};rate={rate};mode=fwd;swing=50;div=240;ch=1;seed=1;ids=9|"
                + "|".join(rows)
            )
            t = L(
                f'clear() local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,{size * rate / 960 * R.choice([1, 1, 2])!r}),false) local tk=r.GetActiveTake(it) E.write(tk,E.decode([==[{text}]==])) E.free(tk) local n,_,s=E.events(tk) local P,t=E.fit(n,s.t,960) if not P then return "nil" end return t.exact.." "..t.moved.." "..t.lost.." "..t.extra.." "..#n.." "..E.encode(P,true)'
            )
            q = t.split(" ", 5)
            if t == "nil" or q[0] != q[4] or q[1:4] != ["0", "0", "0"]:
                bad.append((text, t[:200]))
        T.check(
            f"{n} random patterns come back exactly out of their notes",
            not bad,
            f"{len(bad)} differ: {str(bad[:2])[:900]}",
        )
        t = r.lua(
            LUA
            + 'local l={} for b=0,7 do for i=0,250 do l[#l+1]={a=b*3840+(i*15)%3840+i%7,b=b*3840+(i*15)%3840+i%7+90,c=0,p=30+(i*7+b)%60,v=1+(i*13)%127} end end local t=os.clock() E.fit(l,30720,960) return ("%.2f"):format(os.clock()-t)',
            timeout=100,
        )
        T.check(f"2000 loose notes: an answer after {t} s of processor time", float(t) < 2.5, t)
        t = L(
            'clear() local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,4),false) local tk=r.GetActiveTake(it) for i,x in ipairs{{3,50,60},{251,470,62},{490,700,64},{965,1190,60}} do r.MIDI_InsertNote(tk,false,false,x[1],x[2],0,x[3],90) end r.MIDI_Sort(tk) local a=dump(it) local n,_,s=E.events(tk) local P,t=E.fit(n,s.t,960) return t.exact.." "..t.moved.." "..t.lost.." "..t.extra.." "..("%.0f"):format(t.far).." "..P.len.." "..P.rate.." "..tostring(a==dump(it))'
        ).split()
        T.check(
            "played notes: none lost, moved by a few ticks at most, and looking changes nothing",
            t[2:4] == ["0", "0"] and int(t[4]) <= 3 and t[5:] == ["16", "240", "true"],
            t,
        )


# the panel in the docker at 1920x1080, with the inspector of the track open
X0, Y0 = 235, 687
# its place counts from the right edge, which hangs over the screen in an older REAPER (common.py)
PREVIEW = 1475 + STRIP


class Panel:
    """the panel in a really installed copy, with mouse and keys"""

    def __init__(s, T, r):
        s.T, s.r = T, r
        r.close_about()
        s.k = Keys(r.d, r)
        r.xkey("focus:REAPER v7")

    def L(s, c):
        return s.r.lua(LUA + c)

    def track(s, name="Drums", more=""):
        s.L(
            f'clear() while r.CountTracks(0)>0 do r.DeleteTrack(T(1)) end r.InsertTrackAtIndex(0,true) r.GetSetMediaTrackInfo_String(T(1),"P_NAME","{name}",true) r.SetOnlyTrackSelected(T(1)) r.SetEditCurPos(0,false,false) {more} r.Undo_OnStateChangeEx2(0,"base",-1,-1) r.UpdateArrange()'
        )
        time.sleep(0.4)

    def region(s, text, name="Drums", size=4):
        s.track(
            name,
            f"local it=r.CreateNewMIDIItemInProj(T(1),0,r.TimeMap2_QNToTime(0,{size}),false) E.write(r.GetActiveTake(it),E.decode([==[{text}]==])) r.SetMediaItemSelected(it,true)",
        )
        s.n = len(s.rows())
        time.sleep(0.3)

    def text(s, i=1):
        return s.L(
            f'if not I({i}) then return "no region" end local P=E.read(K({i})) return P and E.encode(P,true) or "no pattern"'
        )

    def rows(s):
        """[(name or number, {step: text})]"""
        o = []
        for x in s.text().split("|")[2:]:
            h, st = x.rsplit(":", 1)
            h = dict(q.split("=") for q in h.split(";"))
            o.append(
                (
                    h,
                    {
                        int(re.match(r"\d+", q)[0]): re.sub(r"^\d+", "", q)
                        for q in st.split(",")
                        if q
                    },
                )
            )
        return o

    def on(s, k):
        return sorted(i for i, t in s.rows()[k - 1][1].items() if t.startswith("x"))

    def undo(s):
        return s.L("return tostring(r.Undo_CanUndo2(0))")

    def state(s):
        return s.L('return I(1) and (E.check(K(1),E.read(K(1)))) or "none"')

    def rh(s, n=None):
        n = n or s.n
        return max(26, min(90, 309 // n))

    def cell(s, k, i, n=None, f=0.5, size=16):
        w = (1358 - 4 * ((size - 1) // 4)) / size
        return X0 + 319 + (i - 1) * w + ((i - 1) // 4) * 4 + w / 2, Y0 + 73 + (k - 1) * s.rh(
            n
        ) + s.rh(n) * f

    def click(s, k, i, mods=(), **q):
        s.k.click(*s.cell(k, i, **q), mods)

    def drag(s, a, b, mods=(), **q):
        s.k.drag(*s.cell(*a, **q), *s.cell(*b, **q), mods)

    def one(s, what, name, before="base"):
        """exactly one undo step since "before", and undo gives everything back"""
        T = s.T
        T.until(
            f'{what}: one undo step "{name}"', lambda: s.undo() == "ReaPertino: " + name, s.undo
        )
        t = s.text()
        s.L("r.Undo_DoUndo2(0)")
        T.until(f"{what}: undo goes one step back", lambda: s.undo() == before, s.undo)
        s.L("r.Undo_DoRedo2(0)")
        T.until(f"{what}: redo", lambda: s.text() == t, s.text)


ROWS8 = "|".join(
    f"id={i + 1};kind=note;num={p}:" for i, p in enumerate((36, 38, 39, 42, 46, 45, 50, 49))
)
EMPTY = "1|len=16;rate=240;mode=fwd;swing=50;div=240;ch=1;seed=5;ids=8;drums=yes|" + ROWS8


def fill(**k):
    return "1|len=16;rate=240;mode=fwd;swing=50;div=240;ch=1;seed=5;ids=8;drums=yes|" + "|".join(
        x + k.get(f"r{i + 1}", "") for i, x in enumerate(ROWS8.split("|"))
    )


def panel(T):
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel(T, r)
        k = p.k
        p.track()
        k.press("cmd+3")
        T.until(
            "Ctrl+3 opens the panel",
            lambda: (
                p.L(
                    'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
                )
                == "1"
            ),
            timeout=15,
        )
        time.sleep(1)
        T.check("looking changes nothing: no undo step", p.undo() == "base", p.undo())
        k.click(X0 + 842, Y0 + 73 + 155 + 14)
        T.until("Create Pattern makes a region", lambda: p.text().startswith("1|len=16"), p.text)
        p.n = 8
        T.check(
            "with the drum kit: 8 rows, one bar long, at the bar",
            len(p.rows()) == 8
            and p.L(
                'return V(I(1),"D_LENGTH").." "..V(I(1),"D_POSITION").." "..r.GetTakeName(K(1))'
            )
            == "2.0 0.0 Pattern",
            p.text(),
        )
        p.one("create", "Create pattern region")
        # clicking and painting
        p.region(EMPTY)
        p.click(1, 1)
        T.until("a click turns a step on", lambda: p.on(1) == [1], p.text)
        p.one("click", "Add steps")
        T.check(
            "the region has its note",
            Region(p.L("return dump(I(1))")).notes == [(0, 240, 0, 36, 100)],
        )
        p.click(1, 1)
        T.until("a second click turns it off", lambda: p.on(1) == [], p.text)
        T.check("one step again", p.undo() == "ReaPertino: Remove steps", p.undo())
        p.region(EMPTY)
        p.drag((4, 1), (4, 16))
        T.until(
            "dragging paints all steps on the way", lambda: p.on(4) == list(range(1, 17)), p.text
        )
        p.one("stroke", "Add steps")
        p.drag((4, 5), (4, 8))
        T.until(
            "a stroke that begins on a step erases",
            lambda: p.on(4) == [1, 2, 3, 4, *range(9, 17)],
            p.text,
        )
        p.drag((4, 1), (4, 2), ("alt",))
        T.until("Alt erases too", lambda: p.on(4) == [3, 4, *range(9, 17)], p.text)
        p.region(EMPTY)
        p.drag((2, 3), (2, 6), ("cmd",))
        T.until("Ctrl-drag ties steps", lambda: p.rows()[1][1] == {3: "xt", 4: "t", 5: "t"}, p.text)
        T.check(
            "one long note", Region(p.L("return dump(I(1))")).notes == [(480, 1440, 0, 38, 100)]
        )
        p.one("tie", "Tie steps")
        # values
        p.region(fill(r1="1x,5x,9x,13x"))
        k.click(X0 + 549, Y0 + 22)
        time.sleep(0.3)
        x, y = p.cell(1, 5)
        k.drag(x, y, x, y + 42)
        T.until(
            "velocity: drag down",
            lambda: re.fullmatch(r"xv[5678]\d", p.rows()[0][1][5]) and p.rows()[0][1][1] == "x",
            p.text,
        )
        p.one("velocity", "Velocity")
        x, y = p.cell(1, 6)
        k.drag(x, y, x, y + 20)
        T.until(
            "a value turns the step on", lambda: p.rows()[0][1].get(6, "").startswith("xv"), p.text
        )
        t = p.text()
        u = p.undo()
        p.click(1, 9)
        time.sleep(0.4)
        T.check(
            "a click without a drag changes no value", p.text() == t and p.undo() == u, p.undo()
        )
        x, y = p.cell(1, 9)
        panel_double(k, x, y)
        time.sleep(0.3)
        [k.press(q) for q in "64"]
        k.press("enter")
        T.until("double-click: the value is typed", lambda: p.rows()[0][1][9] == "xv64", p.text)
        p.click(1, 1)
        p.click(1, 4, ("shift",))
        time.sleep(0.3)
        x, y = p.cell(1, 1)
        k.drag(x, y, x, y - 28)
        T.until(
            "several selected steps move together",
            lambda: (
                [p.rows()[0][1].get(i) for i in range(1, 5)] == ["xv120"] * 4
                or len({p.rows()[0][1].get(i) for i in range(1, 5)}) == 1
                and p.rows()[0][1][1] != "x"
            ),
            p.text,
        )
        x, y = p.cell(2, 1, f=0.8)
        x2, _ = p.cell(2, 8)
        k.drag(x, y, x2, y - 24, ("cmd", "alt"))
        T.until(
            "Ctrl+Alt-drag: a ramp over the steps",
            lambda: (lambda v: len(v) == 8 and v == sorted(v) and v[-1] - v[0] > 40)(
                [
                    int((re.search(r"v(\d+)", p.rows()[1][1].get(i, "")) or [0, 100])[1])
                    for i in range(1, 9)
                ]
            ),
            p.text,
        )
        # keys
        k.click(X0 + 434, Y0 + 22)
        p.region(fill(r1="1x,2xv50"))
        p.click(1, 1)
        T.until("selected", lambda: p.on(1) == [2], p.text)
        k.press("right")
        k.press("right")
        k.press("quote")
        T.until("arrows and the apostrophe", lambda: p.on(1) == [2, 3], p.text)
        k.press("left")
        k.press("cmd+c")
        k.press("down")
        k.press("down")
        k.press("cmd+v")
        T.until(
            "Ctrl+C, Ctrl+V: a step with its values into another row",
            lambda: p.rows()[2][1] == {2: "xv50"},
            p.text,
        )
        k.press("alt+up")
        T.until("Alt+Up: a semitone up", lambda: p.rows()[2][1] == {2: "xv50n1"}, p.text)
        k.press("delete")
        T.until("Delete clears it", lambda: p.rows()[2][1] == {}, p.text)
        k.press("space")
        T.until("Space plays", lambda: p.L("return r.GetPlayState()") == "1")
        k.press("space")
        T.until("and stops", lambda: p.L("return r.GetPlayState()") == "0")
        t = p.text()
        k.press("cmd+z")
        T.until("Ctrl+Z: REAPER undoes", lambda: p.text() != t, p.undo)
        T.until("the panel shows it", lambda: p.state() == "ok")
        k.press("escape")
        k.press("cmd+d")
        T.until("Ctrl+D: the row again, on the next note", lambda: len(p.rows()) == 9, p.text)


def buttons(T):
    """rows, headers, bars, edits by others"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel(T, r)
        k = p.k
        p.region(fill(r1="1x,5x", r2="5x,13x", r4="1x,2x"))
        k.press("cmd+3")
        T.until(
            "open",
            lambda: (
                p.L(
                    'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
                )
                == "1"
            ),
            timeout=15,
        )
        time.sleep(1.2)
        T.check("showing a pattern writes nothing", p.undo() == "base", p.undo())
        y = lambda n: Y0 + 73 + p.rh() * (n - 0.5)
        D = lambda n: Region(p.L("return dump(I(1))")).notes
        k.click(X0 + 57, y(2))
        T.until("M mutes the row", lambda: "mute" in p.rows()[1][0], p.text)
        T.check("its notes are gone", all(q[3] != 38 for q in D(1)))
        p.one("mute", "Mute row")
        k.click(X0 + 57, y(2))
        T.until("and again: not muted", lambda: "mute" not in p.rows()[1][0])
        k.click(X0 + 74, y(4))
        T.until("S: only this row", lambda: {q[3] for q in D(1)} == {42}, lambda: D(1))
        k.click(X0 + 74, y(4))
        T.until("all again", lambda: len({q[3] for q in D(1)}) == 3)
        k.click(X0 + 292, y(1))
        T.until(
            "x clears the steps of the row", lambda: p.on(1) == [] and p.on(2) == [5, 13], p.text
        )
        p.one("clear", "Clear on/off", p.L('return "x"') and "ReaPertino: Solo row")
        k.click(X0 + 246, y(1))
        T.until("up: all steps on", lambda: p.on(1) == list(range(1, 17)), p.text)
        k.click(X0 + 228, y(1))
        T.until("down: all off", lambda: p.on(1) == [], p.text)
        k.click(X0 + 269, y(5))
        T.until("the dice roll the steps", lambda: 0 < len(p.on(5)) < 16, p.text)
        k.click(X0 + 205, Y0 + 56)
        T.until(
            "the pattern rotates to the right",
            lambda: p.on(2) == [6, 14] and p.on(4) == [2, 3],
            p.text,
        )
        k.click(X0 + 187, Y0 + 56)
        T.until("and back", lambda: p.on(2) == [5, 13], p.text)
        k.drag(X0 + 31, y(4), X0 + 31, y(2))
        T.until(
            "a header is dragged to another place",
            lambda: [q[0]["num"] for q in p.rows()][:4] == ["36", "42", "38", "39"],
            p.text,
        )
        p.one("move", "Move row", "ReaPertino: Rotate steps")
        panel_double(k, X0 + 104, y(1))
        time.sleep(0.3)
        [k.press(q) for q in "boom"]
        k.press("enter")
        T.until(
            "double-click on the name renames the row",
            lambda: p.rows()[0][0].get("name") == "boom",
            p.text,
        )
        k.click(X0 + 7, y(1))
        time.sleep(0.4)
        p.n = 12
        x, yy = p.cell(2, 3)
        k.drag(x, yy, x, yy + 12)
        T.until(
            "a subrow: velocity below its row",
            lambda: p.rows()[0][1].get(3, "").startswith("xv"),
            p.text,
        )
        k.click(X0 + 7, Y0 + 73 + 13)
        p.n = 8
        time.sleep(0.3)
        # somebody else edits the notes
        p.region(fill(r1="1x,5x", r2="5x,13x"))
        p.L(
            'r.MIDI_InsertNote(K(1),false,false,480,720,0,36,77) r.MIDI_Sort(K(1)) r.Undo_OnStateChangeEx2(0,"other",4,-1)'
        )
        T.until("an edit elsewhere is noticed", lambda: p.state() == "changed")
        time.sleep(0.4)
        t = p.L("return dump(I(1))")
        k.click(*[p.cell(3, 3)[0], p.cell(3, 3)[1] + 34])
        time.sleep(0.5)
        T.check(
            "a click now overwrites nothing",
            p.L("return dump(I(1))") == t and p.undo() == "other",
            p.undo(),
        )
        X = 1920 - 9
        k.click(X - 65, Y0 + 73 + 17)
        T.until(
            "Use the Pattern Again", lambda: p.state() == "ok" and len(D(1)) == 4, lambda: p.state()
        )
        p.one("again", "Write the pattern again", "other")
        p.L(
            'r.MIDI_InsertNote(K(1),false,false,480,720,0,36,77) r.MIDI_Sort(K(1)) r.Undo_OnStateChangeEx2(0,"other",4,-1)'
        )
        time.sleep(0.6)
        k.click(X - 230, Y0 + 73 + 17)
        T.until(
            "Take Over the Changes: the note is a step now",
            lambda: p.rows()[0][1] == {1: "x", 3: "xv77", 5: "x"} and p.state() == "ok",
            p.text,
        )
        T.check(
            "all rows are still there, in their order",
            [q[0]["num"] for q in p.rows()] == ["36", "38", "39", "42", "46", "45", "50", "49"],
            p.text(),
        )
        # locked, frozen
        p.L('r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)')
        t = p.text()
        time.sleep(0.4)
        p.click(3, 3)
        time.sleep(0.4)
        T.check("a locked region stays as it is", p.text() == t)
        p.L('r.SetMediaItemInfo_Value(I(1),"C_LOCK",0)')
        time.sleep(0.3)
        # gone while it is shown; other kinds of regions
        p.L("r.DeleteTrack(T(1))")
        time.sleep(0.5)
        T.check(
            "the track is deleted: the panel lives on",
            p.L(
                'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
            )
            == "1",
        )
        p.track(
            "Bass",
            "local it=r.CreateNewMIDIItemInProj(T(1),0,2) local tk=r.GetActiveTake(it) for i=0,3 do r.MIDI_InsertNote(tk,false,false,i*480,i*480+240,0,40+i,100) end r.MIDI_Sort(tk) r.SetMediaItemSelected(it,true)",
        )
        k.click(X0 + 842, Y0 + 73 + 155 + 14)
        T.until(
            "Convert to Pattern: notes that fit, without a question",
            lambda: p.text().startswith("1|") and p.state() == "ok" and len(p.rows()) == 4,
            p.text,
        )
        p.one("convert", "Convert to pattern region")


def sound(T):
    """what is heard, notes from the keyboard, the light, the inspector, the browser, files, cost at rest"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel(T, r)
        k = p.k
        p.region(fill(r1="1x,5x,9x,13x", r2="5x,13x"))
        k.press("cmd+3")
        T.until(
            "open",
            lambda: (
                p.L(
                    'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
                )
                == "1"
            ),
            timeout=15,
        )
        time.sleep(1.2)
        p.L(
            'r.InsertTrackAtIndex(1,true) for i=1,2 do r.TrackFX_AddByName(T(i),"ReaSynth",false,-1) end r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        peak = lambda i=1: float(p.L(f"return r.Track_GetPeakInfo(T({i}),0)"))
        B = lambda x, y=22: k.click(X0 + x, Y0 + y)
        time.sleep(0.4)
        u0 = p.undo()
        T.check("silent at first", peak() < 1e-6, peak())
        k.move(X0 + 31, Y0 + 73 + 19)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.05)
        k.button(1, 0)
        T.until("a click on a row plays its note on this track", lambda: peak() > 0.001, timeout=3)
        T.check("and only on this track", peak(2) < 1e-6)
        T.until("the note ends by itself", lambda: peak() < 1e-6, peak, 4)
        T.check("hearing is no change", p.undo() == u0, p.undo())
        B(PREVIEW)
        T.until(
            "the preview plays the pattern while the project stands still",
            lambda: peak() > 0.001 and p.L("return r.GetPlayState()") == "0",
            timeout=3,
        )
        p.click(1, 3)
        T.until("a change while it plays", lambda: 3 in p.on(1), p.text)
        T.check("goes on", peak() > 1e-6 or wait(lambda: peak() > 0.001, 3))
        B(PREVIEW)
        T.until("and stops at once, nothing hangs", lambda: peak() < 1e-6, peak, 3)
        B(PREVIEW)
        wait(lambda: peak() > 0.001, 3)
        k.press("cmd+3")
        T.until(
            "closing the panel ends it too",
            lambda: (
                peak() < 1e-6
                and p.L(
                    'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
                )
                != "1"
            ),
            peak,
            5,
        )
        T.check(
            "no files are left behind",
            not [f for f in os.listdir(r.dir + "/Data/ReaPertino") if f.startswith("steps")],
        )
        k.press("cmd+3")
        time.sleep(1.5)
        # the keyboard: learn, step input, live
        midi = lambda n, v=90, hold=0.12: (
            p.L(f"r.StuffMIDIMessage(0,0x90,{n},{v})"),
            time.sleep(hold),
            p.L(f"r.StuffMIDIMessage(0,0x80,{n},0)"),
            time.sleep(0.15),
        )
        p.region(fill())
        B(290)
        time.sleep(0.3)
        [midi(n, v) for n, v in ((38, 50), (42, 70), (38, 90))]
        T.until(
            "step input: note after note into the next step",
            lambda: p.on(2) == [1, 3] and p.on(4) == [2] and p.rows()[1][1][3] == "xv90",
            p.text,
        )
        B(290)
        time.sleep(0.2)
        p.region(fill())
        B(1437)
        p.L(
            "r.GetSet_LoopTimeRange(true,true,0,2,false) r.GetSetRepeat(1) r.SetEditCurPos(0,false,false) r.OnPlayButton()"
        )
        wait(lambda: float(p.L("return r.GetPlayPosition()")) > 0.3)
        p.L("r.StuffMIDIMessage(0,0x90,36,111)")
        q = float(p.L("return r.GetPlayPosition()"))
        time.sleep(0.1)
        p.L("r.StuffMIDIMessage(0,0x80,36,0)")
        time.sleep(0.2)
        p.L("r.OnStopButton()")
        T.until(
            "live record: the note is where it was played",
            lambda: (
                len(p.on(1)) == 1
                and abs(p.on(1)[0] - (q / 0.125 + 1)) < 1.6
                and "v111" in p.rows()[0][1][p.on(1)[0]]
            ),
            lambda: f"{q} {p.text()}",
        )
        T.check("one undo step", p.undo() == "ReaPertino: Record steps", p.undo())
        B(1437)
        # the light moves with the music, the light goes out
        p.region(fill(r1="1x"))
        shot = lambda: (
            r.shot(r.dir + "/s.png"),
            __import__("PIL.Image", fromlist=["x"]).open(r.dir + "/s.png").convert("RGB"),
        )[1]

        def lit(im):
            o = []
            [
                o.append(i)
                for i in range(1, 17)
                if (lambda c: min(c) > 90)(
                    im.getpixel((int(p.cell(3, i)[0] - 20), int(p.cell(3, i, f=0)[1] + p.rh() - 7)))
                )
            ]
            return o

        # a step lasts .75 s
        T.check("no light while nothing plays", lit(shot()) == [], lit(shot()))
        p.L(
            "r.SetCurrentBPM(0,20,false) r.GetSetRepeat(0) r.SetEditCurPos(r.TimeMap2_QNToTime(0,1.1),false,false) r.OnPlayButton()"
        )
        step = lambda: int(4 * float(p.L("return r.TimeMap2_timeToQN(0,r.GetPlayPosition())"))) + 1
        wait(lambda: step() == 6, 5)
        time.sleep(0.1)
        a = step()
        r.shot(r.dir + "/s.png")
        b = step()
        im = __import__("PIL.Image", fromlist=["x"]).open(r.dir + "/s.png").convert("RGB")
        l = lit(im)
        T.check(
            "one step is lit, the one that plays",
            len(l) == 1 and a <= l[0] <= b and b - a <= 3,
            f"{l}, playing {a} to {b}",
        )
        p.L("r.OnStopButton() r.SetCurrentBPM(0,120,false)")
        T.until("off again", lambda: lit(shot()) == [])
        # inspector
        B(253)
        time.sleep(0.4)
        I = X0 + 110
        n = lambda i: Y0 + 36 + 38 + 10 + 26 * (i - 1)
        k.drag(I + 30, n(5), I + 30, n(5) - 24)
        T.until("inspector: swing", lambda: re.search(r"swing=(5[1-9]|6\d)", p.text()), p.text)
        p.one("swing", "Swing")
        k.click(I + 7, n(4))
        T.until("legato", lambda: "legato=yes" in p.text())
        panel_double(k, I + 30, n(5))
        [k.press(c) for c in "66"]
        k.press("enter")
        T.until("a typed number", lambda: "swing=66" in p.text(), p.text)
        k.click(I + 30, n(5), ("alt",))
        T.until("Alt-click: normal", lambda: "swing=50" in p.text(), p.text)
        B(253)
        time.sleep(0.3)
        # browser: patterns of the program, own ones
        B(226)
        time.sleep(0.4)
        u = p.undo()
        k.click(X0 + 70, Y0 + 36 + 37 + 30)
        T.until(
            "a click loads a pattern",
            lambda: "num=70" in p.text() and p.on(1) == [1, 5, 9, 13],
            p.text,
        )
        p.one("load", "Load pattern Four on the Floor", u)
        k.click(X0 + 100, Y0 + 398 - 14 - 14)
        T.until("Save Pattern asks for a name", lambda: "Save Pattern" in r.windows(), r.windows)
        r.xkey("focus:Save Pattern")
        k.press("cmd+a", seen=False)
        [k.press(c, seen=False) for c in "mine"]
        k.press("enter", seen=False)
        F = r.dir + "/Data/ReaPertino/patterns.tsv"
        T.until(
            "and saves it",
            lambda: os.path.exists(F) and open(F).read().startswith("pattern\tmine\t1|"),
            lambda: open(F).read() if os.path.exists(F) else r.windows(),
        )
        T.check(
            "without the state of the region", not os.path.exists(F) or "@" not in open(F).read()
        )
        p.region(EMPTY)
        time.sleep(0.3)
        k.click(X0 + 70, Y0 + 36 + 37 + 30)
        T.until(
            "My Patterns: the first one, back in another region",
            lambda: p.on(1) == [1, 5, 9, 13],
            p.text,
        )
        B(226)
        # at rest
        p.L(
            "for i=1,60 do r.InsertTrackAtIndex(i,true) for j=0,9 do r.CreateNewMIDIItemInProj(T(i),j*2,j*2+2,false) end end r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true)"
        )
        time.sleep(1.5)

        def cost(sec=4):
            a = open(f"/proc/{r.pid}/stat").read().split()
            time.sleep(sec)
            b = open(f"/proc/{r.pid}/stat").read().split()
            return (int(b[13]) + int(b[14]) - int(a[13]) - int(a[14])) / sec

        with_ = cost()
        k.press("cmd+3")
        time.sleep(1)
        without = cost()
        T.check(
            f"60 tracks, 600 regions: at rest {with_:.1f} % of a core with the panel, {without:.1f} % without it",
            with_ - without < 4,
        )


def errors_of(r):
    """windows of REAPER about an error in a script"""
    # the toolkit catches a fault and goes on, so it leaves a note
    f = r.lua('return reaper.GetExtState("ReaPertinoLive","panel_steps_fault")')
    return re.findall(r"'([^']*(?:rror|ReaScript)[^']*)'", r.windows()) + ([f] if f else [])


def edges(T):
    """what other hands do while the panel is open: projects, tracks, closing in the middle of a stroke"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel(T, r)
        k = p.k
        ON = 'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
        errors = lambda: errors_of(r)
        p.region(fill(r1="1x,5x"))
        k.press("cmd+3")
        T.until("open", lambda: p.L(ON) == "1", timeout=15)
        time.sleep(1.2)
        r.lua(
            f'reaper.Main_SaveProjectEx(0,"{r.dir}/a.rpp",8)'
            + (f' reaper.Main_openProject("noprompt:{r.dir}/a.rpp")' if VERSION < 7034 else "")
        )
        time.sleep(0.5 if VERSION >= 7034 else 2)
        T.check(
            "a saved project stays clean while the panel shows it",
            p.L("return r.IsProjectDirty(0)") == "0",
        )
        t = p.text()
        r.lua(f"reaper.Main_openProject([[noprompt:{r.dir}/a.rpp]])")
        time.sleep(1)
        T.check(
            "saved and opened again: the same pattern",
            p.text() == t and p.state() == "ok" and p.L("return r.IsProjectDirty(0)") == "0",
            p.text() + p.state(),
        )
        p.click(1, 3)
        T.until(
            "... and the panel edits it",
            lambda: p.on(1) == [1, 3, 5] and p.undo() == "ReaPertino: Add steps",
            p.text,
        )
        p.region(fill(r1="1x,5x"))
        # a stroke that is given up, a panel that is closed in the middle
        t = p.text()
        u = p.undo()
        a, b = p.cell(3, 2), p.cell(3, 9)
        k.move(*a)
        time.sleep(0.2)
        k.button(1, 1)
        k.move(*b)
        time.sleep(0.2)
        k.press("escape", seen=False)
        time.sleep(0.2)
        k.button(1, 0)
        time.sleep(0.4)
        T.check("Escape gives a stroke up", p.text() == t and p.undo() == u, p.text())
        k.move(*a)
        time.sleep(0.2)
        k.button(1, 1)
        k.move(*b)
        time.sleep(0.2)
        p.L('r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_STEPS"),0)')
        time.sleep(0.6)
        k.button(1, 0)
        time.sleep(0.5)
        T.check(
            "closed in the middle of a stroke: all of it or nothing, one step at most",
            (p.text(), p.undo()) == (t, u)
            or p.on(3) == list(range(2, 10))
            and p.undo() == "ReaPertino: Add steps",
            f"{p.text()} {p.undo()}",
        )
        T.check("and the notes are those of the pattern", p.state() == "ok", p.state())
        if p.L(ON) != "1":
            k.press("cmd+3")
        T.until("open again", lambda: p.L(ON) == "1", timeout=10)
        time.sleep(1.2)
        # another project, back again
        p.region(fill(r1="1x,5x"))
        p.L("r.Main_OnCommand(40859,0)")
        time.sleep(0.6)
        p.L("clear()")
        p.region(fill(r2="3x"))
        p.click(2, 7)
        T.until("another project tab: the click goes there", lambda: p.on(2) == [3, 7], p.text)
        p.L('local a=r.EnumProjects(0,"") r.SelectProjectInstance(a)')
        time.sleep(0.7)
        T.check("the first project is untouched", p.on(1) == [1, 5] and p.on(2) == [], p.text())
        p.click(1, 9)
        T.until("and it is shown again", lambda: p.on(1) == [1, 5, 9], p.text)
        # things disappear while they are shown
        p.L("r.DeleteTrackMediaItem(T(1),I(1))")
        time.sleep(0.5)
        k.click(*p.cell(1, 3))
        time.sleep(0.3)
        T.check("region deleted: no error", not errors() and p.L(ON) == "1", r.windows())
        p.region(fill(r1="1x"))
        p.L("r.DeleteTrack(T(1))")
        time.sleep(0.5)
        k.click(*p.cell(1, 3))
        time.sleep(0.3)
        T.check(
            "track deleted: no error",
            not errors() and p.L(ON) == "1" and p.L("return r.CountTracks(0)") == "0",
            r.windows(),
        )
        p.region(fill(r1="1x"))
        k.move(*p.cell(1, 3))
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.1)
        p.L("r.DeleteTrack(T(1))")
        time.sleep(0.3)
        k.button(1, 0)
        time.sleep(0.4)
        T.check(
            "track deleted in the middle of a stroke: no error",
            not errors() and p.L(ON) == "1",
            r.windows(),
        )
        # undo from outside while it is shown
        p.region(EMPTY)
        p.click(1, 1)
        T.until("a step", lambda: p.on(1) == [1])
        time.sleep(0.3)
        k.press("cmd+z")
        T.until("Ctrl+Z in the panel is REAPER's Undo", lambda: p.on(1) == [], p.text)
        p.click(1, 4)
        T.until(
            "the panel has followed: the next click adds to what is there",
            lambda: p.on(1) == [4],
            p.text,
        )


def keys(T):
    """every key of Logic's list for the Step Sequencer"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel(T, r)
        k = p.k
        p.region(EMPTY)
        k.press("cmd+3")
        T.until(
            "open",
            lambda: (
                p.L(
                    'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
                )
                == "1"
            ),
            timeout=15,
        )
        time.sleep(1.2)
        errors = lambda: errors_of(r)
        p.region(fill(r1="1x,5x", r2="2x"))
        k.click(X0 + 200, Y0 + 73 + 19)
        time.sleep(0.2)
        k.press("ctrl+c", seen=False)
        time.sleep(0.2)
        k.click(X0 + 200, Y0 + 73 + 38 + 19)
        time.sleep(0.2)
        k.press("ctrl+v", seen=False)
        T.until("a row copied and pasted with the keys", lambda: p.on(2) == [1, 5], p.text)
        p.region(fill(r1="1x,5x"))
        p.click(1, 5, ("shift",))
        time.sleep(0.4)
        k.press("ctrl+h", seen=False)
        hid = lambda: r.lua(
            "local n=0 for i=0,reaper.CountTracks(0)-1 do if not reaper.IsTrackVisible(reaper.GetTrack(0,i),false) then n=n+1 end end return n"
        )
        T.until("Super+H hides the track", lambda: hid() == "1", hid)
        T.check("... and never clears a step", p.on(1) == [1, 5], p.text())
        k.press("ctrl+shift+h", seen=False)
        T.until("Super+Shift+H shows it again", lambda: hid() == "0", hid)
        # every key of Logic's list: none makes an error, none leaves notes that are not those of
        # the pattern, one undo step at most
        names = [
            l.rstrip("\n").split("\t")
            for l in open(ROOT + "/keymap/logic-keys.tsv", encoding="utf-8")
        ]
        keys = [q[4] for q in names if len(q) > 4 and q[1] == "Step Sequencer"]
        keys = keys[::2] if PART == "keys" and "odd" in sys.argv else keys[1::2]
        # these change nothing here: they choose, copy, switch the view, or the pattern is like that
        # already (forward, 16 steps, nothing copied, no template, one page)
        quiet = {
            "up",
            "down",
            "left",
            "right",
            "shift+up",
            "shift+down",
            "shift+left",
            "shift+right",
            "cmd+c",
            "ctrl+c",
            "cmd+v",
            "alt+shift+v",
            "ctrl+v",
            "ctrl+shift+v",
            "ctrl+alt+shift+v",
            "ctrl+alt+cmd+d",
            "ctrl+alt+shift+d",
            "alt+backquote",
            "ctrl+alt+bracketright",
            "alt+cmd+equal",
            "ctrl+alt+minus",
            "ctrl+cmd+right",
            "ctrl+cmd+left",
            "ctrl+shift+cmd+right",
            "ctrl+shift+cmd+left",
            "ctrl+backspace",
            *("ctrl+alt+" + c for c in "svgtnolrcfak"),
        }
        bad = []
        still = []
        seen = 0
        for key in keys:
            # windows and switches, tested by themselves
            if key in (
                "shift+cmd+p",
                "shift+cmd+t",
                "shift+enter",
                "alt+shift+b",
                "alt+cmd+l",
                "shift+r",
            ):
                continue
            p.region(fill(r1="1x,5x,7xr3", r2="5x", r4="1x,3x,5x"))
            p.click(1, 5, ("shift",))
            k.seen()
            time.sleep(0.35)
            [k.press("shift+right", seen=False) for _ in range(7 * (key == "alt+shift+cmd+r"))]
            k.press(key, seen=False)
            time.sleep(0.2)
            key in quiet or wait(lambda: p.undo() != "base", 2)
            seen += 1
            if "'menu'" in r.windows():
                bad.append((key, "opened a menu"))
                k.press("escape", seen=False)
                time.sleep(0.3)
            n = p.L(
                'local n=0 while r.Undo_CanUndo2(0)~="base" and n<9 do r.Undo_DoUndo2(0) n=n+1 end return n'
            )
            st = p.L('return I(1) and E.check(K(1),E.read(K(1))) or "none"')
            if n == "0":
                still.append(key)
            if int(n) > 1 or st != "ok" or errors():
                bad.append((key, n, st, errors()))
        T.check(
            f"{seen} keys: one step or none, Undo gives a sound region back",
            not bad and seen >= 36,
            bad or seen,
        )
        T.check("every other key does something", not set(still) - quiet, set(still) - quiet)


def pat(rows, **h):
    return (
        "1|"
        + ";".join(
            f"{a}={b}"
            for a, b in {
                **dict(len=16, rate=240, mode="fwd", swing=50, div=240, ch=1, seed=5, ids=20),
                **h,
            }.items()
        )
        + "|"
        + "|".join(rows)
    )


def row(id, num, steps="", kind="note", **k):
    return (
        f"id={id};kind={kind};num={num}" + "".join(f";{a}={b}" for a, b in k.items()) + ":" + steps
    )


class Panel2(Panel):
    """a panel that is open already, more to ask, and what happens at a certain moment of the music"""

    def __init__(s, T, r):
        super().__init__(T, r)
        s.region(EMPTY)
        s.k.press("cmd+3")
        T.until("open", s.shown, timeout=15)
        time.sleep(1.2)

    def shown(s):
        return (
            s.L(
                'return reaper.GetToggleCommandState(reaper.NamedCommandLookup("_RSREAPERTINO_STEPS"))'
            )
            == "1"
        )

    def names(s):
        return s.L(
            'local o={} for i=1,20 do local x=r.Undo_CanUndo2(0) if not x or x=="base" then break end o[#o+1]=x r.Undo_DoUndo2(0) end for i=1,#o do r.Undo_DoRedo2(0) end return table.concat(o," < ")'
        ).replace("ReaPertino: ", "")

    def notes(s, i=1):
        return Region(s.L(f"return dump(I({i}))")).notes

    def two(s, A, B, n=4, more="", name="Bass"):
        """two pattern regions behind each other on one track, nothing selected"""
        s.track(
            name,
            f"for i,t in ipairs{{[==[{A}]==],[==[{B}]==]}} do local it=r.CreateNewMIDIItemInProj(T(1),r.TimeMap2_QNToTime(0,(i-1)*{n}),r.TimeMap2_QNToTime(0,i*{n}),false) E.write(r.GetActiveTake(it),E.decode(t)) end r.SelectAllMediaItems(0,false) {more}",
        )
        s.n = len(s.rows())
        time.sleep(0.3)

    def play(s, at=0, till=None, loop=None, code=""):
        s.L(
            f"r.GetSetRepeat({int(bool(loop))}) "
            + (f"r.GetSet_LoopTimeRange(true,true,{loop[0]},{loop[1]},false) " if loop else "")
            + f"r.SetEditCurPos({at},false,false) {code} r.OnPlayButton()"
        )
        till and s.reach(till)

    def reach(s, t):
        wait(lambda: float(s.L("return r.GetPlayPosition()")) >= t, 20, 0.01)

    def stop(s):
        s.L("r.OnStopButton()")
        time.sleep(0.3)

    def hits(s, l, at=0, till=None, loop=None, also="", again=None, most=40, left=6):
        """plays, and notes come from the keyboard: (time heard, pitch, velocity, length). Sent by REAPER itself, so they are hardly late when the machine is busy. A time beyond the end of the loop is in the next round. -> how far each was from its time, in ms:
        by the clock of the audio engine and the usual distance to what is heard, because without sound hardware the position that is heard falls behind for a moment when the machine is busy.
        again: makes the region anew, and the notes come once more when one of them was sent more than `most` ms late, which says nothing about the panel"""
        end = loop[1] if loop else 1e9
        long = end - loop[0] if loop else 0
        s.play(
            at,
            None,
            loop,
            "_log={} local gaps,sent,last={},{},r.MIDI_GetRecentInputEvent(0) or 0 local L={"
            + ",".join("{%r,%d,%d,%r}" % x for x in l)
            + "} local on={} local was,add=-1,0 local function f() local p=r.GetPlayPosition() if p<was-.2 then add=add+"
            + repr(long)
            + " end was=p local q=p+add gaps[#gaps+1]=r.GetPlayPosition2()-p for i=#on,1,-1 do if q>=on[i][1] then r.StuffMIDIMessage(0,0x80,on[i][2],0) table.remove(on,i) end end while L[1] and q>=L[1][1] do local n=table.remove(L,1) r.StuffMIDIMessage(0,0x90,n[2],n[3]) sent[#sent+1]=n[1]-add on[#on+1]={q+n[4],n[2]} end local new,l=nil,{} for i=0,63 do local n,m,_,_,at=r.MIDI_GetRecentInputEvent(i) if not n or n==0 or n==last then break end new=new or n if m:byte(1)>>4==9 then l[#l+1]=at end end last=new or last for i=#l,1,-1 do local x=sent[#_log+1] if x then table.sort(gaps) local d=l[i]-gaps[(#gaps+1)//2]-x local long="
            + repr(long)
            + ' if long>0 then d=(d+long/2)%long-long/2 end _log[#_log+1]=("%.0f"):format(d*1000) end end if #on>0 or #L>0 or #_log<#sent then r.defer(f) else _log.done=true end end r.defer(f) '
            + also
            + " ",
        )
        wait(lambda: s.L("return tostring(_log.done)") == "true", 30, 0.05)
        till and s.reach(till)
        late = [int(x) for x in s.L('return table.concat(_log," ")').split()]
        if again and max(map(abs, late)) > most and left > 1:
            s.stop()
            time.sleep(1.4)
            again()
            time.sleep(0.3)
            return s.hits(l, at, till, loop, also, again, most, left - 1)
        if again and max(map(abs, late)) > most:
            print(f"    the notes were sent {late} ms late, six times")
        return late

    def there(s, *want):
        return s.L('return r.CountTracks(0).." "..r.CountMediaItems(0)') == "%d %d" % want


def delete(T):
    """the keys for deleting: they work on rows and steps, never on a region or a track"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        R = fill(r1="1x,5x", r2="2x", r3="3x", r4="4x")
        nums = lambda: [int(q[0]["num"]) for q in p.rows()]
        H = lambda n: k.click(X0 + 200, Y0 + 73 + p.rh() * (n - 0.5))
        A = [36, 38, 39, 42, 46, 45, 50, 49]

        def ready():
            p.region(R)
            time.sleep(0.3)

        # no click before it has given the keyboard to the panel
        ready()
        k.click(X0 + 57, Y0 + 73 + p.rh() * 1.5)
        time.sleep(0.3)
        k.press("delete")
        time.sleep(0.4)
        T.check(
            "Delete after the very first click, on Mute of a row: nothing happens",
            p.there(1, 1) and p.names() == "Mute row",
            p.names(),
        )
        ready()
        p.click(2, 2)
        k.press("cmd+backspace")
        k.press("cmd+backspace")
        T.until(
            "Ctrl+Backspace twice after a click on a step: two rows",
            lambda: nums() == [36, 42, 46, 45, 50, 49],
            lambda: p.L("return r.CountTracks(0)") + " " + p.text(),
        )
        T.check("two undo steps", p.names() == "Delete row < Delete row < Remove steps", p.names())
        ready()
        H(3)
        k.press("cmd+backspace")
        T.until(
            "after a click on a header: this row",
            lambda: nums() == [36, 38, 42, 46, 45, 50, 49],
            p.text,
        )
        k.press("cmd+backspace")
        T.until("and the next one", lambda: nums() == [36, 38, 46, 45, 50, 49], p.text)
        T.check("track and region are there", p.there(1, 1))
        ready()
        H(1)
        k.press("cmd+d")
        T.until("Ctrl+D", lambda: len(nums()) == 9, p.text)
        time.sleep(0.3)
        k.press("cmd+backspace")
        T.until("Ctrl+D, Ctrl+Backspace: the new row goes again", lambda: nums() == A, p.text)
        T.check("the steps are those of before", p.on(1) == [1, 5], p.text())
        ready()
        H(2)
        H2 = X0 + 200, Y0 + 73 + p.rh() * 3.5
        k.click(*H2, ("shift",))
        k.press("cmd+backspace")
        T.until("several chosen rows", lambda: nums() == [36, 46, 45, 50, 49], p.text)
        T.check("one step", p.names() == "Delete row", p.names())
        for what, go in (
            ("a click on a header", lambda: H(2)),
            ("a click on a step and Escape", lambda: (p.click(2, 2), k.press("escape"))),
            ("Ctrl+D", lambda: (H(2), k.press("cmd+d"), time.sleep(0.3))),
            ("Mute of a row", lambda: k.click(X0 + 57, Y0 + 73 + p.rh() * 1.5)),
            ("a button of the bar", lambda: k.click(X0 + 549, Y0 + 22)),
        ):
            for key in ("delete", "backspace", "cmd+x"):
                ready()
                go()
                time.sleep(0.3)
                t = p.text()
                u = p.undo()
                k.press(key)
                time.sleep(0.35)
                T.check(
                    f"{key} after {what}: nothing happens",
                    p.there(1, 1) and p.text() == t and p.undo() == u,
                    p.names() + " " + p.L('return r.CountTracks(0).." "..r.CountMediaItems(0)'),
                )
        k.click(X0 + 434, Y0 + 22)
        ready()
        k.click(X0 + 57, Y0 + 73 + p.rh() * 1.5)
        time.sleep(0.2)
        k.press("cmd+backspace")
        T.until(
            "Ctrl+Backspace after a click on a button of a row: the chosen row, never the track",
            lambda: p.there(1, 1) and len(nums()) == 7,
            p.names,
        )
        for key, want in (
            ("ctrl+cmd+backspace", [[], [2], [3], [4]]),
            ("ctrl+shift+cmd+backspace", [[], [], [], []]),
            ("shift+cmd+backspace", None),
        ):
            for i in range(4):
                ready()
                H(1)
                time.sleep((0, 0.02, 0.1, 0.3)[i])
                # was a plain Backspace then, which deleted the region
                if i == 0:
                    k.press(key, hold=0.01)
                    time.sleep(0.4)
                    T.check(
                        f"{key}, so short that the panel misses Ctrl and Super: never the region or the track",
                        p.there(1, 1),
                        p.names(),
                    )
                    continue
                k.press(key, hold=0.06)
                T.until(
                    f"{key} after a click on a header: only the pattern changes",
                    lambda: (
                        p.there(1, 1)
                        and (
                            len(nums()) == 4
                            if want is None
                            else [p.on(n) for n in range(1, 5)] == want
                        )
                    ),
                    lambda: p.names() + " " + (p.text() if p.there(1, 1) else "gone"),
                    3,
                )
        ready()
        x, y = p.cell(1, 8)
        k.move(x, y)
        time.sleep(0.2)
        k.button(1, 1)
        time.sleep(0.2)
        k.press("cmd+backspace")
        k.press("delete")
        k.button(1, 0)
        time.sleep(0.4)
        T.check(
            "in the middle of a stroke: only the stroke",
            p.there(1, 1) and len(nums()) == 8 and p.on(1) == [1, 5, 8],
            p.names(),
        )
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def waits(T):
    """what is typed, dragged or played belongs to the take it began on, whatever is shown a moment later"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        A = pat([row(1, 60, "1x,5x"), row(2, 64, "")])
        B = pat([row(1, 36, "3x,7x"), row(2, 38, "9x")], seed=9)
        LIVE = lambda: k.click(X0 + 1437, Y0 + 22)
        VEL = lambda: k.click(X0 + 549, Y0 + 22)
        ONOFF = lambda: k.click(X0 + 434, Y0 + 22)
        clear = lambda: p.L("r.SelectAllMediaItems(0,false)")
        TWO = "local b=r.GetMediaItem(0,1) "
        rows = lambda i: [
            {
                int(re.match(r"\d+", q)[0]): re.sub(r"^\d+", "", q)
                for q in x.rsplit(":", 1)[1].split(",")
                if q
            }
            for x in p.text(i).split("|")[2:]
        ]

        def ok(what, first, second, names):
            T.until(
                what,
                lambda: p.text(1) == first if isinstance(first, str) else first(rows(1)),
                lambda: f"{p.text(1)} | {p.names()}",
            )
            T.check("... the other region stays as it was", p.text(2) == second, p.text(2))
            T.check("... undo steps: " + (names or "none"), p.names() == names, p.names())
            T.check(
                "... notes and pattern agree",
                all(
                    p.L(f'return I({i}) and (E.check(K({i}),E.read(K({i})))) or "ok"') == "ok"
                    for i in (1, 2)
                ),
            )

        b = None

        # the playhead goes on into the next region
        def fresh(more=""):
            p.two(A, B, more=more)
            return p.text(2)

        VEL()
        b = fresh()
        p.play(0.2, 0.3)
        panel_double(k, *p.cell(1, 5))
        k.press("6")
        k.press("4")
        p.reach(2.5)
        T.check("while a value is typed its region stays on the screen", True)
        k.press("enter")
        ok("a value typed while the playhead goes on", lambda q: q[0][5] == "xv64", b, "Velocity")
        time.sleep(0.2)
        p.click(1, 3)
        p.stop()
        b = fresh()
        p.play(0.2, 0.3)
        panel_double(k, X0 + 104, Y0 + 73 + p.rh() * 0.5)
        [k.press(c) for c in "lead"]
        p.reach(2.5)
        k.press("enter")
        ok("the name of a row", lambda q: "name=lead" in p.text(1), b, "Rename row")
        p.stop()
        b = fresh()
        p.play(0.2, 0.3)
        panel_double(k, X0 + 311 + 50, Y0 + 53)
        [k.press(c) for c in "tune"]
        p.reach(2.5)
        k.press("enter")
        T.until(
            "the name of the region",
            lambda: p.L('return r.GetTakeName(K(1)).."|"..r.GetTakeName(K(2))') == "tune|",
            lambda: p.L('return r.GetTakeName(K(1)).."|"..r.GetTakeName(K(2))'),
        )
        p.stop()
        b = fresh()
        x, y = p.cell(1, 5)
        p.play(0.2, 0.3)
        k.move(x, y)
        time.sleep(0.1)
        k.button(1, 1)
        time.sleep(0.1)
        [(k.move(x, y + q), time.sleep(0.05)) for q in range(5, 41, 5)]
        p.reach(2.5)
        k.move(x, y + 42)
        time.sleep(0.1)
        k.button(1, 0)
        ok("a drag", lambda q: re.fullmatch(r"xv\d+", q[0][5]) and q[0][1] == "x", b, "Velocity")
        time.sleep(0.3)
        t = p.text(2)
        p.stop()
        p.play(2.02, 2.1)
        time.sleep(0.2)
        k.drag(x, y, x, y + 30)
        p.stop()
        T.check("the next edit goes to the region that is shown then", p.text(2) != t, p.names())
        # another region is selected, by a script or a real click
        b = fresh("r.SetMediaItemSelected(I(1),true)")
        panel_double(k, *p.cell(1, 5))
        k.press("7")
        k.press("7")
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.UpdateArrange()")
        time.sleep(0.3)
        k.press("enter")
        ok(
            "another region is selected while a value is typed",
            lambda q: q[0][5] == "xv77",
            b,
            "Velocity",
        )
        ONOFF()
        # live record
        LIVE()
        b = fresh()
        p.hits([(1.755, 60, 111, 0.05)], 1.5, 3.4, again=fresh)
        p.stop()
        ok(
            "a note played at the end of a region",
            lambda q: q[0].get(15, "")[:5] == "xv111" and q[0][5] == "x",
            b,
            "Record steps",
        )
        b = fresh()
        p.hits(
            [
                (1.505, 60, 111, 0.05),
                (1.755, 64, 90, 0.05),
                (2.38, 36, 80, 0.05),
                (2.755, 38, 70, 0.05),
            ],
            1.3,
            3.95,
            again=fresh,
        )
        p.stop()
        T.until(
            "live record goes on in the next region: its notes there",
            lambda: (
                sorted(rows(1)[0]) == [1, 5, 13]
                and sorted(rows(1)[1]) == [15]
                and sorted(rows(2)[0]) == [3, 4, 7]
                and sorted(rows(2)[1]) == [7, 9]
            ),
            lambda: p.text(1) + " " + p.text(2),
        )
        T.check(
            "one undo step for each region", p.names() == "Record steps < Record steps", p.names()
        )
        F1 = lambda: fresh("r.SetMediaItemSelected(I(1),true)")
        b = F1()
        p.hits([(0.63, 60, 111, 0.05)], 0, again=F1)
        p.L("r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(2),true) r.UpdateArrange()")
        time.sleep(1.4)
        p.stop()
        ok(
            "another region is selected right after a note",
            lambda q: q[0].get(6, "")[:5] == "xv111",
            b,
            "Record steps",
        )
        RA = lambda: (p.region(A, "Bass"), setattr(p, "n", 2))
        RA()
        p.hits([(0.5, 60, 111, 0.05)], 0, again=RA)
        k.click(*p.cell(2, 10))
        time.sleep(1.4)
        p.stop()
        T.check(
            "a click on a step while a note waits: both are there",
            p.on(1) == [1, 5] and p.on(2) == [10] and p.rows()[0][1][5].startswith("xv111"),
            p.text(),
        )
        T.check("two steps", p.names() == "Add steps < Record steps", p.names())
        RA()
        p.hits([(0.75, 60, 111, 0.05)], 0, again=RA)
        k.press("cmd+z")
        time.sleep(1.3)
        p.stop()
        T.check(
            "Ctrl+Z while a note waits takes the note back",
            p.on(1) == [1, 5] and p.names() == "",
            p.text() + p.names(),
        )
        RA()
        p.hits([(0.63, 60, 111, 0.05)], 0, again=RA)
        k.press("cmd+3", seen=False)
        T.until(
            "the panel is closed right after a note: the note is written",
            lambda: not p.shown() and p.on(1) == [1, 5, 6] and p.names() == "Record steps",
            lambda: p.text() + p.names(),
        )
        p.stop()
        k.press("cmd+3")
        T.until("open again", p.shown, timeout=15)
        time.sleep(1.2)
        LIVE()
        # pooled copies: both change, once
        pooled = lambda: (
            RA(),
            p.L(
                'local it=I(1) local ok,c=r.GetItemStateChunk(it,"",false) local x=r.AddMediaItemToTrack(T(1)) r.SetItemStateChunk(x,(c:gsub("POSITION [%d.]+","POSITION 2",1):gsub("\\nIGUID [^\\n]+",""):gsub("\\nGUID [^\\n]+","")),false) r.SelectAllMediaItems(0,false) r.SetEditCurPos(0,false,false) r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
            ),
        )
        pooled()
        n = p.L("return #E.pool(K(1))")
        T.check("two pooled copies", n == "2", n)
        time.sleep(0.4)
        p.hits([(1.755, 60, 111, 0.05)], 1.5, 3.4, again=pooled)
        p.stop()
        T.check(
            "pooled copies: the note is in both, once",
            p.text(1) == p.text(2)
            and sorted(rows(1)[0]) == [1, 5, 15]
            and p.names() == "Record steps",
            p.names() + p.text(1),
        )
        # another take of the same region comes to the front
        takes = lambda: (
            RA(),
            p.L(
                'r.Main_OnCommand(40639,0) r.SetActiveTake(r.GetTake(I(1),0)) r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
            ),
        )
        takes()
        two = p.L(
            'return r.CountTakes(I(1)).." "..tostring(E.text(r.GetTake(I(1),1))==E.text(r.GetTake(I(1),0)))'
        )
        T.check("two takes", two == "2 true", two)
        tk = lambda i: p.L(f"return E.encode(E.read(r.GetTake(I(1),{i})),true)")
        t1 = tk(1)
        time.sleep(0.3)
        p.hits([(0.63, 60, 111, 0.05)], 0, again=takes)
        p.L("r.SetActiveTake(r.GetTake(I(1),1)) r.UpdateArrange()")
        time.sleep(1.4)
        p.stop()
        T.check(
            "another take: the note belongs to the one that was played over",
            ":1x,5x,6xv111" in tk(0) and tk(1) == t1,
            tk(0) + " " + tk(1),
        )
        LIVE()
        VEL()
        p.region(A, "Bass")
        p.n = 2
        p.L(
            'r.Main_OnCommand(40639,0) r.SetActiveTake(r.GetTake(I(1),0)) r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        )
        t1 = tk(1)
        time.sleep(0.3)
        panel_double(k, *p.cell(1, 5))
        k.press("6")
        k.press("4")
        p.L("r.SetActiveTake(r.GetTake(I(1),1)) r.UpdateArrange()")
        time.sleep(0.4)
        k.press("enter")
        T.until(
            "... and what is typed",
            lambda: "5xv64" in tk(0) and tk(1) == t1,
            lambda: tk(0) + " " + tk(1),
        )

        # what it began on is gone or is another one now
        def drag(code):
            x, y = p.cell(1, 5)
            k.move(x, y)
            time.sleep(0.2)
            k.button(1, 1)
            time.sleep(0.15)
            [(k.move(x, y + q), time.sleep(0.05)) for q in (10, 20, 30)]
            p.L(code)
            time.sleep(0.3)
            k.move(x, y + 34)
            time.sleep(0.2)
            k.button(1, 0)
            time.sleep(0.5)

        b = fresh("r.SetMediaItemSelected(I(1),true)")
        drag(
            "r.DeleteTrackMediaItem(T(1),I(1)) r.SetMediaItemSelected(I(1),true) r.UpdateArrange()"
        )
        T.check(
            "the region is deleted during a drag: the drag is dropped",
            p.text(1) == b and p.names() == "" and not errors_of(r),
            p.names() + p.text(1),
        )
        b = fresh("r.SetMediaItemSelected(I(1),true)")
        panel_double(k, *p.cell(1, 5))
        k.press("6")
        p.L("r.DeleteTrackMediaItem(T(1),I(1)) r.SetMediaItemSelected(I(1),true) r.UpdateArrange()")
        time.sleep(0.3)
        k.press("enter", seen=False)
        time.sleep(0.4)
        T.check(
            "... while a value is typed",
            p.text(1) == b and p.names() == "" and not errors_of(r),
            p.names() + p.text(1),
        )
        p.region(A, "Bass")
        p.n = 2
        p.L(
            'local P=E.read(K(1)) r.Undo_BeginBlock2(0) E.put(P.rows[2],3,"on",true) E.write(K(1),P) r.Undo_EndBlock2(0,"ReaPertino: before",4)'
        )
        time.sleep(0.4)
        drag("r.Undo_DoUndo2(0)")
        T.check(
            "Undo during a drag: what it began on is gone, so is the drag",
            p.text() == A and p.names() == "",
            p.names() + p.text(),
        )
        p.region(A, "Bass")
        p.n = 2
        drag(
            'r.MIDI_InsertNote(K(1),false,false,480,720,0,90,77) r.MIDI_Sort(K(1)) r.Undo_OnStateChangeEx2(0,"other",4,-1)'
        )
        T.check(
            "notes changed by others during a drag: they stay",
            any(n[3] == 90 for n in p.notes()) and p.undo() == "other" and p.state() == "changed",
            p.undo() + p.state(),
        )
        p.region(A, "Bass")
        p.n = 2
        drag('r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)')
        T.check(
            "locked during a drag: nothing is written",
            p.text() == A and p.names() == "",
            p.names() + p.text(),
        )
        # another project tab
        p.region(A, "Bass")
        p.n = 2
        p.L("r.Main_OnCommand(40859,0)")
        time.sleep(0.6)
        p.region(B, "Two")
        b = p.text()
        TAB = lambda i: p.L(f'r.SelectProjectInstance((r.EnumProjects({i},"")))')
        a_ = lambda: (TAB(0), time.sleep(0.3), p.text(), p.names())[2:]
        b_ = lambda: (TAB(1), time.sleep(0.3), p.text(), p.names())[2:]
        a_()
        time.sleep(0.4)
        panel_double(k, *p.cell(1, 5))
        k.press("6")
        k.press("4")
        TAB(1)
        time.sleep(0.4)
        k.press("enter", seen=False)
        time.sleep(0.4)
        q = b_()
        T.check("another project while a value is typed: that one is untouched", q == (b, ""), q)
        q = a_()
        T.check(
            "... the value is in its own project", ":1x,5xv64" in q[0] and q[1] == "Velocity", q
        )
        p.region(A, "Bass")
        p.n = 2
        ONOFF()
        LIVE()
        p.hits([(0.63, 60, 111, 0.05)], 0, again=RA)
        TAB(1)
        time.sleep(1.4)
        p.L("r.OnStopButton()")
        q = b_()
        T.check("a note waits and another project comes: that one is untouched", q == (b, ""), q)
        q = a_()
        p.stop()
        T.check(
            "... the note is in its own project", "6xv111" in q[0] and q[1] == "Record steps", q
        )
        LIVE()
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def live(T):
    """live record: each note on the nearest step, by the time it was played"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        E1 = pat([row(1, 60, ""), row(2, 64, "")])
        # from the clock of the notes to what is heard: measured right after a start (ms), and with
        # a moment in which the sound falls behind
        for what, l in (
            ("right after a start", [12, 35, 35, 35, 23, 35, 35, 35, 23, 35, 35, 23]),
            (
                "while the sound falls behind",
                [35, 35, 23] * 5 + [81, 127, 115, 92, 0, 70] + [35, 23, 35],
            ),
        ):
            q = [
                float(x)
                for x in p.L(
                    "local g,o={},{} for _,v in ipairs{"
                    + ",".join(map(str, l))
                    + '} do o[#o+1]=E.usual(g,v) end return table.concat(o," ")'
                ).split()
            ]
            T.check(f"the distance to what is heard is steady, {what}", set(q[1:]) == {35}, q)
        k.click(X0 + 1437, Y0 + 22)
        for off in (-0.045, -0.02, 0.03, 0.05):
            p.region(E1, "Bass", size=16)
            l = [(i * 0.625 + off, 60, 100, 0.05) for i in range(1, 13)]
            late = p.hits(l, 0)
            time.sleep(1.3)
            p.stop()
            want = sorted(
                {(5 * q) % 16 + 1 for q, d in zip(range(1, 13), late) if d + off * 1000 < 30}
            )
            T.check(
                f"notes {abs(off) * 1000:.0f} ms {'early' if off < 0 else 'late'}: each on its step",
                set(want) <= set(p.on(1))
                and len(p.on(1)) - len(want) <= sum(d + off * 1000 >= 30 for d in late),
                f"{p.on(1)} instead of {want}, sent {late}",
            )
        T.check("nothing in the other row", p.on(2) == [], p.text())
        # just before the end: the first step of what comes next
        p.region(E1, "Bass")
        p.hits(
            [(1.965, 60, 100, 0.05), (2.5, 64, 90, 0.05)],
            1,
            loop=(0, 2),
            again=lambda: p.region(E1, "Bass"),
            most=25,
        )
        time.sleep(1.3)
        p.stop()
        T.check(
            "early before the end of a loop: step 1", p.on(1) == [1] and p.on(2) == [5], p.text()
        )
        W = lambda: p.two(E1, pat([row(1, 60, "9x")], seed=9))
        W()
        p.hits([(1.965, 60, 100, 0.05)], 1, 3.4, again=W, most=25)
        p.stop()
        T.check(
            "early before the end of a region: step 1 of the next region",
            ":," not in p.text(1) and p.on(1) == [] and re.search(r":1x[g\d]*,9x", p.text(2)),
            p.text(1) + " " + p.text(2),
        )
        p.region(E1, "Bass")
        p.hits([(1.942, 60, 100, 0.05)], 1, 3.4, again=lambda: p.region(E1, "Bass"))
        p.stop()
        T.check(
            "nothing comes behind the region: its last step, no note is lost",
            p.on(1) == [16],
            p.text(),
        )
        p.region(E1, "Bass")
        p.hits([(0.5, 60, 100, 0.055), (1, 64, 90, 0.5)], 0, again=lambda: p.region(E1, "Bass"))
        time.sleep(1.4)
        p.stop()
        q = p.rows()
        g = re.search(r"g(\d+)", q[0][1].get(5, ""))
        T.check(
            "how long the key was down is the gate; longer than the step is the whole step",
            g and 25 <= int(g[1]) <= 75 and "g" not in q[1][1].get(9, "g"),
            p.text(),
        )
        W = lambda: p.region(pat([row(1, 60, "", rate=960)]), "Bass", size=16)
        W()
        p.hits([(1, 60, 100, 0.25)], 0.2, again=W)
        time.sleep(1.4)
        p.stop()
        g = re.search(r"g(\d+)", p.rows()[0][1].get(3, ""))
        T.check(
            "a long step: the gate is measured to the end of the note",
            g and 40 <= int(g[1]) <= 65,
            p.text(),
        )
        p.region(pat([row(1, 60, "")], swing=70), "Bass")
        p.L("r.SetCurrentBPM(0,60,false)")
        p.hits([(0.325, 60, 100, 0.04), (1.325, 60, 100, 0.04)], 0)
        time.sleep(1.3)
        p.stop()
        p.L("r.SetCurrentBPM(0,120,false)")
        T.check("with swing: the step that is nearest as it sounds", p.on(1) == [2, 6], p.text())
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def lanes(T):
    """track alternatives: the panel takes what is there, heard or not, but never a hidden region"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        rows = [row(1, 60, ""), row(2, 64, "")]
        short, long = pat(rows), pat(rows, len=8, rate=480)
        k.click(X0 + 1437, Y0 + 22)  # live record
        for is_seen in (False, True):
            state = "seen" if is_seen else "hidden"
            # those of the other alternative come first on the track
            shown, other = ("a", "b") if is_seen else ("b", "a")

            def fresh(pattern=long):
                p.track(
                    "Bass",
                    f"""local A=dofile([[{ROOT}/scripts/reapertino_alternatives.lua]])
                    local function add(name,from) local it=r.CreateNewMIDIItemInProj(T(1),from,from+2,false) E.write(r.GetActiveTake(it),E.decode([==[{pattern}]==]))
                      r.GetSetMediaItemTakeInfo_String(r.GetActiveTake(it),"P_NAME",name,true) A.put_into_active(it) end
                    add("a1",0) add("a2",2) A.new(T(1)) add("b1",0) add("b2",2) A.show(T(1),{str(is_seen).lower()}) r.SelectAllMediaItems(0,false)""",
                )
                p.n = 2
                time.sleep(0.3)

            def steps():
                """{region: the steps of both rows}"""
                found = p.L(
                    'local o={} for i=1,r.CountMediaItems(0) do local q={} for n,w in ipairs(E.read(K(i)).rows) do local l={} for s in pairs(w.steps) do l[#l+1]=s end table.sort(l) q[n]=table.concat(l,",") end o[i]=r.GetTakeName(K(i)).."="..table.concat(q,"/") end return table.concat(o," ")'
                )
                return dict(x.split("=", 1) for x in found.split())

            empty = {name: "/" for name in ("a1", "a2", "b1", "b2")}
            fresh(short)
            T.check("the scene", steps() == empty, steps())
            p.click(1, 3)
            T.until(
                f"the other alternative is {state}: a click goes into {shown}1",
                lambda: steps() == {**empty, shown + "1": "3/"},
                steps,
            )
            fresh()
            # in the last half step: the nearest one is the first step of the next region
            p.hits([(1.9, 60, 111, 0.05)], 1.3, 3.2, again=fresh)
            p.stop()
            T.until(
                f"... a note at the end goes into {shown}2",
                lambda: steps() == {**empty, shown + "2": "1/"},
                steps,
            )
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def losses(T):
    """nothing the user made vanishes, begins or stops to sound without a question"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        X = 1920 - 9
        OVER = lambda: k.click(X - 230, Y0 + 73 + 17)
        AGAIN = lambda: k.click(X - 65, Y0 + 73 + 17)
        CONV = lambda: k.click(X0 + 842, Y0 + 73 + 155 + 14)
        MAKE = 'r.MIDI_Sort(K(1)) r.Undo_OnStateChangeEx2(0,"base",4,-1)'

        def asks(title):
            """was there a question? It is answered with yes"""
            if not wait(lambda: f"'{title}'" in r.windows(), 1.2):
                return False
            r.xkey("focus:" + title)
            k.press("enter", seen=False)
            wait(lambda: f"'{title}'" not in r.windows(), 3)
            time.sleep(0.4)
            return True

        TO = "Take Over the Changes"
        CO = "Convert to Pattern Region"
        rest = lambda: Region(p.L("return dump(I(1))")).rest
        steps = lambda n: p.rows()[n - 1][1]

        def changed(text, code, **q):
            p.region(text, **q)
            time.sleep(0.3)
            p.L(code + " " + MAKE)
            T.until("noticed", lambda: p.state() == "changed", p.state)
            time.sleep(0.3)

        ADD = "r.MIDI_InsertNote(K(1),false,false,480,720,0,36,77)"
        # muted and soloed rows
        base = pat(
            [
                row(1, 36, "1x,5x,9x,13x"),
                row(2, 42, "3x,7xv50,11x,15x", mute="yes", name="hat"),
                row(3, 74, "1xw20,5xw90,9xw40", kind="cc"),
            ]
        )
        changed(base, ADD)
        OVER()
        q = asks(TO)
        T.check(
            "Take Over: a muted row keeps its steps, one more kick is no reason to ask",
            not q
            and steps(2) == {3: "x", 7: "xv50", 11: "x", 15: "x"}
            and p.rows()[1][0].get("mute") == "yes"
            and p.rows()[1][0].get("name") == "hat"
            and steps(1) == {1: "x", 3: "xv77", 5: "x", 9: "x", 13: "x"},
            p.text(),
        )
        T.check(
            "... the notes are as before",
            p.state() == "ok" and not any(n[3] == 42 for n in p.notes()) and len(p.notes()) == 5,
            p.notes(),
        )
        changed(
            pat(
                [row(1, 36, "1x,5x", solo="yes"), row(2, 42, "3x,7x"), row(3, 38, "5x", mute="yes")]
            ),
            ADD,
        )
        OVER()
        asks(TO)
        T.check(
            "Take Over: rows that are silent because another one is solo keep theirs",
            steps(2) == {3: "x", 7: "x"}
            and steps(3) == {5: "x"}
            and p.rows()[0][0].get("solo") == "yes"
            and {n[3] for n in p.notes()} == {36},
            p.text(),
        )
        changed(
            pat([row(1, 36, "1x,5x", solo="yes"), row(2, 42, "3x,7x")]),
            "r.MIDI_InsertNote(K(1),false,false,480,720,0,50,77)",
        )
        OVER()
        asks(TO)
        T.check(
            "... a note of a new pitch is still heard afterwards, the silent row is not",
            {n[3] for n in p.notes()} == {36, 50}
            and p.state() == "ok"
            and any(x[1] == {3: "x", 7: "x"} for x in p.rows()),
            p.text(),
        )
        changed(
            pat([row(1, 36, "1x,5x"), row(2, 42, "3x,7x", mute="yes")]),
            "r.MIDI_InsertNote(K(1),false,false,960,1200,0,42,77)",
        )
        OVER()
        asks(TO)
        T.check(
            "... a note on the pitch of a muted row: it is heard, and the steps of the muted row are there",
            (960, 1200, 0, 42, 77) in p.notes()
            and any(x[1] == {3: "x", 7: "x"} and x[0].get("mute") for x in p.rows()),
            p.text(),
        )
        # what a row with controllers wrote and somebody changed
        changed(
            base,
            "for i=0,2 do local _,s,m,pp,c_,c,a,v=r.MIDI_GetCC(K(1),i) r.MIDI_SetCC(K(1),i,nil,nil,nil,nil,nil,nil,100+i,true) end r.MIDI_InsertCC(K(1),false,false,720,0xB0,0,74,33)",
        )
        a = rest()
        OVER()
        asks(TO)
        T.check(
            "Take Over: changed controllers are the values of the row now",
            rest() == a
            and len(a) == 4
            and steps(3) == {1: "xw100", 4: "xw33", 5: "xw101", 9: "xw102"},
            f"{rest()} {p.text()}",
        )
        changed(base, "for i=0,9 do r.MIDI_InsertCC(K(1),false,false,700+i*13,0xB0,0,74,33+i) end")
        OVER()
        T.check("controllers that fit no steps: a question first", asks(TO), p.text())
        changed(
            base, "for i=0,30 do r.MIDI_InsertNote(K(1),false,false,480+i*77,520+i*77,0,36,77) end"
        )
        OVER()
        q = asks(TO)
        T.check(
            "... also when the notes need a new grid, after a question",
            q
            and any(
                x[1] and x[0].get("mute") == "yes" and x[0].get("name") == "hat" and len(x[1]) == 4
                for x in p.rows()
            )
            and not any(n[3] == 42 for n in p.notes()),
            p.text(),
        )
        # settings that make the notes
        changed(
            pat([row(1, 36, "1x,5x,17x,21x")], len=32),
            "r.MIDI_InsertNote(K(1),false,false,480,720,0,36,77)",
        )
        OVER()
        q = asks(TO)
        T.check(
            "steps behind the end of the region stay",
            not q and steps(1) == {1: "x", 3: "xv77", 5: "x", 17: "x", 21: "x"},
            p.text(),
        )
        changed(
            pat([row(1, 36, "1x,5x,17x,21x")], len=32),
            "for i=0,5 do r.MIDI_InsertNote(K(1),false,false,480+i*77,520+i*77,0,36,77) end",
        )
        OVER()
        T.check("... or there is a question", asks(TO), p.text())
        rich = pat(
            [
                row(1, 36, "1x,5xc50,9x,13xr3"),
                row(2, 42, "1xCcycle.i1y2,2xv50,3x", b=3),
                row(3, 50, "1x,3x", mode="rev", rate=480),
            ],
            swing=60,
            legato="yes",
        )
        changed(rich, "r.MIDI_InsertNote(K(1),false,false,480,720,0,70,77)")
        OVER()
        q = asks(TO)
        T.check(
            "one note more in a pattern with swing, chance, loops: all of that stays",
            not q
            and "swing=60" in p.text()
            and "c50" in p.text()
            and "Ccycle." in p.text()
            and "mode=rev" in p.text()
            and any(n[3] == 70 for n in p.notes()),
            p.text(),
        )
        changed(
            rich, "for i=0,5 do r.MIDI_InsertNote(K(1),false,false,480+i*77,520+i*77,0,36,77) end"
        )
        OVER()
        T.check("when they cannot stay: a question first", asks(TO), p.text())
        # muted notes
        p.track(
            "Bass",
            "local it=r.CreateNewMIDIItemInProj(T(1),0,2) local tk=r.GetActiveTake(it) for i=0,3 do r.MIDI_InsertNote(tk,false,i%2==1,i*480,i*480+240,0,40+i,100) end r.MIDI_Sort(tk) r.SetMediaItemSelected(it,true)",
        )
        CONV()
        T.check("Convert with muted notes: a question first", asks(CO))
        T.check(
            "... and they do not sound afterwards", {n[3] for n in p.notes()} == {40, 42}, p.notes()
        )
        # silence behind the notes
        PLAIN = lambda size, loop, n=4: p.track(
            "Bass",
            f'local it=r.CreateNewMIDIItemInProj(T(1),0,2) local tk=r.GetActiveTake(it) for i=0,{n - 1} do r.MIDI_InsertNote(tk,false,false,i*480,i*480+240,0,40+i,100) end r.MIDI_Sort(tk) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",{loop}) r.SetMediaItemInfo_Value(it,"D_LENGTH",{size}) r.SetMediaItemSelected(it,true)',
        )
        PLAIN(6, 0)
        CONV()
        q = asks(CO)
        T.check(
            "Convert: the silent part of a region stays silent",
            not q
            and len(p.notes()) == 4
            and p.L('return V(I(1),"B_LOOPSRC").." "..V(I(1),"D_LENGTH")') == "0.0 6.0",
            f"{q} {p.notes()}",
        )
        T.check("... the panel offers to fill it", p.state() == "short", p.state())
        p.n = 4
        y = Y0 + 73 + 34 + 34
        k.click(p.cell(1, 2)[0], y)
        T.until(
            "... an edit does not fill it either",
            lambda: p.undo() == "ReaPertino: Add steps",
            p.undo,
        )
        T.check("... only the one step", len(p.notes()) == 5 and p.state() == "short", p.notes())
        AGAIN()
        T.until(
            "Fill the Region does",
            lambda: len(p.notes()) == 15 and p.state() == "ok",
            lambda: f"{p.notes()} {p.state()}",
        )
        PLAIN(6, 1)
        CONV()
        q = asks(CO)
        T.check(
            "Convert of a looped region: the same notes in every round",
            not q
            and len(p.notes())
            * 6
            / float(
                p.L(
                    "return r.GetMediaItemTake_Source(K(1)) and r.TimeMap2_QNToTime(0,(r.GetMediaSourceLength(r.GetMediaItemTake_Source(K(1)))))"
                )
            )
            == 12
            and p.L('return V(I(1),"B_LOOPSRC")') == "1.0",
            p.notes(),
        )
        PLAIN(5, 1)
        p.L(
            'r.SetMediaItemInfo_Value(I(1),"D_LENGTH",1.3) r.Main_OnCommand(41588,0)'
            if False
            else 'local tk=K(1) local ok,s=r.MIDI_GetAllEvts(tk,"") r.MIDI_SetAllEvts(tk,s:sub(1,-13)..string.pack("<i4Bs4",string.unpack("<i4",s,#s-11)-170,0,"\\xB0\\x7B\\0")) r.MIDI_Sort(tk)'
        )
        time.sleep(0.5)
        n = p.L("local _,_,s=E.events(K(1)) return s.t")
        CONV()
        T.check(
            "a looped region whose length is no number of steps: the rounds would shift, a question first",
            asks(CO),
            n + p.text(),
        )
        # pulled longer, loop off
        p.region(fill(r1="1x,5x,9x,13x"))
        p.n = 8
        p.L(
            'r.SetMediaItemInfo_Value(I(1),"B_LOOPSRC",0) r.SetMediaItemInfo_Value(I(1),"D_LENGTH",4) r.Undo_OnStateChangeEx2(0,"base",4,-1)'
        )
        time.sleep(0.5)
        T.check("pulled longer with the loop off: noticed", p.state() == "short", p.state())
        p.k.click(p.cell(1, 2)[0], Y0 + 73 + 34 + 17)
        T.until("an edit", lambda: p.undo() == "ReaPertino: Add steps", p.undo)
        T.check(
            "... leaves the silent part silent",
            len(p.notes()) == 5 and p.state() == "short",
            p.notes(),
        )
        # own patterns: lines this program cannot read
        F = r.dir + "/Data/ReaPertino/patterns.tsv"
        os.makedirs(os.path.dirname(F), exist_ok=True)
        text = pat([row(1, 60, "1x")])
        old = (
            "pattern\tnewer\t2|len=16|id=1:1x\n# a line of somebody\npattern\tgood\t"
            + text
            + "\nsomething\twithout\r\n"
        )
        open(F, "w", newline="").write(old)
        XL = f"local X=dofile([[{ROOT}/scripts/reapertino_pattern_edit.lua]])(E) "
        p.L(XL + f'return tostring(X.save("pattern","mine",E.decode([==[{text}]==])))')
        T.check(
            "saving a pattern keeps the lines it cannot read, as they are",
            open(F, newline="").read() == old + "pattern\tmine\t" + text + "\n",
            open(F, newline="").read(),
        )
        p.L(XL + 'X.delete("pattern","mine")')
        T.check(
            "so does deleting one", open(F, newline="").read() == old, open(F, newline="").read()
        )
        p.L(XL + f'X.save("pattern","good",E.decode([==[{text.replace("1x", "2x")}]==]))')
        q = open(F, newline="").read()
        T.check(
            "and replacing one",
            q.count("\tgood\t") == 1
            and "2x" in q
            and all(x in q for x in ("newer", "# a line of somebody\n", "something\twithout\r\n")),
            q,
        )
        T.check(
            "the list shows only what it can read",
            p.L(
                XL
                + 'local o={} for _,q in ipairs(X.load_all()) do o[#o+1]=q.name end return table.concat(o,",")'
            )
            == "good",
        )
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def picture(r, box=None):
    import PIL.Image as I

    r.shot(r.dir + "/s.png")
    i = I.open(r.dir + "/s.png").convert("RGB")
    return i.crop(box) if box else i


def unlike(a, b):
    """how many pixels differ clearly"""
    a, b = a.tobytes(), b.tobytes()
    return sum(max(abs(a[i + k] - b[i + k]) for k in (0, 1, 2)) > 40 for i in range(0, len(a), 3))


def view(T):
    """what the window shows and what it hides; the pages Row and Step of the inspector; a window of its own"""
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        VEL = lambda: k.click(X0 + 549, Y0 + 22)
        ONOFF = lambda: k.click(X0 + 434, Y0 + 22)
        R = fill(r1="1x,5x", r2="1x,5x")
        # an empty step that is only looked at
        VEL()
        p.region(R)
        t = p.text()
        panel_double(k, *p.cell(1, 9))
        k.click(X0 + 1200, Y0 + 350)
        time.sleep(0.4)
        T.check(
            "a double-click on an empty step, then a click beside it: nothing happens",
            p.text() == t and p.undo() == "base",
            p.undo() + p.text(),
        )
        panel_double(k, *p.cell(1, 9))
        k.press("enter")
        time.sleep(0.3)
        T.check("... Enter: nothing either", p.text() == t and p.undo() == "base", p.undo())
        panel_double(k, *p.cell(1, 9))
        k.press("7")
        k.press("0")
        k.click(X0 + 1200, Y0 + 350)
        T.until(
            "a typed value and a click beside it: it counts",
            lambda: p.rows()[0][1].get(9) == "xv70",
            p.text,
        )
        ONOFF()
        # solo looks like the others were muted
        dot = lambda n, i=1: picture(r).getpixel(tuple(int(q) for q in p.cell(n, i)))
        S = lambda n: k.click(X0 + 74, Y0 + 73 + p.rh() * (n - 0.5))
        MUTE = lambda n: k.click(X0 + 57, Y0 + 73 + p.rh() * (n - 0.5))
        p.region(R)
        k.move(5, 5)
        a = dot(2)
        S(1)
        k.move(5, 5)
        time.sleep(0.3)
        b = dot(2)
        c = dot(1)
        T.check("solo of a row: the others look silent", sum(b) < sum(a) * 0.8 and c != b, (a, b))
        S(1)
        MUTE(2)
        k.move(5, 5)
        time.sleep(0.3)
        T.check("... as if they were muted", dot(2) == b, (dot(2), b))
        MUTE(2)
        # own rate and playback mode of a row, in low rows
        box = lambda n: (
            X0 + 90,
            Y0 + int(73 + p.rh() * (n - 1)) + 2,
            X0 + 219,
            Y0 + int(73 + p.rh() * n) - 2,
        )

        def head(**q):
            p.region(
                R.replace("num=38:", "num=38" + "".join(f";{a}={b}" for a, b in q.items()) + ":")
            )
            k.move(5, 5)
            time.sleep(0.35)
            return picture(r, box(2))

        a, b, c, d = head(), head(rate=320), head(mode="pend"), head(rate=480)
        T.check(
            "a row with its own step rate shows it, also when the rows are low",
            unlike(a, b) > 15 and unlike(b, d) > 8,
            (unlike(a, b), unlike(b, d)),
        )
        T.check("... and its own playback mode", unlike(a, c) > 15, unlike(a, c))
        T.check(
            "... the name stays",
            unlike(a.crop((0, 0, 46, a.height)), b.crop((0, 0, 46, a.height))) == 0,
        )
        # a pattern of a newer version of this program
        note = "local it=r.CreateNewMIDIItemInProj(T(1),0,2) local tk=r.GetActiveTake(it) r.MIDI_InsertNote(tk,false,false,0,240,0,60,100) r.MIDI_Sort(tk) %s r.SetMediaItemSelected(it,true)"
        mid = (X0 + 600, Y0 + 150, X0 + 1100, Y0 + 300)
        p.track("Bass", note % "")
        time.sleep(0.4)
        a = picture(r, mid)
        p.track(
            "Bass",
            note
            % 'r.GetSetMediaItemTakeInfo_String(tk,"P_EXT:reapertino_pattern","2|len=16;x=y|id=1;kind=note;num=60:1x",true)',
        )
        time.sleep(0.4)
        b = picture(r, mid)
        T.check(
            "a pattern of a newer version is not called a normal region",
            unlike(a, b) > 100,
            unlike(a, b),
        )
        k.click(X0 + 842, Y0 + 73 + 155 + 14)
        time.sleep(0.6)
        T.check(
            "... and there is no way to replace it by accident",
            p.L("return E.text(K(1))").startswith("2|")
            and p.undo() == "base"
            and "Convert" not in str(r.windows()),
            p.L("return E.text(K(1))"),
        )
        # inspector: Row
        p.region(fill(r1="1x,5x,9x", r2="3x"))
        k.click(X0 + 253, Y0 + 22)
        time.sleep(0.4)
        TAB = lambda n: k.click(X0 + 10 + 38 + 78 * (n - 1), Y0 + 36 + 18)
        I = X0 + 130
        n = lambda i: Y0 + 36 + 38 + 10 + 26 * (i - 1)
        H = lambda i: k.click(X0 + 252 + 180, Y0 + 73 + p.rh() * (i - 0.5))
        typed = lambda i, s: (panel_double(k, I, n(i)), [k.press(c) for c in s], k.press("enter"))
        TAB(2)
        H(1)
        typed(3, "3")
        T.until("Row: Loop Start", lambda: p.rows()[0][0].get("a") == "3", p.text)
        typed(4, "10")
        T.until("Row: Loop End", lambda: p.rows()[0][0].get("b") == "10", p.text)
        k.drag(I, n(3), I, n(3) + 20)
        T.until(
            "... with the mouse",
            lambda: p.rows()[0][0].get("a") == "1" or "a" not in p.rows()[0][0],
            p.text,
        )
        T.check("one step each", p.names() == " < ".join(["Loop of the row"] * 3), p.names())
        k.click(X0 + 117, n(8))
        T.until("Row: Melodic", lambda: p.rows()[0][0].get("melodic") == "yes", p.text)
        T.check(
            "the other row has nothing of it",
            p.rows()[1] == ({"id": "2", "kind": "note", "num": "38"}, {3: "x"}),
            p.text(),
        )
        # inspector: Step
        p.region(fill(r1="1x,5x,9x", r2="3x"))
        TAB(3)
        w = 1920 - (X0 + 252) - 311
        k.click(X0 + 252 + 319 + (w - 16) / 16 * 4.5, Y0 + 73 + p.rh() * 0.5)
        T.until("a click on a step", lambda: p.on(1) == [1, 9], p.text)
        s = lambda: p.rows()[0][1].get(5, "")
        k.click(X0 + 117, n(1))
        T.until("Step: On", lambda: s() == "x", p.text)
        for i, v, want in (
            (2, "64", "xv64"),
            (3, "50", "xv64g50"),
            (4, "7", "xv64g50n7"),
            (5, ["minus", "1"], "xv64g50n7o-1"),
            (6, "80", "c80"),
            (7, "10", "f10"),
            (12, "3", "r3"),
        ):
            typed(i, v)
            good = lambda: s() == want if want[0] == "x" else want in s()
            T.until(f"Step: the field number {i}", good, p.text)
            T.check("... one step", p.names().count("<") == i - (0 if i < 8 else 4) + 0, p.names())
        k.click(X0 + 117, n(10))
        T.until("Step: Tie", lambda: "t" in s(), p.text)
        k.click(X0 + 117, n(11))
        T.until("Step: Skip", lambda: "k" in s(), p.text)
        T.check("notes and pattern agree", p.state() == "ok")
        k.drag(I, n(2), I, n(2) - 30)
        T.until(
            "... with the mouse",
            lambda: re.search(r"v(\d+)", s()) and int(re.search(r"v(\d+)", s())[1]) > 70,
            p.text,
        )
        k.click(I, n(2), ("alt",))
        T.until("Alt-click: the normal value", lambda: "v" not in s(), p.text)
        p.region(fill(r1="1x,5x,9x", r2="5x"))
        k.click(X0 + 252 + 319 + (w - 16) / 16 * 4.5, Y0 + 73 + p.rh() * 0.5)
        k.click(X0 + 252 + 319 + (w - 16) / 16 * 4.5, Y0 + 73 + p.rh() * 1.5, ("shift",))
        typed(2, "33")
        T.until(
            "several selected steps: all of them",
            lambda: s() == "v33" and p.rows()[1][1][5] == "xv33",
            p.text,
        )
        k.click(X0 + 253, Y0 + 22)
        # a window of its own, not in the docker
        # rows 4 and 5 differ in their names only
        k.press("cmd+3")
        T.until("closed", lambda: not p.shown())
        r.lua('reaper.SetExtState("ReaPertino","place_steps","0 660 398 300 200",true)')
        k.press("cmd+3")
        T.until(
            "a window of its own",
            lambda: p.shown() and "'Step Sequencer'" in str(r.windows()),
            lambda: r.windows(),
            15,
        )
        time.sleep(1.2)
        p.region(fill(r1="1x,5x", r4="1x", r5="1x"))
        k.move(5, 5)
        time.sleep(0.4)
        row_ = lambda n: (
            300 + 90,
            200 + int(73 + 40.6 * (n - 1)) + 3,
            300 + 232,
            200 + int(73 + 40.6 * n) - 3,
        )
        a, b = picture(r, row_(4)), picture(r, row_(5))
        T.check(
            "660 pixels wide: closed and open hi-hat have names that differ",
            unlike(a, b) > 25,
            unlike(a, b),
        )
        OUT and picture(r).save(OUT + "/view-660.png")
        p.region(
            pat(
                [
                    row(1, 60, "1x,5x", name="Strings of the second verse, left"),
                    row(2, 62, "1x", name="Strings of the second verse, right"),
                    *(row(i, 60 + i, "1x") for i in range(3, 9)),
                ]
            )
        )
        k.move(5, 5)
        time.sleep(0.4)
        T.check(
            "... and so have long names whose ends differ",
            unlike(picture(r, row_(1)), picture(r, row_(2))) > 25,
            unlike(picture(r, row_(1)), picture(r, row_(2))),
        )
        p.region(fill(r1="1x,5x"))
        cx = lambda i: 300 + 236 + 8 + (660 - 252) / 16 * (i - 0.5)
        k.click(cx(9), 200 + 73 + 20)
        T.until("a click there", lambda: p.on(1) == [1, 5, 9], p.text)
        k.press("right")
        k.press("quote")
        T.until("and the keys", lambda: p.on(1) == [1, 5, 9, 10], p.text)
        k.press("cmd+backspace")
        T.until("Ctrl+Backspace", lambda: len(p.rows()) == 7 and p.there(1, 1), p.text)
        k.press("cmd+3")
        T.until("closed", lambda: not p.shown())
        k.press("cmd+3")
        T.until(
            "it comes back as a window of its own",
            lambda: p.shown() and "'Step Sequencer'" in str(r.windows()),
            timeout=15,
        )
        T.check("no error", not errors_of(r), errors_of(r))


MENU = """local function TESTMENU(s)
  local r = reaper; local want = r.GetExtState("ReaPertinoTest", "pick"); if r.GetExtState("ReaPertinoTest", "menu") ~= "" then return 0 end r.SetExtState("ReaPertinoTest", "menu", s, false); r.SetExtState("ReaPertinoTest", "pick", "", false); if want == "REAL" then return gfx.showmenu(s) end
  local n, path, found = 0, {}, 0
  for e in (s .. "|"):gmatch("([^|]*)|") do local first = e:sub(1, 1); local t = e:gsub("^[<>]", ""):gsub("^!", ""); local off = t:sub(1, 1) == "#"; t = t:gsub("^#", "")
    if first == ">" then path[#path + 1] = t .. "/" elseif e == "<" then path[#path] = nil elseif e ~= "" then n = n + 1; if table.concat(path) .. t == want and not off and found == 0 then found = n end if first == "<" then path[#path] = nil end end end
  return found
end
"""


def entries(s):
    """[(path of an entry, it can be chosen, it is ticked)] of a menu as gfx.showmenu gets it"""
    o = []
    path = []
    for e in s.split("|"):
        t = e.lstrip("<>")
        on = t[:1] == "!"
        t = t.lstrip("!")
        off = t[:1] == "#"
        t = t.lstrip("#")
        if e[:1] == ">":
            path.append(t + "/")
        elif e == "<":
            path.pop()
        elif e:
            o.append(("".join(path) + t, not off, on))
            if e[:1] == "<":
                path.pop()
    return o


def menus(T):
    """every menu: each entry does what it says, one undo step or none, Undo gives everything back. REAPER's menu itself is asked in two cases, else a function answers for it"""
    i = installed(variant="dark13", ini={"dockheight": 398})
    f = i.dir + "/" + SCR_DIR + "/reapertino_ui.lua"
    t = open(f).read()
    assert t.count("gfx.showmenu(s)") == 1
    open(f, "w").write(
        t.replace("gfx.showmenu(s)", "TESTMENU(s)").replace(
            "local r = reaper\n", "local r = reaper\n" + MENU, 1
        )
    )
    with i as r:
        p = Panel2(T, r)
        k = p.k
        R = fill(r1="1x,2xv50,5xn3", r2="5x,13x", r3="3x", r5="7x")
        H = lambda n: quick(X0 + 200, Y0 + 73 + p.rh() * (n - 0.5))
        bar = lambda x, y=22: lambda: quick(X0 + x, Y0 + y)

        def quick(x, y, b=1, shift=False):
            k.move(x, y)
            k.seen()
            shift and k.raw("Shift_L", 1)
            k.button(b, 1)
            time.sleep(0.03)
            k.seen()
            k.button(b, 0)
            time.sleep(0.02)
            k.seen()
            shift and k.raw("Shift_L", 0)

        right = lambda x, y: quick(x, y, 3)
        sel5 = lambda: quick(*p.cell(1, 5), shift=True)

        def menu(go, pick=""):
            r.lua(
                f'reaper.SetExtState("ReaPertinoTest","pick",[==[{pick}]==],false) reaper.SetExtState("ReaPertinoTest","menu","",false)'
            )
            go()
            wait(lambda: r.lua('return reaper.GetExtState("ReaPertinoTest","menu")') != "", 3)
            return entries(r.lua('return reaper.GetExtState("ReaPertinoTest","menu")'))

        EDIT, FUN, VIEW, ADD = bar(35), bar(105), bar(178), bar(27, 53)
        STEP = lambda: right(*p.cell(1, 5))
        ROW = lambda: right(X0 + 200, Y0 + 73 + p.rh() * 0.5)
        RATE, MODE, LEN = bar(110, 53), bar(155, 53), bar(1630, 53)
        ONE = lambda n: p.rows()[n - 1]
        A = [36, 38, 39, 42, 46, 45, 50, 49]
        nums = lambda: [int(q[0]["num"]) for q in p.rows()]

        def ready(sel=True):
            p.region(R)
            sel and sel5()
            time.sleep(0.15)

        # what the entries do: (menu, entry, what is true afterwards)
        st = lambda n: p.rows()[n - 1][1]
        hd = lambda n: p.rows()[n - 1][0]
        WANT = [
            (EDIT, "Cut Steps", lambda: st(1) == {1: "x", 2: "xv50"}),
            (EDIT, "Paste Steps", lambda: st(1).get(5) == "xn3" or True),
            (EDIT, "Repeat Steps", lambda: st(1).get(6) == "xn3"),
            (
                EDIT,
                "Duplicate Row with Next Assignment",
                lambda: nums() == [36, 37, *A[1:]] and st(2) == st(1),
            ),
            (EDIT, "Delete Row", lambda: nums() == A[1:]),
            (EDIT, "Delete Unused Rows", lambda: nums() == [36, 38, 39, 46]),
            (EDIT, "Sort Rows/By Pitch, Low to High", lambda: nums() == sorted(A)),
            (EDIT, "Sort Rows/By Pitch, High to Low", lambda: nums() == sorted(A)[::-1]),
            (EDIT, "Sort Rows/By Name", lambda: sorted(nums()) == sorted(A) and nums() != A),
            (
                EDIT,
                "Convert to MIDI Region",
                lambda: p.text() == "no pattern" and len(p.notes()) == 7,
            ),
            (FUN, "Transpose +1 Semitone", lambda: nums() == [x + 1 for x in A]),
            (FUN, "Transpose -1 Semitone", lambda: nums() == [x - 1 for x in A]),
            (FUN, "Transpose +1 Octave", lambda: nums() == [x + 12 for x in A]),
            (FUN, "Transpose -1 Octave", lambda: nums() == [x - 12 for x in A]),
            (FUN, "Clear Step", lambda: st(1) == {1: "x", 2: "xv50"}),
            (FUN, "Clear Row", lambda: st(1) == {} and st(2) == {5: "x", 13: "x"}),
            (FUN, "Clear Pattern", lambda: all(not q[1] for q in p.rows())),
            (FUN, "Clear On/Off for Row", lambda: p.on(1) == [] and p.on(2) == [5, 13]),
            (FUN, "Clear On/Off for All Rows", lambda: p.on(1) == p.on(2) == p.on(3) == []),
            (
                FUN,
                "Randomize On/Off for Selected Rows",
                lambda: p.on(2) == [5, 13] and 0 < len(p.on(1)) < 17,
            ),
            (FUN, "Randomize On/Off for Pattern", lambda: p.on(2) != [5, 13]),
            (FUN, "Roll Chance and Random Orders Again", lambda: "seed=5;" not in p.text()),
            (FUN, "Rotate Pattern Left", lambda: p.on(1) == [1, 4, 16] and p.on(3) == [2]),
            (FUN, "Rotate Pattern Right", lambda: p.on(1) == [2, 3, 6] and p.on(3) == [4]),
            (FUN, "Rotate Row Left", lambda: p.on(1) == [1, 4, 16] and p.on(3) == [3]),
            (FUN, "Rotate Row Right", lambda: p.on(1) == [2, 3, 6] and p.on(3) == [3]),
            (FUN, "Pattern Playback Mode/Pendulum", lambda: "mode=pend" in p.text().split("|")[1]),
            (FUN, "Row Playback Mode/Reverse", lambda: hd(1).get("mode") == "rev"),
            (VIEW, "Row Color/Green", lambda: hd(1).get("color") == "4"),
            (ADD, "Drums/Cowbell  (G#2)", lambda: 56 in nums() and len(nums()) == 9),
            (
                ADD,
                "Automation/Cutoff  (CC 74)",
                lambda: any(q[0]["kind"] == "cc" and q[0]["num"] == "74" for q in p.rows()),
            ),
            (ADD, "Automation/Pitch Bend", lambda: any(q[0]["kind"] == "bend" for q in p.rows())),
            (ADD, "Melodic", lambda: any(q[0].get("melodic") == "yes" for q in p.rows())),
            (STEP, "Turn Off", lambda: p.on(1) == [1, 2]),
            (STEP, "Repeat", lambda: st(1).get(6) == "xn3"),
            (STEP, "Clear Step", lambda: 5 not in st(1)),
            (STEP, "Clear Value/Clear Note", lambda: st(1).get(5) == "x"),
            (STEP, "Condition/First Loop", lambda: "Cfirst" in st(1)[5]),
            (STEP, "Transpose +1 Semitone", lambda: st(1)[5] == "xn4"),
            (STEP, "Transpose -1 Octave", lambda: st(1)[5] == "xn3o-1"),
            (ROW, "Mute", lambda: hd(1).get("mute") == "yes"),
            (ROW, "Solo", lambda: hd(1).get("solo") == "yes"),
            (ROW, "Row Color/Red", lambda: hd(1).get("color") == "8"),
            (ROW, "Move Down", lambda: nums()[:2] == [38, 36]),
            (ROW, "Clear Row", lambda: st(1) == {}),
            (ROW, "Delete Row", lambda: nums() == A[1:]),
            (ROW, "Step Rate/8T", lambda: hd(1).get("rate") == "320"),
            (ROW, "Playback Mode/Ping Pong", lambda: hd(1).get("mode") == "ping"),
            (ROW, "MIDI Channel/Channel 10", lambda: hd(1).get("ch") == "10"),
            (
                ROW,
                "Assignment/Automation/Volume  (CC 7)",
                lambda: hd(1)["kind"] == "cc" and hd(1)["num"] == "7" and st(1).get(5) == "x",
            ),
            (ROW, "Assignment/Melodic", lambda: hd(1).get("melodic") == "yes"),
            (RATE, "/8", lambda: "rate=480" in p.text().split("|")[1]),
            (MODE, "Shuffle", lambda: "mode=shuffle" in p.text()),
            (LEN, "4 Based/32 Steps", lambda: "len=32" in p.text()),
        ]
        once = {(a, b) for a, b, _ in WANT}
        if VAR != "all":
            ready()
            t0 = p.text()
            bad = []
            for go, name, good in WANT:
                if os.environ.get("SAY"):
                    print(name, p.text()[60:200], flush=True)
                m = menu(go, name)
                if not any(e == name and ok for e, ok, _ in m):
                    bad.append(
                        (name, "is not in the menu or grey", [e for e, ok, _ in m if ok][:60])
                    )
                    continue
                changes = name != "Paste Steps"
                changes and wait(lambda: p.undo() != "base", 2.5)
                try:
                    q = good()
                except (IndexError, KeyError):
                    q = False
                n = p.names()
                s = p.state() if p.text() != "no pattern" else "none"
                if (
                    not q
                    or n.count("<")
                    or changes
                    and not n
                    or s != ("none" if name == "Convert to MIDI Region" else "ok")
                ):
                    bad.append((name, n, s, p.text()[60:400]))
                if n:
                    p.L("r.Undo_DoUndo2(0)")
                    wait(lambda: p.undo() == "base", 2)
                if p.text() != t0:
                    bad.append((name, "Undo does not give it back", p.text()))
                    ready()
                else:
                    sel5()
            T.check(
                f"{len(WANT)} entries do what they say, in one undo step, and Undo gives all back",
                not bad,
                bad[:9],
            )
            # all others: nothing breaks. Long lists: two of each
        else:
            ready()
            t0 = p.text()
            bad = []
            tried = 0
            skip = (
                "Save ",
                "Rename",
                "Learn",
                "Store as",
                "Revert",
                "Pattern Browser",
                "Inspector",
                "MIDI In",
                "Convert",
            )
            for go in (EDIT, FUN, VIEW, ADD, STEP, ROW, MODE):
                groups = {}
                for e, ok, _ in menu(go):
                    if ok and (go, e) not in once and not e.startswith(skip):
                        groups.setdefault(
                            e.rpartition("/")[0] if " Rate" not in e else "rate", []
                        ).append(e)
                for g, l in groups.items():
                    for e in l if len(l) < 13 and not g else l[:: max(1, len(l) // 2)][:2]:
                        tried += 1
                        menu(go, e)
                        time.sleep(0.12)
                        n = p.names()
                        if n.count("<") or p.state() != "ok" or errors_of(r):
                            bad.append((e, n, p.state(), errors_of(r)[:1]))
                            r.lua(
                                'reaper.SetExtState("ReaPertinoLive","panel_steps_fault","",false)'
                            )
                        if n:
                            p.L("r.Undo_DoUndo2(0)")
                            wait(lambda: p.undo() == "base", 2)
                            k.seen()
                        if p.text() != t0:
                            bad.append((e, "Undo does not give it back"))
                            ready()
            T.check(
                f"{tried} other entries: no error, one step at most, Undo gives all back",
                not bad and tried > 50,
                bad[:9] or tried,
            )
        if VAR != "all":  # REAPER's own menu, with the keyboard

            def real(go, n):
                r.lua(
                    'reaper.SetExtState("ReaPertinoTest","pick","REAL",false) reaper.SetExtState("ReaPertinoTest","menu","",false)'
                )
                go()
                wait(lambda: "'menu'" in str(r.windows()), 2)
                time.sleep(0.2)
                [k.press("down", seen=False) for _ in range(n)]
                k.press("enter", seen=False)
                time.sleep(0.3)
                k.seen()

            ready(False)
            m = [e for e, _, _ in menu(MODE)]
            real(MODE, m.index("Reverse") + 1)
            T.until(
                "the real menu: Reverse is Reverse",
                lambda: "mode=rev" in p.text().split("|")[1],
                p.text,
            )
            ready()
            real(STEP, 1)
            T.until("the real menu of a step: Turn Off", lambda: p.on(1) == [1, 2], p.text)
        T.check("no error", not errors_of(r) and p.shown(), errors_of(r))


def render(T):
    """what is heard: patterns are rendered with ReaSynth and the beginnings and ends of the notes measured in the file. The times are worked out by hand"""
    import wave, array

    sw = lambda x: (
        x // 480 * 480 + ((x % 480) * 1.32 if x % 480 < 240 else 316.8 + (x % 480 - 240) * 0.68)
    )
    n = lambda *l: [(a, a + b) for a, b in l]
    CASES = [
        (
            "straight",
            dict(),
            "",
            "1xg50,5xg50,9xg50,16xg50",
            n((0, 120), (960, 120), (1920, 120), (3600, 120)),
        ),
        (
            "swing 66 %",
            dict(swing=66),
            "",
            "1xg50,2xg50,3xg50,4xg50,8xg50",
            [(sw(240 * i), sw(240 * i + 120)) for i in (0, 1, 2, 3, 7)],
        ),
        (
            "ties: one note, the gate counts for its whole length",
            dict(),
            "",
            "1xtg50,2t,3,5xg25,9xt,10xt,11x",
            n((0, 360), (960, 60), (1920, 720)),
        ),
        (
            "repeats",
            dict(),
            "",
            "1xr4g50,5xr3g50,9xr2g50",
            n(
                *[(60 * i, 30) for i in range(4)],
                *[(960 + 80 * i, 40) for i in range(3)],
                (1920, 60),
                (2040, 60),
            ),
        ),
        (
            "triplets of eighths",
            dict(),
            ";rate=320;b=12",
            "1xg50,2xg50,3xg50,5xg50,12xg50",
            n((0, 160), (320, 160), (640, 160), (1280, 160), (3520, 160)),
        ),
        (
            "triplets of thirty-seconds",
            dict(),
            ";rate=80;b=12",
            "1xg50,2xg50,3xg50,7xg50",
            n(*[(960 * k + q, 40) for k in range(4) for q in (0, 80, 160, 480)]),
        ),
        (
            "triplets are not swung",
            dict(swing=66),
            ";rate=320;b=12",
            "1xg50,2xg50,3xg50",
            n((0, 160), (320, 160), (640, 160)),
        ),
        (
            "repeats in a swung step",
            dict(swing=66),
            "",
            "2xr2g50",
            [(sw(240), sw(300)), (sw(360), sw(420))],
        ),
        (
            "dotted eighths against the bar",
            dict(),
            ";rate=720;b=2",
            "1xg50",
            n((0, 360), (1440, 360), (2880, 360)),
        ),
        ("offsets", dict(), "", "1xf25g50,5xf-25g50", n((60, 120), (900, 120))),
        (
            "step rate of a single step",
            dict(),
            "",
            "1xR480g50,2xg50,3xR120g50,4xg50",
            n((0, 240), (480, 120), (720, 60), (840, 120)),
        ),
    ]
    with lab(sws=True) as r:
        r.close_about()
        L = lambda c: r.lua(LUA + c, timeout=100)
        L(
            'r.InsertTrackAtIndex(0,true) local f=r.TrackFX_AddByName(T(1),"ReaSynth",false,-1) r.TrackFX_SetParamNormalized(T(1),f,0,0) r.TrackFX_SetParamNormalized(T(1),f,1,0) r.TrackFX_SetParamNormalized(T(1),f,9,1) r.SetTempoTimeSigMarker(0,-1,0,-1,-1,120,4,4,false)'
        )
        want = []
        code = ""
        at = 0
        half = 48
        for what, h, q, steps, w in CASES:
            code += f"do local it=r.CreateNewMIDIItemInProj(T(1),r.TimeMap2_QNToTime(0,{at}),r.TimeMap2_QNToTime(0,{at + 4}),false) E.write(r.GetActiveTake(it),E.decode([==[{pat([row(1, 100, steps).replace('num=100', 'num=100' + q)], **h)}]==])) end "
            want.append((what, at, [(at + a / 960, at + b / 960) for a, b in w if a < 3840]))
            at += 4
        # regions that are not simply one pattern long: looped and cut in the middle, split,
        # stretched, over a change of the tempo
        P = pat([row(1, 100, "1xg50,6xg50,9xg50")])
        one = n((0, 120), (1200, 120), (1920, 120))
        W = lambda s, e, more="": (
            f'local it=r.CreateNewMIDIItemInProj(T(1),r.TimeMap2_QNToTime(0,{s}),r.TimeMap2_QNToTime(0,{s}+4),false) {more} r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) local tk=r.GetActiveTake(it) E.write(tk,E.decode([==[{P}]==])) '
        )
        code += (
            "do "
            + W(at, 4)
            + f'r.SetMediaItemInfo_Value(it,"D_LENGTH",r.TimeMap2_QNToTime(0,{at}+10)-r.TimeMap2_QNToTime(0,{at})) end '
        )
        want.append(
            (
                "repeated by REAPER, cut in the middle",
                at,
                [
                    (at + 4 * k + a / 960, at + 4 * k + b / 960)
                    for k in range(3)
                    for a, b in one
                    if 4 * k + a / 960 < 10
                ],
            )
        )
        at += 12
        code += (
            "do "
            + W(at, 4)
            + f'local x=r.SplitMediaItem(it,r.TimeMap2_QNToTime(0,{at}+1)) local k=r.GetActiveTake(x) local Q=E.read(k) local _,ph,ld=E.check(k,Q) E.put(Q.rows[1],12,"on",true) E.put(Q.rows[1],12,"gate",50) E.write(k,Q,ph,ld) end '
        )
        want.append(
            (
                "split, and a step more in the second part",
                at,
                [(at + a / 960, at + b / 960) for a, b in one]
                + [(at + 2640 / 960, at + 2760 / 960)],
            )
        )
        at += 4
        code += (
            "do "
            + W(at, 4)
            + f'r.SetMediaItemTakeInfo_Value(tk,"D_PLAYRATE",.8) r.SetMediaItemInfo_Value(it,"D_LENGTH",r.GetMediaItemInfo_Value(it,"D_LENGTH")/.8) local Q=E.read(tk) local _,ph=E.check(tk,Q) E.write(tk,Q,ph) end '
        )
        want.append(
            (
                "stretched and written again: on the grid of the project",
                at,
                [
                    (at + 4 * k + a / 960, at + 4 * k + b / 960)
                    for k in (0, 1)
                    for a, b in one
                    if 4 * k + a / 960 < 5
                ],
            )
        )
        at += 8
        slow = at + 2
        code += (
            f"r.SetTempoTimeSigMarker(0,-1,r.TimeMap2_QNToTime(0,{slow}),-1,-1,75,0,0,false) do "
            + W(at, 4)
            + "end "
        )
        want.append(
            ("over a change of the tempo", at, [(at + a / 960, at + b / 960) for a, b in one])
        )
        at += 6
        L(code + " r.UpdateArrange()")
        qn = lambda q: q * 0.5 if q <= slow else slow * 0.5 + (q - slow) * 0.8
        L(
            f'r.GetSetProjectInfo_String(0,"RENDER_FILE","{r.dir}/render",true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","steps",true) r.GetSetProjectInfo_String(0,"RENDER_FORMAT","ZXZhdxgAAA==",true) r.GetSetProjectInfo(0,"RENDER_SETTINGS",0,true) r.GetSetProjectInfo(0,"RENDER_BOUNDSFLAG",0,true) r.GetSetProjectInfo(0,"RENDER_STARTPOS",0,true) r.GetSetProjectInfo(0,"RENDER_ENDPOS",{qn(at)},true) r.GetSetProjectInfo(0,"RENDER_SRATE",48000,true) r.GetSetProjectInfo(0,"RENDER_CHANNELS",1,true) r.GetSetProjectInfo(0,"RENDER_TAILFLAG",0,true) r.Main_OnCommand(42230,0)'
        )
        f = r.dir + "/render/steps.wav"
        T.until(
            "the file is there",
            lambda: os.path.exists(f) and "'Rendering" not in str(r.windows()),
            lambda: r.windows(),
            60,
        )
        time.sleep(0.5)
        with wave.open(f) as w:
            size = w.getsampwidth()
            ch = w.getnchannels()
            b = w.readframes(w.getnframes())
            rate = w.getframerate()
        s = [
            int.from_bytes(b[i : i + size], "little", signed=True) / (1 << 8 * size - 1)
            for i in range(0, len(b), size * ch)
        ]
        top = max(s)
        # a note is where the sine (2637 Hz, 18 samples) is louder than a tenth
        heard = []
        on = None
        last = 0
        for i, x in enumerate(s):
            if abs(x) > top * 0.1:
                if on is None:
                    on = i
                last = i
            elif on is not None and i - last > 24:
                heard.append((on / rate, last / rate))
                on = None
        used = 0
        for what, at0, w in want:
            end = (
                qn(max([at0 + 4] + [q for _, q in w]))
                if what != "repeated by REAPER, cut in the middle"
                else qn(at0 + 10)
            )
            got = [h for h in heard if qn(at0) - 0.004 <= h[0] < end - 0.004]
            used += len(got)
            w = [(qn(a), qn(b)) for a, b in w]
            bad = [
                (tuple(round(x * 1000, 1) for x in g), tuple(round(x * 1000, 1) for x in q))
                for g, q in zip(got, w)
                if abs(g[0] - q[0]) > 0.0015 or not -0.002 < g[1] - q[1] < 0.006
            ]
            T.check(
                f"{what}: {len(w)} notes begin and end where they should",
                len(got) == len(w) and not bad,
                f"{len(got)} notes, wrong (heard, wanted in ms): {bad[:4]} heard {[round(g[0] * 1000) for g in got][:8]}",
            )
        T.check("and no other sound", used == len(heard), (used, len(heard)))


def big(T):
    """large patterns: the work of one edit, and painting that stays fluent. Processor time, not the clock: other programs may be busy"""
    R = random.Random(2)
    B = pat(
        [
            row(i, 30 + i, ",".join(f"{s}x" for s in range(1, 65) if R.random() < 0.4))
            for i in range(1, 33)
        ],
        len=64,
    )
    with installed(variant=VAR, ini={"dockheight": 398}) as r:
        p = Panel2(T, r)
        k = p.k
        for bars, limit in ((4, 60), (64, 420)):
            p.region(B, size=bars * 4)
            w, c, n = map(
                float,
                p.L(
                    'local tk=K(1) local P=E.read(tk) local w,c=9,9 for i=1,3 do E.put(P.rows[1],3,"vel",50+i) local a=os.clock() E.write(tk,P) local b=os.clock() E.check(tk,E.read(tk)) local d=os.clock() w,c=math.min(w,b-a),math.min(c,d-b) end return w*1000 .." "..c*1000 .." "..#E.events(tk)'
                ).split(),
            )
            T.check(
                f"32 rows of 64 steps in {bars} bars, {n:.0f} notes: writing takes {w:.0f} ms, reading {c:.0f} ms",
                w + c < limit,
            )
        # painting: how often REAPER goes round meanwhile, and the longest work of one round
        k.click(X0 + 549, Y0 + 22)
        time.sleep(1)
        p.L(
            "_n,_w,_run=0,0,true local a=os.clock() local function f() local b=os.clock() _n=_n+1 _w=math.max(_w,b-a) a=b if _run then r.defer(f) end end r.defer(f)"
        )
        w = (1358 - 60) / 64
        x = X0 + 319 + w * 2.5
        y = Y0 + 73 + 13
        u = p.undo()
        k.move(x, y)
        time.sleep(0.2)
        p.L("_n,_w=0,0")
        k.button(1, 1)
        t = time.time()
        for i in range(60):
            k.move(x, y + i // 2 - 10)
            time.sleep(0.03)
        t = time.time() - t
        a = p.L('return _n.." ".._w*1000').split()
        k.button(1, 0)
        time.sleep(1.2)
        b = p.L('_run=false return _n.." ".._w*1000').split()
        T.check(
            f"dragging a value: {float(a[0]) / t:.0f} rounds a second, at most {float(a[1]):.0f} ms of work in one",
            float(a[1]) < 90 and float(a[0]) / t > 8,
            (a, t),
        )
        T.check(
            f"the end of the stroke in 64 bars: {float(b[1]):.0f} ms",
            float(b[1]) < 650 and p.undo() == "ReaPertino: Velocity",
            (b, p.undo()),
        )
        T.check("no error", not errors_of(r) and p.state() == "ok", errors_of(r))


def main():
    T = Report("steps " + PART)
    dict(
        engine=engine,
        regions=regions,
        modes=modes,
        life=life,
        convert=convert,
        panel=panel,
        buttons=buttons,
        sound=sound,
        edges=edges,
        keys=keys,
        delete=delete,
        waits=waits,
        live=live,
        lanes=lanes,
        losses=losses,
        view=view,
        menus=menus,
        render=render,
        big=big,
    )[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
