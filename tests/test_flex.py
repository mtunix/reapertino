#!/usr/bin/env python3
"""The engine of the Flex panel (scripts/reapertino_flex_engine.lua): what is planned, what stands in the regions, and above all what is heard.
python3 tests/test_flex.py places     the arithmetic of bent markers, the grid in changing tempo and time signatures, against numbers worked out by hand or here
python3 tests/test_flex.py plan       thousands of random plans: order, limits, nearest to the wish (against a slow second calculation), steady, quick
python3 tests/test_flex.py rules      flams, near hits, edges, places set by hand, with exact numbers
python3 tests/test_flex.py heard      clicks at known times are heard on their lines: offsets, speeds, loops, reversed, markers that were there before, tempo changes, swing
python3 tests/test_flex.py members    several regions at once stay in phase
python3 tests/test_flex.py life       trimmed, split, moved, copied, another speed, another tempo: what the hand did stays with its sound
python3 tests/test_flex.py write      undo, redo, nothing to do, locked, frozen, back to before, saved and opened again, markers changed by others
python3 tests/test_flex.py sets       which regions belong together, the ones that come in by themselves, whoever was selected first, deleted, moved, locked and frozen ones
python3 tests/test_flex.py changes    what REAPER does to the markers is no outside change (another tempo, edges pulled), what others do is, and the original comes back
python3 tests/test_flex.py tempo      a tempo marker inside of a region, before, after and between cuts; the plan of a piece is the same again right after it was written
python3 tests/test_flex.py fit        the louder hit takes the line, does the grid fit, which sound a region gets
python3 tests/test_flex.py takes      a copy is not its original, microphones of one take or several players, what the user says about it
python3 tests/test_flex.py kits       a drum kit is never taken apart, whatever its microphones are like, a bass beside it is; which sound is held, and its longer crossfade
python3 tests/test_flex.py shift      a take that lies beside the grid as a whole, and moving it there; the backbeat of a drummer who lays back; loose takes
python3 tests/test_flex.py feel       what is played late or early on purpose, and never where nothing is meant; a second hit beside the first
python3 tests/test_flex.py random1    60 random sets of 2 to 5 regions, cut, trimmed, pulled out, in another tempo: in phase, each knows its part, back to before. random2: 60 others"""

import math, random, re, struct, wave
from common import *

PART = (sys.argv + ["places"])[1]
# another file: to see that the tests notice a mistake
SRC = os.environ.get("FLEX_ENGINE") or ROOT + "/scripts/reapertino_flex_engine.lua"
TIMES = [0.52, 0.98, 1.26, 1.47, 2.03, 2.49, 3.02, 3.51]  # clicks in the test file of 4 seconds


def clicks(path, times, dur=4.0, turned=False, sr=48000):
    """short clicks whose first sample is loud already; turned: the file played backwards has them at these times"""
    d = [0.0] * round(dur * sr)
    for k, t in enumerate(times):
        a = round(t * sr)
        for i in range(int(0.02 * sr)):
            if a + i < len(d):
                d[a + i] += (
                    0.8
                    * math.exp(-i / (0.003 * sr))
                    * math.cos(2 * math.pi * (1500 + 170 * k) * i / sr)
                )
    if turned:
        d.reverse()
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", round(max(-1, min(1, x)) * 32000)) for x in d))
    return path


LUA = f"""local r=reaper local F=dofile([[{SRC}]]) local OUT=os.getenv("RP_OUT")
local function I(i) return r.GetMediaItem(0,i-1) end local function K(i) return r.GetActiveTake(I(i)) end local function V(it,k) return r.GetMediaItemInfo_Value(it,k) end
local function wipe() while r.CountMediaItems(0)>0 do local it=r.GetMediaItem(0,0) r.DeleteTrackMediaItem(r.GetMediaItem_Track(it),it) end r.Main_OnCommand(40289,0) end
local function map(...) for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end r.SetCurrentBPM(0,120,false) for _,m in ipairs{{...}} do r.SetTempoTimeSigMarker(0,-1,m[1],-1,-1,m[2],m[3] or 0,m[4] or 0,m[5] or false) end r.UpdateTimeline() end
local function new(o) o=o or {{}} local t=r.GetTrack(0,(o.track or 1)-1) while not t do r.InsertTrackAtIndex(r.CountTracks(0),false) t=r.GetTrack(0,(o.track or 1)-1) end
  local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile(OUT.."/"..(o.file or "c")..".wav"))
  for n,v in pairs{{D_POSITION=o.pos or 10,D_LENGTH=o.len or 4,B_LOOPSRC=o.loop and 1 or 0,D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=0,D_FADEOUTLEN_AUTO=0}} do r.SetMediaItemInfo_Value(it,n,v) end
  r.SetMediaItemTakeInfo_Value(k,"D_STARTOFFS",o.off or 0) r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",o.rate or 1)
  for _,m in ipairs(o.marks or {{}}) do r.SetTakeStretchMarker(k,-1,m[1],m[2]) end for i,m in ipairs(o.marks or {{}}) do if m[3] then r.SetTakeStretchMarkerSlope(k,i-1,m[3]) end end
  if o.turned then r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.Main_OnCommand(41051,0) r.SelectAllMediaItems(0,false) end r.UpdateArrange() return it,r.GetActiveTake(it) end
-- the project times at which a click begins, as heard after stretching
local function hear(it) local k=r.GetActiveTake(it) local a=r.CreateTakeAudioAccessor(k) local n=math.floor(V(it,"D_LENGTH")*48000) local b=r.new_array(4800) local o,quiet={{}},-9999 for p=0,n-1,4800 do b.clear() r.GetAudioAccessorSamples(a,48000,1,p/48000,4800,b) local t=b.table() for i=1,math.min(4800,n-p) do if math.abs(t[i])>.15 then if p+i-quiet>1200 then o[#o+1]=V(it,"D_POSITION")+(p+i-1)/48000 end quiet=p+i end end end r.DestroyAudioAccessor(a) return o end
local function str(l) local o={{}} for i,v in ipairs(l) do o[i]=string.format("%.6f",v) end return table.concat(o," ") end
local TIMES={{{",".join(map(str, TIMES))}}}
local function heard_hits(times,v) local o={{}} for i,s in ipairs(times or TIMES) do o[i]={{s=s,v=v and v[i] or .5}} end return o end
local function hits(doc,times,v) return F.hits(doc,doc.members[1],heard_hits(times,v)) end
local function marks(k) local o={{}} for i=0,r.GetTakeNumStretchMarkers(k)-1 do local _,p,s=r.GetTakeStretchMarker(k,i) o[#o+1]=string.format("%.6f<%.6f/%.4f",p,s,r.GetTakeStretchMarkerSlope(k,i)) end return table.concat(o," ") end
local function memo(k) local _,s=r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","",false) return s end
local function flex(items,set,times,v) local doc,why=F.read(items) if not doc then error(why) end for k,x in pairs(set or {{}}) do doc.set[k]=x end local plan=F.plan(doc,hits(doc,times,v)) local ok,no=F.write(doc,plan) return doc,plan,ok,no end
local Q={{quantize=true,leave=0}} local function with(t) local o={{}} for k,v in pairs(Q) do o[k]=v end for k,v in pairs(t) do o[k]=v end return o end
local function index(plan,t) local b for i,p in ipairs(plan.points) do if not b or math.abs(p.t0-t)<math.abs(plan.points[b].t0-t) then b=i end end return b end
"""


def nums(s):
    return [float(x) for x in s.split()]


def ms(l):
    return [round(x * 1000, 2) for x in l]


class Flex:
    def __init__(s, T, offset=0):
        # the lab has no undo otherwise
        s.T = T
        s.r = lab(offset, sws=True, ini={"undomaxmem": 100})

    def __enter__(s):
        r = s.r.start()
        r.close_about()
        clicks(r.dir + "/c.wav", TIMES)
        clicks(r.dir + "/d.wav", [t + 0.25 for t in TIMES], 4.5)
        clicks(r.dir + "/b.wav", TIMES, turned=True)
        return s

    def __exit__(s, *a):
        s.r.stop()

    def L(s, code, timeout=60):
        return s.r.lua(LUA + code, timeout)

    def near(s, what, got, want, tol=0.0015):
        if isinstance(got, str):
            got = nums(got)
        d = [abs(a - b) for a, b in zip(got, want)]
        return s.T.check(
            what,
            len(got) == len(want) and max(d, default=0) <= tol,
            f"{ms(got)} instead of {ms(want)}, off by {ms(d)}",
        )


def places(T):
    with Flex(T) as f:
        # bent pieces: from place to source and back, parts of a bent piece
        a = f.L("""math.randomseed(5) local S,B,K=F.test.source_at,F.test.place_of,F.test.slope_of local worst,bend,n=0,0,0 for c=1,3000 do local m,p,s={},math.random()*9-6,math.random()*5 for i=1,math.random(0,6) do m[i]={p,s,math.random()<.5 and 0 or math.random()*1.9-.95} p=p+.01+math.random()*2 s=s+.01+math.random()*2 end
          local off=math.random()*3 for i=1,12 do local x=math.random()*24-9 worst=math.max(worst,math.abs(B(m,off,S(m,off,x))-x)) n=n+1 end
          for i=1,#m-1 do local a,b=m[i],m[i+1] local x1=a[1]+(b[1]-a[1])*math.random()*.5 local x2=x1+(b[1]-x1)*math.random() if x2-x1>1e-3 then local s1,s2=S(m,off,x1),S(m,off,x2) local part={{x1,s1,K(m,x1,x2)},{x2,s2,0}} for q=0,4 do local x=x1+(x2-x1)*q/4 bend=math.max(bend,math.abs(S(part,0,x)-S(m,off,x))) end end end end return worst.." "..bend.." "..n""")
        w, b, n = nums(a)
        T.check(f"{n:.0f} places to the source and back", w < 1e-7, a)
        T.check("a part of a bent piece bends as before", b < 1e-9, a)
        # a bend as REAPER plays it: 4 seconds, slope .5: the source at x is 4 (x/2 + x^2/2), so the
        # click at 1.26 is heard at x with x^2+x=.63: x=.4381 -> 1.7524
        T.check(
            "the click at 1.26 under a slope of .5",
            abs(
                float(f.L("return F.test.place_of({{0,0,.5},{4,4,0}},0,1.26)"))
                - 4 * (math.sqrt(1 + 4 * 0.63) - 1) / 2
            )
            < 1e-9,
        )
        # REAPER tells its own idea of it when a marker is put into the bent piece without a source
        # place. (What it plays there drifts from that by up to 1 % of the piece; at a marker it is
        # exact)
        a = f.L(
            """wipe() map() local S,K=F.test.source_at,F.test.slope_of local worst=0 for c=1,40 do wipe() local k,p=math.random()*1.8-.9,math.random()*3.8+.1 local it,t=new{marks={{0,0,k},{4,3.3}}} r.SetTakeStretchMarker(t,-1,p) local _,x,s=r.GetTakeStretchMarker(t,1) local m={{0,0,k},{4,3.3,0}} worst=math.max(worst,math.abs(S(m,0,x)-s),math.abs(K(m,0,x)-r.GetTakeStretchMarkerSlope(t,0)),math.abs(K(m,x,4)-r.GetTakeStretchMarkerSlope(t,1))) end return worst"""
        )
        T.check("bent pieces and their parts as REAPER sees them", float(a) < 1e-6, a)

        # the grid. 120 bpm: a quarter .5 s
        def grid(what, m, s, a, b, want):
            got = f.L(
                f'map({m}) local o={{}} for _,l in ipairs(F.grid_lines({{{s}}},{a},{b})) do o[#o+1]=("%.6f:%d"):format(l[1],l[2]) end return table.concat(o," ")'
            ).split()
            got = [(float(x.split(":")[0]), int(x.split(":")[1])) for x in got]
            T.check(
                "grid " + what,
                len(got) == len(want)
                and all(abs(x[0] - y[0]) < 2e-6 and x[1] == y[1] for x, y in zip(got, want)),
                f"{got} instead of {want}",
            )

        grid(
            "eighths, one bar",
            "",
            'grid="1/8"',
            0,
            2,
            [
                (0, 1),
                (0.25, 3),
                (0.5, 2),
                (0.75, 3),
                (1, 2),
                (1.25, 3),
                (1.5, 2),
                (1.75, 3),
                (2, 1),
            ],
        )
        grid(
            "triplets of quarters: three in the time of two",
            "",
            'grid="1/4T"',
            2,
            4,
            [(2 + i / 3, 1 if i in (0, 6) else 2 if i == 3 else 3) for i in range(7)],
        )
        grid(
            "dotted sixteenths begin anew in each bar",
            "",
            'grid="1/16D"',
            0,
            2.2,
            [(i * 0.1875, {0: 1, 8: 2}.get(i, 3)) for i in range(11)] + [(2, 1), (2.1875, 3)],
        )
        grid(
            "swing 60 % of eighths",
            "",
            'grid="1/8",swing=60',
            0,
            1,
            [(0, 1), (0.3, 3), (0.5, 2), (0.8, 3), (1, 2)],
        )
        grid(
            "swing does nothing to triplets",
            "",
            'grid="1/8T",swing=70',
            0,
            0.5,
            [(0, 1), (1 / 6, 3), (2 / 6, 3), (0.5, 2)],
        )
        grid(
            "7/8 in quarters: the bar begins anew after three and a half",
            "{0,120,7,8}",
            'grid="1/4"',
            0,
            2.3,
            [(0, 1), (0.5, 2), (1, 2), (1.5, 2), (1.75, 1), (2.25, 2)],
        )
        grid(
            "3/4, then 7/8 at another tempo",
            "{0,120,3,4},{3,60,7,8}",
            'grid="1/8"',
            2.4,
            5.1,
            [(2.5, 2), (2.75, 3), (3, 1), (3.5, 2), (4, 2), (4.5, 2), (5, 2)],
        )
        grid(
            "triplets in 7/8: the last one of the bar is short",
            "{0,120,7,8}",
            'grid="1/8T"',
            1.2,
            2,
            [(4 / 3, 3), (1.5, 2), (5 / 3, 3), (1.75, 1), (1.75 + 1 / 6, 3)],
        )
        # one line after the other against the nearest of all lines, also while the tempo slides
        a = f.L("""local bad,n,first=0,0,"" for _,m in ipairs{{},{{0,120,7,8},{7,90,3,4},{16,150}},{{0,100,4,4,true},{8,160,5,8,true},{15,70}}} do map(table.unpack(m)) for _,g in ipairs(F.GRIDS) do for _,sw in ipairs{50,58,75} do local set=F.defaults() set.grid=g set.swing=sw set.quantize=true set.leave=0 wipe() local it=new{pos=.7,len=24.1,loop=true} local doc=F.read{it} for k,v in pairs(set) do doc.set[k]=v end
          local L=F.grid_lines(set,0,40) local h={} for i=1,60 do h[i]={t=1+i*.38+math.random()*.2,v=.5} end for _,p in ipairs(F.plan(doc,h).points) do local b=99 for _,l in ipairs(L) do b=math.min(b,math.abs(l[1]-p.t0)) end n=n+1 if math.abs(b-math.abs(p.off)/1000)>1e-9 or math.abs((p.t0-p.grid)*1000-p.off)>1e-9 then bad=bad+1 first=g.." "..sw.." "..p.t0.." "..p.off.." "..b end end end end end map() return bad.." "..n.." "..first""")
        T.check(
            f"{a.split()[1]} times the nearest line, in three tempo maps", a.split()[0] == "0", a
        )


def slow(n, stop, wish, weight, lo, hi):
    """the same by going round all limits until nothing changes (Hildreth): slow, simple, independent"""
    x = [0] + list(wish) + [stop]
    inv = [0] + [1 / w for w in weight] + [0]
    up = [0.0] * (n + 1)
    dn = [0.0] * (n + 1)
    for _ in range(60000):
        worst = 0
        for i in range(n + 1):
            s = inv[i] + inv[i + 1]
            if not s:
                continue
            for l, sign, lim in ((up, 1, hi[i]), (dn, -1, -lo[i])):
                d = max(-l[i], (sign * (x[i + 1] - x[i]) - lim) / s)
                if d:
                    l[i] += d
                    x[i] += sign * d * inv[i]
                    x[i + 1] -= sign * d * inv[i + 1]
                    worst = max(worst, abs(d) * s)
        if worst < 1e-12:
            break
    return x[1:-1]


def plan(T):
    R = random.Random(int(os.environ.get("SEED", "3")))
    with Flex(T) as f:
        # the calculation in the middle of it all
        cases = []
        code = ["local o={}"]
        for c in range(500):
            n = R.randint(1, 7)
            d = [R.choice([R.uniform(0.002, 0.05), R.uniform(0.02, 0.6)]) for _ in range(n + 1)]
            lo = [max(x / 4, min(0.01, x)) for x in d]
            hi = [4 * x for x in d]
            stop = (
                sum(d)
                if R.random() < 0.8
                else min(sum(hi), max(sum(lo), sum(d) * R.uniform(0.8, 1.2)))
            )
            at = 0
            wish = []
            for x in d[:-1]:
                at += x
                wish.append(at + R.choice([0, R.gauss(0, 0.05), R.gauss(0, 0.4)]))
            w = [R.uniform(0.25, 1.25) for _ in range(n)]
            cases.append((n, stop, wish, w, lo, hi))
            t = lambda l, a=1: "{" + ",".join(f"[{i + a}]={v!r}" for i, v in enumerate(l)) + "}"
            code.append(
                f"o[#o+1]=str(F.test.settle({n},{stop!r},{t(wish)},{t(w)},{t(lo, 0)},{t(hi, 0)}))"
            )
        got = f.L(" ".join(code) + ' return table.concat(o,"\\n")').split("\n")
        bad = []
        for c, g in zip(cases, got):
            g = nums(g)
            s = slow(*c)
            if max(abs(a - b) for a, b in zip(g, s)) > 2e-5:
                bad.append((c, g, s))
        T.check(
            "500 random rows of points: the same places as in the slow calculation",
            not bad and len(got) == 500,
            f"{len(bad)} differ, the first: {bad[:1]}",
        )
        # whole plans
        CASE = """local function case(R) local n=R(0,60) local len=R()*20+.05 local o={pos=R()*30,len=len,loop=true} local it=new(o) local doc=F.read{it} local s=doc.set s.quantize=R()<.85 s.grid=F.GRIDS[R(#F.GRIDS)] s.swing=50+R()*25 s.strength=R(0,100) s.leave=R()<.5 and 0 or R(0,60) if R()<.3 then local a,b=(R()-.5)*.02,(R()-.5)*.02 if len>.2 then doc.edges={doc.pos+a,doc.pos,doc.stop+b,doc.stop} end end
          local h,t={},doc.pos-.1 for i=1,n do t=t+(R()<.3 and .001+R()*.02 or R()*2*len/math.max(n,1)) h[i]={t=t,v=R()} end if R()<.3 then for i=n,2,-1 do local j=R(i) h[i],h[j]=h[j],h[i] end end
          for i=1,R()<.5 and 0 or R(0,8) do local a=n>0 and R()<.7 and h[R(n)].t-doc.pos or R()*len local k=R() doc.hand[#doc.hand+1]={t=a,to=k<.8 and a+(R()-.5)*(R()<.5 and .1 or 3) or nil,gone=k>.9 or nil,own=k>=.8 and k<=.9 or nil} end return doc,h end
          local function text(p) local o={} for i,q in ipairs(p.points) do o[i]=("%.17g>%.17g%s"):format(q.t0,q.t1,q.how) end return table.concat(o," ") end
          local function broken(p) for i=0,#p.points do local d,e=p.from[i+1]-p.from[i],p.to[i+1]-p.to[i] if d<.00099 or e<=0 then return "order" end local loose=(p.edges[1]~=p.edges[2] or p.edges[3]~=p.edges[4]) and .75 or 1 if e<math.max(d/4,math.min(.01,d))*loose-1e-8 then return "too close "..d.." "..e end if e>4*d/loose+1e-8 then return "too far" end end end """
        a = f.L(
            CASE
            + """math.randomseed(7) local n,pts,bad,why=0,0,0,"" local count={} for c=1,6000 do wipe() local doc,h=case(math.random) local p=F.plan(doc,h) n=n+1 pts=pts+#p.points local w=broken(p) if not w and text(p)~=text(F.plan(doc,h)) then w="another result the second time" end
          for i,q in ipairs(p.points) do count[q.how]=(count[q.how] or 0)+1 if not doc.set.quantize and q.how~="hand" and q.how~="free" then w="how" end if math.abs(F.back(p,F.forth(p,q.t0))-q.t0)>1e-9 or math.abs(F.forth(p,q.t0)-q.t1)>1e-9 then w="there and back" end if q.grid and math.abs(q.off-(q.t0-q.grid)*1000)>1e-6 then w="off" end end
          for i=1,#p.points do for j=i+1,math.min(i+2,#p.points) do if p.points[i].key==p.points[j].key then w="two with the same key" end end end if w then bad=bad+1 why=c..": "..w end end local o={} for k,v in pairs(count) do o[#o+1]=k.." "..v end table.sort(o) return bad.."|"..n.." random plans, "..pts.." points ("..table.concat(o,", ")..")|"..why""",
            180,
        ).split("|")
        T.check(
            a[1] + ": in order, within the limits, the same each time",
            a[0] == "0",
            f"{a[0]} wrong, the last {a[2]}",
        )
        T.check(
            "all kinds of points were there",
            all(k in a[1] for k in ("free", "hand", "near", "quantise", "with")),
            a[1],
        )
        # what is written is the base sent through the plan, everywhere between the hits too: random
        # regions together, with bent markers of their own, other places, speeds and loops
        a = f.L(
            CASE
            + """math.randomseed(12) local S=F.test.source_at local worst,n,both=0,0,0 for c=1,400 do wipe() local L={} for i=1,math.random(3) do local m,p,s={},math.random()*2-1.5,math.random() for q=1,math.random(0,7) do m[q]={p,s,math.random()<.5 and 0 or math.random()*1.6-.8} local d=.05+math.random()*2 p=p+d s=s+d*(.5+math.random()) end
            L[i]=new{track=i,pos=5+math.random()*(i>1 and 3 or 0),len=2+math.random()*9,off=math.random()*2,rate=math.random()<.5 and 1 or .6+math.random(),loop=math.random()<.7,marks=m} end
          local doc=F.read(L) local h,t={},5 while t<16 do t=t+.03+math.random()*.4 h[#h+1]={t=t,v=math.random()} end local set={quantize=math.random()<.8,strength=math.random(20,100),leave=math.random(0,20)} for k,v in pairs(set) do doc.set[k]=v end if math.random()<.5 then F.move(doc,F.plan(doc,h),2,h[2].t+.03) end local p=F.plan(doc,h) local base={} for i,m in ipairs(doc.members) do base[i]={m.base,m.off} end
          if F.write(doc,p) then both=both+1 for i,m in ipairs(doc.members) do local now={} for q=0,r.GetTakeNumStretchMarkers(m.tk)-1 do local _,x,s=r.GetTakeStretchMarker(m.tk,q) now[q+1]={x,s,r.GetTakeStretchMarkerSlope(m.tk,q)} end for q=0,60 do local at=m.pos+m.len*q/60 local d=math.abs(S(now,r.GetMediaItemTakeInfo_Value(m.tk,"D_STARTOFFS"),(at-m.pos)*m.rate)-S(base[i][1],base[i][2],(F.back(p,at)-m.pos)*m.rate)) n=n+1 if d>worst then worst=d end end end end end return worst.." "..n.." "..both""",
            180,
        )
        w, n, c = nums(a)
        T.check(
            f"{c:.0f} times written, {n:.0f} places looked at: each member is its base sent through the plan",
            w < 1e-4 and c > 350,
            a,
        )
        # sliders: a small step never makes a point jump. The strength: 1 % of at most half a step
        # of the grid (1/4D: 375 ms) plus what neighbours pass on
        a = f.L(
            CASE
            + """math.randomseed(8) local worst,n,far=0,0,0 for c=1,400 do wipe() local doc,h=case(math.random) doc.set.quantize=true local old,oldw for s=0,100,2 do doc.set.strength=s local p=F.plan(doc,h) if old and #old.points==#p.points then local wish=0 for i,q in ipairs(p.points) do wish=math.max(wish,math.abs(q.off)*.02/1000) end for i,q in ipairs(p.points) do n=n+1 local d=math.abs(q.t1-old.points[i].t1) if d>far then far=d end worst=math.max(worst,d-wish*6) end end old=p end end return worst.." "..n.." "..far""",
            180,
        )
        w, n, far = nums(a)
        T.check(
            f"{n:.0f} small steps of the strength: no point jumps, the largest step {far * 1000:.1f} ms",
            w <= 1e-9,
            a,
        )
        # rule 1: also after writing, the plan is made from the base
        a = f.L(
            """math.randomseed(9) wipe() local it=new{} local k=r.GetActiveTake(it) flex({it},with{strength=80}) local a=marks(k) for i=1,20 do flex({it},{strength=math.random(0,100),grid=F.GRIDS[math.random(#F.GRIDS)],leave=math.random(0,60),swing=math.random(50,75)}) end flex({it},{strength=80,grid="1/16",leave=0,swing=50}) return a.."|"..marks(k)"""
        ).split("|")
        T.check(
            "twenty other settings and back: the same markers",
            a[0] == a[1] and a[0].count("<") == 18,
            a,
        )
        # a hand on a point: goes where it is told or as far as it may, moves nobody else, does not
        # depend on the way there
        a = f.L(
            CASE
            + """math.randomseed(10) local bad,n,why,free=0,0,"",0 for c=1,3000 do wipe() local doc,h=case(math.random) if math.random()<.5 then doc.hand={} end local p=F.plan(doc,h) if #p.points>0 then n=n+1 local i=math.random(#p.points) local t0=p.points[i].t0 local to=p.points[i].t1+(math.random()-.5)*(math.random()<.5 and .1 or 4) local w
          local at=F.move(doc,p,i,to) local q=F.plan(doc,h) i=index(q,t0) local x=q.points[i] if math.abs(x.t0-t0)>1e-9 or x.how~="hand" or math.abs(x.t1-at)>1e-7 then w="does not stay where it was put: "..x.how.." "..x.t1-at end if math.abs(at-to)<1e-9 then free=free+1 end
          if not w then w=broken(q) end if not w then for s=1,5 do F.move(doc,q,i,to+(math.random()-.5)*2) q=F.plan(doc,h) end local b=F.move(doc,q,i,to) if math.abs(b-at)>1e-7 then w="another way, another place "..(b-at) end end
          doc.set.strength=math.random(0,100) doc.set.leave=math.random(0,60) q=F.plan(doc,h) if not w and #doc.hand==1 and math.abs(q.points[i].t1-at)>1e-7 then w="quantise moves it" end if w then bad=bad+1 why=c..": "..w end end end return bad.."|"..n.."|"..free.."|"..why""",
            180,
        ).split("|")
        T.check(
            f"{a[1]} points moved by hand, {a[2]} of them all the way: each stays there, whatever quantise does",
            a[0] == "0",
            f"{a[0]} wrong, the last {a[3]}",
        )
        # time
        a = f.L(
            """wipe() map({0,120,4,4},{40,133,7,8},{90,90,4,4}) local it=new{pos=0,len=180,loop=true} math.randomseed(2) local o={} for _,wild in ipairs{false,true} do local doc=F.read{it} doc.set.quantize=true doc.set.leave=0 doc.set.grid=wild and "1/4" or "1/16" local h={} for i=1,500 do h[i]={t=wild and 60+i*.015 or i*.355+math.random()*.05,v=math.random()} end for i=1,60 do doc.hand[i]={t=h[i*8].t,to=h[i*8].t+(wild and .4 or .01)} end local best,mv=9,9 for q=1,60 do local a=r.time_precise() local p=F.plan(doc,h) best=math.min(best,r.time_precise()-a) a=r.time_precise() F.move(doc,p,8,h[8].t+.01) mv=math.min(mv,r.time_precise()-a) end o[#o+1]=("%.3f %.3f"):format(best*1000,mv*1000) end map() return table.concat(o," ")"""
        )
        v = nums(a)
        # a picture has 16 ms while something is dragged; with all cores busy 3.5 were measured
        T.check(
            f"500 points with 60 set by hand: planned in {v[0]} ms, when all push each other in {v[2]} ms; one step of dragging {v[1]} and {v[3]} ms",
            max(v) < 5,
            a,
        )


def rules(T):
    """120 bpm, the region from 10 to 14: a sixteenth is .125 s. Hits as {time, strength}"""
    with Flex(T) as f:

        def plan(
            hits,
            s="",
            hand="",
            after="",
            what='for _,q in ipairs(p.points) do o[#o+1]=("%.6f:%s:%.4f:%.4f"):format(q.t1,q.how,q.off,q.left) end',
        ):
            h = ",".join(f"{{t={t},v={v}}}" for t, v in hits)
            return f.L(
                f'wipe() map() local it=new{{}} local doc=F.read{{it}} for k,v in pairs(with{{{s}}}) do doc.set[k]=v end doc.hand={{{hand}}} local h={{{h}}} local p=F.plan(doc,h) {after} local o={{}} {what} return table.concat(o," ")'
            )

        def case(what, hits, want, **k):
            got = [(float(a), b) for a, b in (x.split(":")[:2] for x in plan(hits, **k).split())]
            T.check(
                what,
                len(got) == len(want)
                and all(abs(g[0] - w[0]) < 1e-6 and g[1] == w[1] for g, w in zip(got, want)),
                f"{got} instead of {want}",
            )

        case(
            "each to its line",
            [(10.52, 0.5), (10.98, 0.5), (11.26, 0.5)],
            [(10.5, "quantise"), (11, "quantise"), (11.25, "quantise")],
        )
        case(
            "half the way",
            [(10.52, 0.5), (10.98, 0.5)],
            [(10.51, "quantise"), (10.99, "quantise")],
            s="strength=50",
        )
        case(
            "what is near stays where it is",
            [(10.512, 0.5), (10.98, 0.5)],
            [(10.512, "near"), (11, "quantise")],
            s="leave=12",
        )
        case(
            "a flam stays a flam: the strong one gets the line, the weak one keeps its distance",
            [(10.49, 0.2), (10.52, 0.9)],
            [(10.47, "with"), (10.5, "quantise")],
        )
        case(
            "also when the weak one is nearer",
            [(10.505, 0.2), (10.53, 0.9), (11, 0.5)],
            [(10.475, "with"), (10.5, "quantise"), (11, "near")],
        )
        case(
            "equally strong: the nearer one",
            [(10.485, 0.5), (10.52, 0.5)],
            [(10.485 + 0.015, "quantise"), (10.535, "with")],
        )
        case(
            "three on one line keep their distances to the strongest",
            [(10.47, 0.3), (10.495, 0.4), (10.52, 0.9)],
            [(10.45, "with"), (10.475, "with"), (10.5, "quantise")],
        )
        case(
            "the strong one is near enough: nobody moves",
            [(10.48, 0.2), (10.505, 0.9)],
            [(10.48, "with"), (10.505, "near")],
            s="leave=10",
        )
        case(
            "quantise off: all stay",
            [(10.52, 0.5), (10.98, 0.5)],
            [(10.52, "free"), (10.98, "free")],
            s="quantize=false",
        )
        case(
            "Flex off: all stay, also what the hand did",
            [(10.52, 0.5), (10.98, 0.5)],
            [(10.52, "free"), (10.98, "free")],
            s="on=false",
            hand="{t=.52,to=.7}",
        )
        case(
            "the hand counts more than quantise",
            [(10.52, 0.5), (10.98, 0.5)],
            [(10.6, "hand"), (11, "quantise")],
            hand="{t=.52,to=.6}",
        )
        case(
            "and quantise off leaves it there",
            [(10.52, 0.5), (10.98, 0.5)],
            [(10.6, "hand"), (10.98, "free")],
            s="quantize=false",
            hand="{t=.52,to=.6}",
        )
        case(
            "a hit found again 6 ms beside, with other members",
            [(10.526, 0.5), (10.98, 0.5)],
            [(10.6, "hand"), (10.98, "free")],
            s="quantize=false",
            hand="{t=.52,to=.6}",
        )
        case(
            "a place set by hand stays when its hit is not picked any more",
            [(10.98, 0.5)],
            [(10.6, "hand"), (10.98, "free")],
            s="quantize=false",
            hand="{t=.52,to=.6}",
        )
        case(
            "a hit that was taken away",
            [(10.52, 0.5), (10.98, 0.5)],
            [(11, "quantise")],
            hand="{t=.52,gone=true}",
        )
        case(
            "the hit right after the beginning cannot go before it, and does not come nearer than it is",
            [(10.004, 0.5), (10.52, 0.5)],
            [(10.004, "quantise"), (10.5, "quantise")],
        )
        case(
            "28 ms after the beginning, the line is at 10: at least 10 ms remain",
            [(10.028, 0.5), (10.52, 0.5)],
            [(10.01, "quantise"), (10.5, "quantise")],
        )
        # 10.4 pinned by hand, the hit at 10.42 may go at most 4 x 20 ms = 80 ms away from it
        case(
            "not pulled beyond four times",
            [(10.4, 0.5), (10.42, 0.5)],
            [(10.4, "hand"), (10.48, "quantise")],
            s='grid="1/4"',
            hand="{t=.4,to=.4}",
        )
        # 100 ms between two hits squeezed to 25 ms at the least; the first is held by hand
        case(
            "not squeezed below a quarter of the way",
            [(10.6, 0.5), (10.7, 0.9)],
            [(10.6, "hand"), (10.625, "quantise")],
            s='grid="1/4"',
            hand="{t=.6,to=.6}",
        )
        # 12 ms apart, the lines 62.5 ms: at most 48 ms are allowed, 14.5 too few. The stronger one
        # gives way less, weights .25 + strength: 1.25 to .5
        case(
            "two that cannot both get their line: the strong one comes nearer",
            [(10.5253, 1), (10.5373, 0.25)],
            [
                (10.5 + 0.0145 * 0.5 / 1.75, "quantise"),
                (10.5625 - 0.0145 * 1.25 / 1.75, "quantise"),
            ],
            s='grid="1/32"',
        )
        got = plan(
            [(10.52, 0.5), (10.97, 0.5), (11.26, 0.5)],
            s="leave=10",
            what="o={p.stats.n,p.stats.before,p.stats.after,p.stats.moved}",
        )
        f.near(
            "the figures: 20, 30 and 10 ms off before, 10 ms on average after 0, 0 and 10",
            got,
            [3, 20, 10 / 3, 2],
            1e-6,
        )
        got = plan(
            [(10.52, 0.5), (10.98, 0.5)],
            s="strength=75",
            what="o={p.points[1].off,p.points[1].left,p.points[2].off,p.points[2].left}",
        )
        f.near("20 ms late, 5 ms left; 20 ms early, 5 left", got, [20, 5, -20, -5], 1e-6)
        # stretching of the pieces: 10 to 10.52 becomes 10 to 10.5, 10.52 to 10.98 becomes 10.5 to
        # 11, 10.98 to 14 becomes 11 to 14
        f.near(
            "stretch of each piece",
            plan([(10.52, 0.5), (10.98, 0.5)], what="o={F.ratio(p,0),F.ratio(p,1),F.ratio(p,2)}"),
            [0.5 / 0.52, 0.5 / 0.46, 3 / 3.02],
            1e-6,
        )
        # 40 ms behind a hit it begins to stretch
        f.near(
            "through the plan and back",
            plan(
                [(10.52, 0.5), (10.98, 0.5)],
                what="o={F.forth(p,10.26),F.forth(p,10.75),F.back(p,10.75),F.forth(p,9),F.forth(p,15),F.back(p,15)}",
            ),
            [10.25, 10.54 + 0.19 * 0.46 / 0.42, 10.56 + 0.21 * 0.42 / 0.46, 9, 15, 15],
            1e-6,
        )
        # the hand
        S = 'for _,q in ipairs(F.plan(doc,h).points) do o[#o+1]=("%.6f:%s"):format(q.t1,q.how) end'

        def hand(what, hits, do, want, **k):
            got = [
                (float(a), b)
                for a, b in (x.split(":") for x in plan(hits, after=do, what=S, **k).split())
            ]
            T.check(
                what,
                len(got) == len(want)
                and all(abs(g[0] - w[0]) < 1e-6 and g[1] == w[1] for g, w in zip(got, want)),
                f"{got} instead of {want}",
            )

        two = [(10.5, 0.5), (11, 0.5)]
        hand(
            "moved by hand",
            two,
            "F.move(doc,p,1,10.6)",
            [(10.6, "hand"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "against the next one: 10 ms before it... or a quarter of the 500 ms between them",
            two,
            "F.move(doc,p,1,10.99)",
            [(10.875, "hand"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "close ones: 10 ms before the next",
            [(10.5, 0.5), (10.53, 0.5)],
            "F.move(doc,p,1,10.9)",
            [(10.52, "hand"), (10.53, "free")],
            s="quantize=false",
        )
        hand(
            "against the beginning: a quarter of the 500 ms",
            two,
            "F.move(doc,p,1,3)",
            [(10.125, "hand"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "let go again",
            two,
            "F.move(doc,p,1,10.6) p=F.plan(doc,h) assert(F.free(doc,p,1)) assert(#doc.hand==0)",
            [(10.5, "free"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "a new place",
            two,
            "assert(F.add(doc,p,10.75))",
            [(10.5, "free"), (10.75, "hand"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "a new place in a stretched part stays under the finger",
            [(10.52, 0.5), (10.98, 0.5)],
            "assert(F.add(doc,p,10.7))",
            [(10.5, "quantise"), (10.7, "hand"), (11, "quantise")],
        )
        hand(
            "no second one beside a point",
            two,
            "assert(F.add(doc,p,10.505)==false) assert(F.add(doc,p,10.004)==false) assert(F.add(doc,p,14.2)==false)",
            [(10.5, "free"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "a new place, let go: it is quantised like a hit",
            two,
            "F.add(doc,p,10.74) p=F.plan(doc,h) assert(F.free(doc,p,2))",
            [(10.5, "near"), (10.75, "quantise"), (11, "near")],
        )
        hand(
            "a new place, taken away",
            two,
            "F.add(doc,p,10.75) p=F.plan(doc,h) assert(F.remove(doc,p,2)) assert(#doc.hand==0)",
            [(10.5, "free"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "a hit taken away and brought back",
            two,
            "F.remove(doc,p,1) p=F.plan(doc,h) assert(#p.points==1) assert(F.add(doc,p,10.503)) assert(#doc.hand==0)",
            [(10.5, "free"), (11, "free")],
            s="quantize=false",
        )
        hand(
            "taking away a hit forgets where it was put",
            two,
            "F.move(doc,p,1,10.6) p=F.plan(doc,h) F.remove(doc,p,1)",
            [(11, "free")],
            s="quantize=false",
        )
        a = f.L(
            'local o={} local function try(l) local d,w=F.read(l) o[#o+1]=tostring(d and #d.members.."+"..d.skipped).." "..tostring(w) end wipe() map() try{} local m=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),0,2,false) try{m} local e=r.AddMediaItemToTrack(r.GetTrack(0,0)) r.SetMediaItemInfo_Value(e,"D_LENGTH",1) try{e} local a=new{} try{m,a,a,e} local b=new{marks={{0,3},{1,1},{4,4}}} try{b} return table.concat(o,"|")'
        ).split("|")
        T.check(
            "what cannot be flexed says why",
            a
            == [
                "nil Select an audio region.",
                "nil This is a MIDI region. Flex works with audio regions.",
                "nil This region is empty.",
                "1+2 nil",
                "nil The stretch markers of this region play it backwards. Flex cannot work with them.",
            ],
            a,
        )


def lines(maps, step, swing=50):
    """the lines of the grid, counted here: maps = [(bars, beats per bar in quarters, bpm)], constant tempo in each"""
    o = []
    t = 0
    for bars, q, bpm in maps:
        s = 60 / bpm
        for _ in range(bars):
            j = 0
            while j * step < q - 1e-9:
                o.append(t + (j * step + (step * (swing - 50) / 50 if j % 2 else 0)) * s)
                j += 1
            t += q * s
    return o


def heard(T):
    PLAIN = [(20, 4, 120)]
    with Flex(T) as f:

        def case(
            what,
            o,
            s="",
            grid=(PLAIN, 0.25),
            m="",
            move=lambda b, L: [min(L, key=lambda x: abs(x - t)) for t in b],
            times="nil",
            tol=0.0015,
            before="",
            drift=0.003,
        ):
            """hears the region, flexes it, hears it again. Where the clicks were is heard, where they should be is counted here.
            drift: between two markers of a stretched piece REAPER plays up to 1 % beside its own markers, so before flexing the engine's place (checked in the part "places") counts"""
            a = f.L(
                f'wipe() map({m}) local it=new{{{o}}} {before} local a=hear(it) local doc,p,ok,why=flex({{it}},with{{{s}}},{times}) local h={{}} for i,q in ipairs(p.points) do h[i]=q.t0 end return str(a).."|"..str(hear(it)).."|"..str(h).."|"..marks(r.GetActiveTake(it)).."|"..tostring(ok)'
            ).split("|")
            b = nums(a[0])
            L = lines(*grid)
            t0 = nums(a[2]) if drift > 0.003 else b
            want = move(t0, L)
            moved = sum(abs(x - y) > 0.003 for x, y in zip(t0, want))
            f.near(what + ": the engine knows where the clicks are", a[2], b, drift)
            f.near(f"{what}: {len(want)} clicks, {moved} had to move", a[1], want, tol)
            T.check(
                what + ": there was something to hear",
                len(b) >= 3 and moved >= min(2, len(b) - 2) and a[4] == "true",
                (b, a[4]),
            )
            return a

        a = case("to sixteenths", "")
        K = [tuple(map(float, x.split("/")[0].split("<"))) for x in a[3].split()]
        T.check(
            "markers: at each hit, 40 ms behind it, and both edges, no others",
            len(K) == 18
            and K[0] == (0, 0)
            and K[-1] == (4, 4)
            and all(
                abs(x[1] - t) < 2e-6 and abs(y[1] - (t + 0.04)) < 2e-6
                for t, x, y in zip(TIMES, K[1::2], K[2::2])
            ),
            a[3],
        )
        T.check(
            "  between the two the sound runs as it is",
            all(abs(y[0] - x[0] - y[1] + x[1]) < 2e-6 for x, y in zip(K[1::2], K[2::2])),
            a[3],
        )
        case(
            "what is within 15 ms stays",
            "",
            s="leave=15",
            move=lambda b, L: [
                t if abs(t - n) <= 0.0152 else n
                for t in b
                for n in [min(L, key=lambda x: abs(x - t))]
            ],
        )
        case(
            "half strength",
            "",
            s="strength=50",
            move=lambda b, L: [(t + min(L, key=lambda x: abs(x - t))) / 2 for t in b],
        )
        case("cut on both sides, not on the grid", "off=.7,len=2.5,pos=10.21")
        case("played at double speed", "rate=2,len=2")
        case("played slowly", "rate=.8,len=5,off=.1")
        case("trimmed and faster", "off=.4,rate=1.25,len=2.7,pos=7.33")
        case("begins before its sound", "off=-.6,len=4.2,pos=9.9")
        case("a loop, more than twice round", "loop=true,len=9.3")
        case("a loop that begins in the middle", "loop=true,off=2.7,len=8.2,pos=5.05")
        case("a loop, faster", "loop=true,off=1.1,len=6,rate=1.3")
        case(
            "a loop, its left edge pulled out",
            "loop=true,len=4,pos=10",
            before="r.BR_SetItemEdges(it,7.35,14.4)",
        )
        case("reversed", 'file="b",turned=true')
        case(
            "reversed, cut and faster",
            'file="b",off=.3,len=2.6,rate=1.2,turned=true',
            times="(function() local o={} for i,t in ipairs(TIMES) do o[i]=t end return o end)()",
        )
        case("reversed loop", 'file="b",loop=true,len=7,off=.75,turned=true')
        # a click right behind a piece at half length is heard up to 1.5 ms late, because REAPER
        # fades at each marker; in the precise sound .2 ms more
        case(
            "markers were there before",
            "marks={{0,0},{1.1,1},{2.7,2.8},{4,4}}",
            s='sound="default"',
            drift=0.012,
        )
        case(
            "markers were there before, precise",
            "marks={{0,0},{1.1,1},{2.7,2.8},{4,4}}",
            tol=0.0018,
            drift=0.012,
        )
        case("one marker before, in the middle", "marks={{1.6,1.47}}")
        case(
            "bent markers before",
            "marks={{0,0,.2},{1.9,1.8,-.3},{4,4}}",
            s='grid="1/32"',
            grid=(PLAIN, 0.125),
            drift=0.03,
        )
        case(
            "markers before, some outside of the region",
            "off=.8,len=2.6,marks={{-.8,0},{-.1,.75},{.9,1.6},{3.3,4}}",
            drift=0.012,
        )
        case(
            "markers before, faster",
            "rate=1.5,len=2.6,marks={{0,0},{1.4,1.3},{3.9,3.9}}",
            drift=0.012,
        )
        case("eighths with swing 62 %", "", s='grid="1/8",swing=62', grid=(PLAIN, 0.5, 62))
        case("triplets", "", s='grid="1/8T"', grid=(PLAIN, 1 / 3))
        case("dotted sixteenths", "", s='grid="1/16D"', grid=(PLAIN, 0.375))
        case(
            "3/4 at 100, then 7/8 at 140",
            "pos=4.3,len=4",
            m="{0,100,3,4},{5.4,140,7,8}",
            grid=([(3, 3, 100), (20, 3.5, 140)], 0.25),
        )
        case(
            "tempo changes twice under the region",
            "pos=1.55",
            m="{0,120,4,4},{2,90},{4.6666666667,150}",
            grid=([(1, 4, 120), (1, 4, 90), (9, 4, 150)], 0.25),
        )
        case("6/8", "pos=2.9", m="{0,110,6,8}", grid=([(20, 3, 110)], 0.25))
        # what the hand moves: that click and no other
        a = f.L(
            'wipe() map() local it=new{} local a=hear(it) local doc=F.read{it} local h=hits(doc) local p=F.plan(doc,h) F.move(doc,p,3,11.31) p=F.plan(doc,h) assert(F.write(doc,p)) return str(a).."|"..str(hear(it)).."|"..marks(K(1))'
        ).split("|")
        b = nums(a[0])
        b[2] = 11.31
        f.near("one click moved by hand, the others stay", a[1], b)
        T.check(
            "only around the click and at its two neighbours, and the edges",
            a[2].count("<") == 6,
            a[2],
        )
        a = f.L(
            'wipe() local it=new{rate=1.25,len=3.2} local a=hear(it) local doc=F.read{it} local h=hits(doc) F.move(doc,F.plan(doc,h),3,11.05) assert(F.write(doc,F.plan(doc,h))) return str(a).."|"..str(hear(it)).."|"..marks(K(1))'
        ).split("|")
        b = nums(a[0])
        b[2] = 11.05
        f.near("at another speed too", a[1], b)
        T.check(
            "  there every hit has a marker, or REAPER would play the others a little beside their places",
            a[2].count("<") == 10,
            a[2],
        )
        # a flam
        clicks(f.r.dir + "/f.wav", [0.5, 0.96, 1.02, 2.03])
        a = f.L(
            'wipe() local it=new{file="f"} local a=hear(it) flex({it},Q,{.5,.96,1.02,2.03},{.5,.2,.9,.5}) return str(hear(it))'
        )
        f.near("a flam stays a flam", a, [10.5, 10.94, 11, 12])
        # A marker is a short cross-fade in REAPER (F_STRETCHFADESIZE, 2.5 ms), what comes behind it
        # decides how exact it is: squeezed to half the attack comes 2.3 ms late. Nothing we could
        # write makes that better
        a = f.L(
            "wipe() local it=new{marks={{0,0},{.98,.98},{1.12,1.26},{4,4}}} return str(hear(it))"
        )
        f.near(
            "REAPER itself: an attack before a piece squeezed to half, up to 2.5 ms late",
            [nums(a)[1]],
            [10.98 + 0.0023],
            0.0004,
        )
        # nothing in the way of the sound: stretched, the clicks keep their loudness
        a = nums(
            f.L(
                'wipe() local it=new{} local function top() local a=r.CreateTakeAudioAccessor(r.GetActiveTake(it)) local b=r.new_array(48000*4) r.GetAudioAccessorSamples(a,48000,1,0,48000*4,b) r.DestroyAudioAccessor(a) local t=b.table() local o={} for i,p in ipairs(hear(it)) do local m=0 local s=math.floor((p-10)*48000) for q=s-20,s+400 do m=math.max(m,math.abs(t[q])) end o[i]=m end return o end local a=top() flex({it},Q) local b=top() local w=9 for i=1,#a do w=math.min(w,b[i]/a[i]) end return #a.." "..#b.." "..w'
            )
        )
        T.check(
            "the attacks are as loud as before (at least three quarters)",
            a[0] == a[1] == 8 and a[2] > 0.75,
            a,
        )
        L = f.L
        # an attack behind a piece of more than twice its length: REAPER alone plays it a second time, 12 ms too early
        for snd in ("precise", "tonal"):
            a = L(
                """map() local o={} for _,q in ipairs{1.5,1.9,2,2.1,2.3,2.6,3,3.6} do wipe() local it=new{} local d=F.read{it} d.set.sound="%s" local h=F.hits(d,d.members[1],heard_hits{.52,.98,1.26,1.47,2.03}) local e=.98+(1.47-.98)*q for _,m in ipairs{{4,e},{3,.98+(1.26-.98)*q*1.1}} do F.move(d,F.plan(d,h),m[1],d.pos+m[2]) end local p=F.plan(d,h) F.write(d,p)
              local w,n=0,hear(it) for i,x in ipairs(p.points) do w=math.max(w,math.abs(n[i]-x.t1)) end o[#o+1]=string.format("%%.2f %%.2f",math.max(F.ratio(p,2),F.ratio(p,3)),w*1000) end return table.concat(o," ")"""
                % snd
            )
            a = nums(a)
            T.check(
                f"{snd}: pieces of {a[0]:.1f} to {max(a[::2]):.1f} times their length, every attack is heard once and in its place, to {max(a[1::2]):.2f} ms",
                max(a[1::2]) < 0.6 and max(a[::2]) > 3,
                a,
            )
        a = L(
            'map() local o={} for _,rate in ipairs{1,.8} do wipe() local it=new{rate=rate,len=4/rate} local d=F.read{it} d.set.sound="precise" local h=F.hits(d,d.members[1],heard_hits{.52,.98,2.03}) F.move(d,F.plan(d,h),2,d.pos+(rate==1 and 1.68 or 2)) local p=F.plan(d,h) F.write(d,p) local e=hear(it) o[#o+1]=string.format("%s %.1f",tostring(F.twice(d,p,1)),math.abs(e[2]-p.points[2].t1)*1000) end return table.concat(o,"|")'
        ).split("|")
        T.check(
            "at another speed it may happen, and F.twice says so",
            a[0].startswith("false 0.") and a[1].startswith("true") and float(a[1].split()[1]) > 4,
            a,
        )


def members(T):
    with Flex(T) as f:
        S = 'local function both() local o={} for i=1,r.CountMediaItems(0) do o[i]=str(hear(I(i))) end return table.concat(o,"/") end '

        def case(what, code, want, s="", tol=0.0008, hears="nil"):
            """want: the clicks of the first region after quantising; all the others must have theirs at the same times as the ones they overlap with. hears: what each microphone hears of it"""
            a = f.L(
                SETS
                + S
                + f'wipe() map() local L={{}} {code} for i=1,r.CountMediaItems(0) do L[i]=I(i) end local s=F.sets(L) assert(#s==1) local doc=F.read(s[1]) for k,v in pairs(with{{{s}}}) do doc.set[k]=v end local p=F.plan(doc,ears(doc,heard_hits(),{hears})) assert(F.write(doc,p)) local e={{}} for i,q in ipairs(L) do e[i]=V(q,"D_POSITION").." "..V(q,"D_POSITION")+V(q,"D_LENGTH") end return both().."|"..table.concat(e,"/")'
            ).split("|")
            now = [nums(x) for x in a[0].split("/")]
            E = [nums(x) for x in a[1].split("/")]
            f.near(what + ": the first region", now[0], want)
            for i in range(1, len(now)):
                for k in range(i):
                    e = [max(E[i][0], E[k][0]), min(E[i][1], E[k][1])]
                    w = [t for t in now[k] if e[0] + 0.004 < t < e[1] - 0.03]
                    g = [t for t in now[i] if e[0] + 0.004 < t < e[1] - 0.03]
                    f.near(
                        f"{what}: regions {i + 1} and {k + 1} in phase, {len(w)} clicks", g, w, tol
                    )
                    if k == 0:
                        T.check("  with clicks in it", len(w) >= 2, w)

        ON = [10.5, 11, 11.25, 11.5, 12, 12.5, 13, 13.5]
        case("three microphones", "new{} new{track=2} new{track=3}", ON)
        case(
            "the same take, other lengths and cuts",
            "new{} new{track=2,off=.8,pos=10.8,len=2} new{track=3,len=2.2} new{track=4,off=2.2,pos=12.2,len=1.8}",
            ON,
        )
        case(
            "another file with other times in it",
            'new{} new{track=2,file="d",off=.25} new{track=3,file="d",off=1.05,pos=10.8,len=3}',
            ON,
            hears='function(m) local d=r.GetMediaSourceFileName(m.src,""):find("d.wav",1,true) local l=heard_hits() if d then for _,h in ipairs(l) do h.s=h.s+.25 end end return l end',
        )
        case(
            "the first one is shorter on both sides",
            "new{off=.6,pos=10.6,len=2.6} new{track=2}",
            [11, 11.25, 11.5, 12, 12.5, 13],
        )
        case(
            "one of them had markers before",
            "new{} new{track=2,marks={{0,0},{.7,.7},{2.6,2.6},{4,4}}}",
            ON,
        )
        case(
            "one has the same sound at another speed",
            "new{} new{track=2,rate=1.5,len=4,marks={{0,0},{6,4}}}",
            ON,
            tol=0.0015,
        )
        case(
            "a loop beside a copy of it",
            "new{loop=true,len=4,off=2} new{track=2,loop=true,len=3.5,off=2.5,pos=10.5}",
            [10.01, 10.5, 11, 11.5, 12.5, 13, 13.25, 13.5],
        )
        # the same source, pooled, on one track one after the other: a set of its own, what is done
        # to the first one does not touch it
        a = f.L(
            SETS
            + S
            + 'wipe() new{} r.SelectAllMediaItems(0,true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.Main_OnCommand(41295,0) local a=both() local s=F.sets{I(1),I(2)} flex(s[1],Q) return a.."|"..both().."|"..marks(K(2)).."|"..#s'
        ).split("|")
        x, y = [nums(q) for q in a[1].split("/")]
        f.near("a copy behind it is not touched", y, nums(a[0].split("/")[1]), 1e-6)
        f.near("  the first one is", x, ON)
        T.check("  it has no marker and is a set of its own", a[2] == "" and a[3] == "2", a[2:])
        # one changed by others: all begin from what is heard now, still in phase
        for which in (1, 2):
            a = f.L(
                S
                + "wipe() local a,b=new{},new{track=2} flex({a,b},Q) r.SetTakeStretchMarker(K("
                + str(which)
                + '),-1,3.7,3.72) local doc=F.read{a,b} local fo,qu=doc.foreign,doc.set.quantize local h={} for i,t in ipairs(hear(b)) do h[i]={t=t,v=.5} end local p=F.plan(doc,h) F.move(doc,p,3,11.3) p=F.plan(doc,h) F.write(doc,p) return tostring(fo)..tostring(qu).."|"..both()'
            ).split("|")
            x, y = [nums(q) for q in a[1].split("/")]
            T.check(
                f"number {which} of two changed by others: noticed, quantise off",
                a[0] == "truefalse",
                a[0],
            )
            f.near("  the next step by hand moves both", x, y, 0.0008)
            f.near("  from where they were", y, [10.5, 11, 11.3, 11.5, 12, 12.5, 13, 13.5])
        # a region that was flexed alone, then together with its neighbour
        a = f.L(
            S
            + 'wipe() local a,b=new{},new{track=2} local doc=F.read{b} local h=hits(doc) F.move(doc,F.plan(doc,h),3,11.31) F.write(doc,F.plan(doc,h)) doc=F.read{a,b} local m,n=doc.mixed,#doc.hand F.write(doc,F.plan(doc,h)) return tostring(m)..n..tostring(F.read{a,b}.mixed).."|"..both()'
        ).split("|")
        x, y = [nums(q) for q in a[1].split("/")]
        T.check(
            "one was flexed alone: its work is not lost when both are shown",
            a[0] == "true1false",
            a[0],
        )
        f.near("  and the other one follows", x, y, 0.0008)
        f.near("  the click is where the hand put it", [y[2]], [11.31])


def life(T):
    HAND = "wipe() map() local it=new{%s} local doc=F.read{it} local h=hits(doc) F.move(doc,F.plan(doc,h),3,11.31) F.move(doc,F.plan(doc,h),6,12.42) assert(F.write(doc,F.plan(doc,h))) "
    # the clicks 3 and 6 moved by hand
    B = [10 + t for t in TIMES]
    W = B[:]
    W[2] = 11.31
    W[5] = 12.42
    AGAIN = 'local function again(it,s) local doc=F.read{it} assert(not doc.foreign,"foreign") for k,v in pairs(s or {}) do doc.set[k]=v end local p=F.plan(doc,hits(doc)) local same=F.same(doc,p) local ok=F.write(doc,p) return tostring(same)..tostring(ok) end '
    with Flex(T) as f:

        def both(
            what, code, want, s="{quantize=true,leave=0}", after=None, o="", tol=0.0015, before=None
        ):
            """after code: heard as before (want), nothing to write, the hand is still in the text; then quantise all: after, the clicks of the hand stay"""
            a = f.L(
                AGAIN
                + HAND % o
                + code
                + " local x=hear(it) local n=again(it) local y=hear(it) local n2=again(it,"
                + s
                + ') return str(x).."|"..n.."|"..str(y).."|"..n2.."|"..str(hear(it))'
            ).split("|")
            before = before or tol
            f.near(what + ": heard as before", a[0], want, before)
            T.check(what + ": the plan is the same, nothing to write", a[1] == "truefalse", a[1])
            f.near("  still", a[2], want, before)
            if after:
                T.check("  quantise writes", a[3] == "falsetrue", a[3])
                f.near(what + ": then quantised, the hand counts", a[4], after, tol)

        Z = [10.5, 11, 11.31, 11.5, 12, 12.42, 13, 13.5]
        both("nothing", "", W, after=Z)
        both("trimmed on the left", "r.BR_SetItemEdges(it,10.8,14)", W[1:], after=Z[1:])
        both("trimmed on both sides", "r.BR_SetItemEdges(it,11.1,13.2)", W[2:7], after=Z[2:7])
        both(
            "trimmed between two moved clicks", "r.BR_SetItemEdges(it,11.4,14)", W[3:], after=Z[3:]
        )
        both(
            "trimmed and pulled out again",
            "r.BR_SetItemEdges(it,11.4,12.2) r.BR_SetItemEdges(it,10,14)",
            W,
            after=Z,
        )
        both(
            "moved by two beats",
            'r.SetMediaItemInfo_Value(it,"D_POSITION",11)',
            [t + 1 for t in W],
            after=[t + 1 for t in Z],
        )
        both(
            "moved off the grid",
            'r.SetMediaItemInfo_Value(it,"D_POSITION",10.04)',
            [t + 0.04 for t in W],
            after=[10.5, 11, 11.35, 11.5, 12.125, 12.46, 13.0, 13.5],
        )
        # speed: the region is stretched as with the mouse, twice as long. The hand moved with the sound
        # clicks without a marker: REAPER is up to 1 % of the piece off between two markers at
        # another speed. Quantised in the sound of REAPER: in the precise one a click behind a piece
        # of 2.5 times its length is heard twice
        both(
            "half the speed",
            'r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),"D_PLAYRATE",.5) r.SetMediaItemInfo_Value(it,"D_LENGTH",8)',
            [10 + (t - 10) * 2 for t in W],
            after=[11, 12, 12.62, 13, 14, 14.84, 16, 17],
            before=0.013,
            s='{quantize=true,leave=0,sound="default"}',
        )
        both(
            "copied",
            'r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.Main_OnCommand(41295,0) it=I(2) assert(V(it,"D_POSITION")==14)',
            [t + 4 for t in W],
            after=[t + 4 for t in Z],
        )
        # another tempo: the region belongs to the beats, REAPER scales its markers
        both(
            "the tempo changes from 120 to 90",
            'r.GetSetProjectInfo(0,"PROJECT_TIMEBASE",1,true) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"C_BEATATTACHMODE",1) r.SetCurrentBPM(0,90,true) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"C_BEATATTACHMODE",-1)',
            [t * 4 / 3 for t in W],
            after=[t * 4 / 3 for t in Z],
            before=0.008,
        )
        # and back to the base: as a region that never was flexed
        a = f.L(
            HAND % ""
            + 'r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"C_BEATATTACHMODE",1) local n=new{track=1,pos=20} r.SetCurrentBPM(0,90,true) r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"C_BEATATTACHMODE",-1) local d=F.read{it} F.clear(d) local k=r.GetActiveTake(it) return marks(k).."|"..r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE").." "..r.GetMediaItemTakeInfo_Value(r.GetActiveTake(n),"D_PLAYRATE").." "..r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS").."|"..str(hear(it))'
        ).split("|")
        T.check(
            "cleared after a tempo change: no markers, the speed of a region that never was flexed",
            a[0] == ""
            and abs(nums(a[1])[0] - 0.75) < 1e-9
            and abs(nums(a[1])[1] - 0.75) < 1e-9
            and nums(a[1])[2] == 0,
            a,
        )
        f.near("  and it sounds like one", a[2], [t * 4 / 3 for t in B], 0.003)
        # the same, trimmed after the tempo change: against a twin that never was flexed
        a = f.L(
            HAND % ""
            + 'local t=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(t,"C_BEATATTACHMODE",1) local n=new{track=1,pos=20} r.SetCurrentBPM(0,90,true) r.SetMediaTrackInfo_Value(t,"C_BEATATTACHMODE",-1) local o={} for i,x in ipairs{it,n} do local p=V(x,"D_POSITION") r.BR_SetItemEdges(x,p+.6,p+4) if i==1 then local d=F.read{x} assert(not d.foreign) F.clear(d) end local k=r.GetActiveTake(x) o[i]=marks(k).." "..r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE").." "..r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS") end return table.concat(o,"|")'
        ).split("|")
        x, y = nums(a[0]), nums(a[1])
        T.check(
            "trimmed after a tempo change, then cleared: like a twin that never was flexed",
            len(x) == len(y) == 2
            and abs(x[0] - y[0]) < 1e-9
            and abs(x[1] - y[1]) < 1e-7
            and abs(y[1] - 0.45) < 1e-7,
            a,
        )
        # split: between two clicks of which one was moved, and in the middle of a stretched part
        for at in (11.4, 12.2, 12.44):
            a = f.L(
                AGAIN
                + HAND % ""
                + f'local j=r.SplitMediaItem(it,{at}) local x,y=hear(it),hear(j) local n=again(it)..again(j) local x2,y2=hear(it),hear(j) local z={{quantize=true,leave=0}} again(it,z) local x3,y3=hear(it),hear(j) again(j,z) return str(x).." "..str(y).."|"..n.."|"..str(x2).." "..str(y2).."|"..str(x3).."|"..str(y3).."|"..str(hear(j))'
            ).split("|")
            c = sum(t < at for t in W)
            f.near(f"split at {at}: both sound as before", a[0], W)
            T.check("  nothing to write in either", a[1] == "truefalsetruefalse", a[1])
            f.near("  still", a[2], W)
            f.near("  the left one quantised", a[3], Z[:c])
            f.near("  the right one not touched by that", a[4], W[c:])
            f.near("  then the right one", a[5], Z[c:])
        # the two halves must fit at the cut: the source at the end of the left one is the source at
        # the beginning of the right one, also after each was changed
        a = nums(
            f.L(
                AGAIN
                + HAND % ""
                + """local j=r.SplitMediaItem(it,12.2) local function at(i,p) local d=F.read{i} local m=d.members[1] return F.test.source_at(m.now,m.start,p) end local a,b=at(it,2.2),at(j,0) again(it,{quantize=true,leave=0}) again(j,{quantize=true,leave=0,strength=60}) return a.." "..b.." "..at(it,2.2).." "..at(j,0)"""
            )
        )
        T.check(
            "no gap at the cut, before and after both halves were changed",
            max(a) - min(a) < 1e-6 and abs(a[0] - 2.2) > 0.005,
            a,
        )
        a = f.L(
            AGAIN
            + HAND % ""
            + 'local j=r.SplitMediaItem(it,12.2) again(it,{on=false}) local x=hear(it) again(it,{on=true}) return str(x).."|"..str(hear(it)).."|"..str(hear(j))'
        ).split("|")
        f.near("one half off: as recorded", a[0], [t for t in B if t < 12.2])
        f.near("  and on again", a[1], [t for t in W if t < 12.2])
        f.near("  the other half as it was", a[2], [t for t in W if t > 12.2])
        # off, trimmed, moved in its loop, on again: the hand is still at its click
        a = f.L(
            AGAIN
            + HAND % "loop=true"
            + 'again(it,{on=false}) r.BR_SetItemEdges(it,10.8,14) local x=hear(it) again(it,{on=true}) return str(x).."|"..str(hear(it))'
        ).split("|")
        f.near("off, then trimmed", a[0], B[1:])
        f.near("  on again: the hand is still at its click", a[1], W[1:])
        a = f.L(
            HAND % ""
            + 'r.BR_SetItemEdges(it,11.4,14) local d=F.read{it} F.clear(d) local k=r.GetActiveTake(it) return marks(k).."|"..r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS").."|"..str(hear(it))'
        ).split("|")
        T.check(
            "trimmed, then cleared: no markers, and the start in the source is that of a trimmed region",
            a[0] == "" and abs(float(a[1]) - 1.4) < 1e-7,
            a,
        )
        f.near("  each click where it was recorded", a[2], B[3:])


# sets: which regions belong together, and that each of them knows its own part
# --------------------------------------------
SETS = """local function at(it,T) local k=r.GetActiveTake(it) local m={} for i=0,r.GetTakeNumStretchMarkers(k)-1 do local _,p,s=r.GetTakeStretchMarker(k,i) m[#m+1]={p,s,r.GetTakeStretchMarkerSlope(k,i)} end table.sort(m,function(a,b) return a[1]<b[1] end) return F.test.source_at(m,r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS"),(T-V(it,"D_POSITION"))*r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE")) end
local function last(it) return V(it,"D_POSITION")+V(it,"D_LENGTH") end local function all() local o={} for i=1,r.CountMediaItems(0) do o[i]=I(i) end return o end
-- what the ears hear: each microphone its own hits, of those at one place the loudest
local function ears(doc,G,mic) local l={} for _,m in ipairs(doc.members) do for _,h in ipairs(F.hits(doc,m,mic and mic(m) or G)) do l[#l+1]={t=h.t,v=h.v,l=h.l} end end table.sort(l,function(a,b) if a.t~=b.t then return a.t<b.t end return a.v>b.v end) local o={} for _,h in ipairs(l) do local p=o[#o] if p and h.t-p.t<.002 then p.v=math.max(p.v,h.v) p.l=p.l and h.l and math.max(p.l,h.l) or p.l or h.l else o[#o+1]=h end end return o end
local function names(sets) local n,o={},{} for i=1,r.CountMediaItems(0) do n[I(i)]=i end for i,s in ipairs(sets) do local l={} for j,it in ipairs(s) do l[j]=tostring(n[it]) end o[i]=table.concat(l,"+") end return table.concat(o," ") end
local function whole(it,G,mic) local doc=F.read(F.sets and F.sets{it}[1] or {it}) return doc,F.plan(doc,ears(doc,G,mic)) end
"""


def sets(T):
    with Flex(T) as f:
        clicks(f.r.dir + "/l.wav", [], 24.0)
        L = lambda code, timeout=100: f.L(SETS + code, timeout)

        def group(what, code, want, pick="all()"):
            a = L(f"wipe() map() {code} return names(F.sets({pick}))")
            T.check("sets: " + what, a == want, a + " instead of " + want)

        group("three microphones", "new{} new{track=2} new{track=3,pos=11,len=1}", "1+2+3")
        group("neighbours on one track, touching", "new{} new{pos=14}", "1 2")
        group("  with a crossfade of .3 s", "new{} new{pos=13.7}", "1 2")
        group("a duplicate whose beginning is rounded", "new{} new{pos=13.9999999}", "1 2")
        group(
            "on two tracks, one after the other, .05 s in common",
            "new{} new{track=2,pos=13.95}",
            "1 2",
        )
        group("  .1 s in common is no overlap yet", "new{} new{track=2,pos=13.9}", "1 2")
        group("  .15 s in common", "new{} new{track=2,pos=13.85}", "1+2")
        group(
            "a region of .06 s, half of it over the other",
            "new{} new{track=2,pos=13.97,len=.06}",
            "1+2",
        )
        group("  a third of it", "new{} new{track=2,pos=13.98,len=.06}", "1 2")
        group(
            "one microphone cut in two, the other not",
            "new{} new{track=2,len=2} new{track=2,pos=12,off=2,len=2}",
            "1+2+3",
        )
        group(
            "through others",
            "new{len=2} new{track=2,pos=11.5,len=2} new{track=1,pos=13,len=2} new{track=3,pos=14.5,len=2} new{track=3,pos=17,len=1}",
            "1+2+3+4 5",
        )
        group(
            "in the order of the selection",
            "new{} new{track=2} new{pos=16} new{track=2,pos=16}",
            "4+2 1+3",
            "{I(4),I(1),I(3),I(2),I(4)}",
        )
        group(
            "two sets that lie apart",
            "new{} new{track=2} new{pos=15} new{track=2,pos=15}",
            "1+3 2+4",
            "{I(1),I(2),I(3),I(4)}",
        )
        a = L(
            'wipe() new{} new{track=2} local e=r.AddMediaItemToTrack(r.GetTrack(0,0)) r.SetMediaItemInfo_Value(e,"D_POSITION",10) r.SetMediaItemInfo_Value(e,"D_LENGTH",4) r.CreateNewMIDIItemInProj(r.GetTrack(0,1),10,14) local s,why=F.sets(all()) local n,w=F.sets{e} return #s.." "..#s[1].." "..tostring(why).."|"..#n.." "..tostring(w).."|"..#F.sets{}'
        ).split("|")
        T.check(
            "sets: empty and MIDI regions are left out, with the reason",
            a[0].startswith("1 2 This") and a[1] == "0 This region is empty." and a[2] == "0",
            a,
        )
        # the review: Kick and Snare 4 s, Room 1 s of it, Room selected first and one hit dragged
        K = """local G=heard_hits() local a,b,c=new{},new{track=2},new{track=3,pos=12,off=2,len=.97} local function go(l,set,move) local doc=F.read(l) for k,v in pairs(set or {}) do doc.set[k]=v end local p=F.plan(doc,ears(doc,G)) if move then F.move(doc,p,index(p,move[1]),move[2]) p=F.plan(doc,ears(doc,G)) end assert(F.write(doc,p)) return doc,p end local function heard() return str(hear(a)).."/"..str(hear(b)).."/"..str(hear(c)) end wipe() a,b,c=new{},new{track=2},new{track=3,pos=12,off=2,len=.97} """
        ON = [10.5, 11, 11.25, 11.5, 12, 12.5, 13, 13.5]

        def three(what, got, want):
            x = [nums(v) for v in got.split("/")]
            f.near(what, x[0], want)
            f.near("  the second one too", x[1], want)
            f.near("  and the short one", x[2], [t for t in want if 12 <= t < 13])

        for order in ("a,b,c", "c,a,b"):
            a = L(
                K
                + f'go({{{order}}},Q) local x=heard() local doc=go({{c,b,a}},nil,{{12.49,12.42}}) return x.."|"..heard().."|"..doc.pos.." "..doc.stop'
            ).split("|")
            three(f"one plan for all, selected as {order}", a[0], ON)
            three(
                "  the short one leads and a hit is dragged: the others keep all theirs",
                a[1],
                [*ON[:5], 12.42, *ON[6:]],
            )
            T.check("  the document is as long as all together", nums(a[2]) == [10, 14], a[2])
        a = L(
            K
            + """go({a,b,c},Q,{12.49,12.42}) local o={} for _,l in ipairs{{a,b,c},{c,b,a},{b,a,c},{c},{a},{b}} do local doc=F.read(l) local p=F.plan(doc,ears(doc,G)) local n={} for i,q in ipairs(p.points) do n[i]=string.format("%.5f>%.5f%s",q.t0,q.t1,q.how) end o[#o+1]=string.format("%s %s %s %s %s",tostring(doc.foreign),tostring(doc.mixed),tostring(F.same(doc,p)),#l==3 and #doc.hand.." "..table.concat(n," ") or "",tostring(F.write(doc,p))) end return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "the same document whichever is selected first",
            a[0] == a[1] == a[2] and a[0].startswith("false false true 1 10."),
            a[:3],
        )
        T.check(
            "each one alone sounds as it should",
            all(x == "false false true  false" for x in a[3:]),
            a[3:],
        )
        # one microphone hears a hit that the others do not hear: the one that is alone later still knows it
        a = L(
            K
            + """local function mic(m) return m.it==a and heard_hits() or heard_hits({.52,2.49}) end local doc=F.read{a,b,c} doc.set.quantize=true doc.set.leave=0 F.write(doc,F.plan(doc,ears(doc,G,mic))) r.DeleteTrackMediaItem(r.GetMediaItemTrack(a),a) local s=F.sets{b} local d=F.read(s[1]) local p=F.plan(d,ears(d,G,mic)) return #s[1].." "..tostring(F.same(d,p)).." "..#p.points.."|"..str(hear(b))"""
        ).split("|")
        T.check(
            "the one with most of the hits was deleted: the others still have all",
            a[0] == "2 true 8",
            a[0],
        )
        f.near("  and sound so", a[1], ON)
        # H: what was flexed together comes in by itself
        a = L(
            K
            + """go({a,b,c},Q) local o={} local function say(l) local s=F.sets(l) o[#o+1]=names(s)..":"..(s[1].added and #s[1].added or "-") end say{b} say{c} say{b,a} local d=new{track=4} say{b} say{b,d} say{d}
          r.SetMediaItemInfo_Value(c,"D_POSITION",13) say{b} say{c} r.SetMediaItemInfo_Value(c,"D_POSITION",12) r.SetMediaItemInfo_Value(c,"D_POSITION",12.01) say{b} r.SetMediaItemInfo_Value(c,"D_POSITION",12)
          r.DeleteTakeStretchMarkers(r.GetActiveTake(c),0,99) r.Undo_OnStateChange("x") say{b} r.DeleteTrackMediaItem(r.GetMediaItemTrack(c),c) say{b} return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "one selected: the others come in by themselves, a region that was never with them does not",
            a[:6] == ["2+1+3:2", "3+1+2:2", "2+1+3:1", "2+1+3:2", "2+4+1+3:2", "4:0"],
            a[:6],
        )
        T.check(
            "  one that was moved away is on its own, 10 ms are not away",
            a[6:9] == ["2+1:1", "3:0", "2+1+3:2"],
            a[6:9],
        )
        T.check(
            "  one without any marker of Flex, one that was deleted",
            a[9:] == ["2+1:1", "2+1:1"],
            a[9:],
        )
        a = L(
            K
            + """go({a,b,c},Q) r.SelectAllMediaItems(0,true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.SetEditCurPos(20,false,false) r.Main_OnCommand(40698,0) r.Main_OnCommand(42398,0) local n=r.CountMediaItems(0) local far for i=1,n do if V(I(i),"D_POSITION")>=20 then far=far or I(i) end end local s=F.sets{far} local ok=true for _,it in ipairs(s[1]) do ok=ok and V(it,"D_POSITION")>=20 end
          local x=#F.sets{a}[1] local j=r.SplitMediaItem(a,12.5) r.SplitMediaItem(b,12.5) r.SplitMediaItem(c,12.5) local s1,s2=F.sets{a}[1],F.sets{j}[1] local right=true for _,it in ipairs(s2) do right=right and V(it,"D_POSITION")==12.5 end return n.." "..#s.." "..#s[1].." "..tostring(ok).." "..x.." "..#s1.." "..#s2.." "..tostring(right)"""
        )
        T.check(
            "a copy of a set is a set of its own, so are the two halves of a split one",
            a == "6 1 3 true 3 3 3 true",
            a,
        )
        # the alternative of one track is duplicated: now its region is a copy, the original is hidden
        a = L(
            K
            + f"""go({{a,b,c}},Q) r.SetOnlyTrackSelected(r.GetTrack(0,0)) local core=dofile([[{ROOT}/scripts/reapertino_core.lua]]) core.alternative("duplicate") r.UpdateTimeline()
          local seen,hidden for i=0,1 do local it=r.GetTrackMediaItem(r.GetTrack(0,0),i) if V(it,"C_LANEPLAYS")<0 then hidden=it else seen=it end end
          local function has(s,it) for _,x in ipairs(s[1]) do if x==it then return true end end return false end local o={{}}
          for _,it in ipairs{{b,seen}} do local s=F.sets{{it}} o[#o+1]=#s[1].." "..tostring(has(s,seen)).." "..tostring(has(s,hidden)) end
          core.alternative("activate",1) r.UpdateTimeline() local s=F.sets{{b}} o[#o+1]=#s[1].." "..tostring(has(s,seen)).." "..tostring(has(s,hidden)) core.alternative("activate",2) r.UpdateTimeline()
          local before=marks(r.GetActiveTake(hidden)) go(F.sets{{b}}[1],{{strength=50}}) o[4]=tostring(marks(r.GetActiveTake(seen))==marks(r.GetActiveTake(b))) o[5]=tostring(marks(r.GetActiveTake(hidden))==before)
          r.DeleteTrack(r.GetTrack(0,0)) return table.concat(o,"|")"""
        )
        T.check(
            "an alternative that is not shown: the region that is seen goes with the others",
            a == "3 true false|3 true false|3 false true|true|true",
            a,
        )
        a = L(
            K
            + """go({a,b,c},Q) r.Undo_OnStateChange("x") local s=F.sets{b} local again=F.sets{b}==s local other=F.sets{a}==s s=F.sets{b} r.SetMediaItemInfo_Value(b,"D_LENGTH",3) local len=F.sets{b}==s s=F.sets{b} r.SetMediaItemInfo_Value(c,"D_POSITION",16) r.Undo_OnStateChange("y") local moved=F.sets{b}==s s=F.sets{b} local d=F.read(s[1]) d.set.strength=50 F.write(d,F.plan(d,ears(d,G))) return table.concat({tostring(again),tostring(other),tostring(len),tostring(moved),tostring(F.sets{b}==s)}," ")"""
        )
        T.check(
            "nothing changed: the very same list again, and only then",
            a == "true false false false false",
            a,
        )
        a = L(
            K
            + """go({a,b,c},Q) r.SetMediaItemInfo_Value(a,"C_LOCK",1) local d=F.read(F.sets{b}[1]) local o=tostring((F.blocked(d))).."|"..d.added d=F.read{b,a} o=o.."|"..tostring((F.blocked(d))) r.SetMediaItemInfo_Value(a,"C_LOCK",0) d=F.read(F.sets{b}[1]) o=o.."|"..tostring((F.blocked(d)))
          r.SetOnlyTrackSelected(r.GetMediaItemTrack(a)) r.Main_OnCommand(41223,0) local s=F.sets{b}[1] d=F.read(s) o=o.."|"..#s.." "..tostring((F.blocked(d))).."|"..tostring((F.write(d,F.plan(d,ears(d,G))))) r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.Main_OnCommand(41644,0) s=F.sets{b}[1] return o.."|"..#s.." "..tostring((F.blocked(F.read(s))))"""
        ).split("|")
        T.check(
            "a locked one that came in blocks all, with a sentence",
            a[:4]
            == [
                "A region that was flexed together with this one is locked. Unlock it first.",
                "2",
                "One of these regions is locked. Unlock it first.",
                "nil",
            ],
            a[:4],
        )
        T.check(
            "  and one on a frozen track",
            a[4:]
            == [
                "2 A track that was flexed together with this one is frozen. Unfreeze it first.",
                "false",
                "3 nil",
            ],
            a[4:],
        )
        a = L(
            K
            + """go({a,b,c},Q) local k=r.GetActiveTake(a) local _,p,s=r.GetTakeStretchMarker(k,3) r.SetTakeStretchMarker(k,3,p+.02,s) r.Undo_OnStateChange("x") local s1=F.sets{b}[1] local d=F.read(s1) return #s1..tostring(d.foreign)..d.added"""
        )
        T.check(
            "one whose markers somebody has changed comes in too, so all stay in phase",
            a == "3true2",
            a,
        )
        a = L(
            """wipe() local l={} for t=1,20 do for i=0,49 do l[#l+1]=new{track=t,pos=10+i*4,file="l"} end end local first={} for t=1,20 do first[t]=l[(t-1)*50+1] end local doc=F.read(first) doc.set.quantize=true local G={} for i=1,60 do G[i]={s=i*.06+.01*(i%3),v=.5} end F.write(doc,F.plan(doc,ears(doc,G))) r.Undo_OnStateChange("x") local best,again=9,9 for i=1,8 do r.Undo_OnStateChange("x") local t=r.time_precise() local s=F.sets{first[7]} best=math.min(best,r.time_precise()-t) assert(#s==1 and #s[1]==20) t=r.time_precise() for k=1,100 do F.sets{first[7]} end again=math.min(again,(r.time_precise()-t)/100) end return best*1000 .." "..again*1000""",
            100,
        )
        v = nums(a)
        T.check(
            f"20 of 1000 regions found in {v[0]:.1f} ms, asked again {v[1] * 1000:.0f} microseconds",
            v[0] < 30 and v[1] < 0.2,
            a,
        )


# changes: what REAPER and the user do to the markers meanwhile
# --------------------------------------------------------------
def changes(T):
    with Flex(T) as f:
        clicks(f.r.dir + "/l.wav", [], 24.0)
        S = (
            SETS
            + """local G=heard_hits() local function sel(...) r.SelectAllMediaItems(0,false) for _,it in ipairs{...} do r.SetMediaItemSelected(it,true) end end
          -- a region and its twin that is never flexed
          local function pair(o,p) o=o or {} o.track=1 local a=new(o) o.track=2 local b=new(o) return a,b end local function put(it,set,move) local doc=F.read{it} if not doc then error("cannot be read") end for k,v in pairs(set or {}) do doc.set[k]=v end local p=F.plan(doc,ears(doc,G)) if move then F.move(doc,p,index(p,move[1]),move[2]) p=F.plan(doc,ears(doc,G)) end local ok=F.write(doc,p) return ok end
          local function state(it) local doc=F.read{it} if not doc then return "unreadable" end local p=F.plan(doc,ears(doc,G)) return tostring(doc.foreign)..tostring(doc.set.quantize)..tostring(F.same(doc,p))..tostring(F.write(doc,p)) end
          local function clear(it) local doc=F.read{it} return tostring(F.clear(doc)) end local function rate(it) return r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"D_PLAYRATE") end
          -- the greatest difference of two regions that should sound the same
          local function apart(a,b) local w=0 for i=0,200 do local t=V(a,"D_POSITION")+V(a,"D_LENGTH")*i/200 w=math.max(w,math.abs(at(a,t)-at(b,t))) end return w end
          local function bpm(v) r.SetCurrentBPM(0,v,true) r.UpdateTimeline() end wipe() map() """
        )
        OK = "falsetruetruefalse"
        # another tempo after a cut: REAPER puts a marker at each edge that has none
        for what, code in (
            (
                "split",
                "local c=r.SplitMediaItem(a,12.1) local d=r.SplitMediaItem(b,12.1) L={{a,b},{c,d}}",
            ),
            (
                "trimmed on both sides",
                "for _,x in ipairs{a,b} do r.BR_SetItemEdges(x,10.7,13.3) end",
            ),
            (
                "split and trimmed",
                "local c=r.SplitMediaItem(a,12.1) local d=r.SplitMediaItem(b,12.1) for _,x in ipairs{c,d} do r.BR_SetItemEdges(x,12.3,13.9) end L={{a,b},{c,d}}",
            ),
        ):
            a = f.L(
                S
                + f"""local a,b=pair() put(a,Q,{{12.49,12.43}}) local L={{{{a,b}}}} {code} local n=r.GetTakeNumStretchMarkers(r.GetActiveTake(a)) local o={{}} bpm(110) o[1]=tostring(r.GetTakeNumStretchMarkers(r.GetActiveTake(a))-n) for _,p in ipairs(L) do o[#o+1]=state(p[1]) end bpm(120) for _,p in ipairs(L) do o[#o+1]=state(p[1]) end bpm(143) for _,p in ipairs(L) do o[#o+1]=state(p[1]) end
              for _,p in ipairs(L) do o[#o+1]=clear(p[1]) o[#o+1]=marks(r.GetActiveTake(p[1])).."!"..math.abs(rate(p[1])-rate(p[2])).." "..apart(p[1],p[2]) end return table.concat(o,"|")"""
            ).split("|")
            k = 2 if "split" in what else 1
            T.check(
                f"{what}, then two other tempos: REAPER adds {a[0]} markers, still ours, nothing to write",
                int(a[0]) > 0 and a[1 : 1 + 3 * k] == [OK] * 3 * k,
                a,
            )
            T.check(
                "  removed: as a twin that never was flexed",
                all(x == "true" for x in a[1 + 3 * k :: 2])
                and all(x.startswith("!") and max(nums(x[1:])) < 2e-6 for x in a[2 + 3 * k :: 2]),
                a[1 + 3 * k :],
            )
        # the tempo changes in the middle of the region
        for auto in (0, 1):
            a = f.L(
                S
                + f"""local a,b=pair() for _,x in ipairs{{a,b}} do r.SetMediaItemInfo_Value(x,"C_AUTOSTRETCH",{auto}) end put(a,Q,{{12.49,12.43}}) local w=hear(a) r.SetTempoTimeSigMarker(0,-1,12.1,-1,-1,110,0,0,false) r.UpdateTimeline() local q={{}} for i,t in ipairs(w) do q[i]=t<=12.1 and t or 12.1+(t-12.1)*120/110 end local s,h=state(a),hear(a) local n=put(a,{{strength=60}}) put(a,{{strength=100}}) local h2=hear(a) local z=state(a) clear(a) return s.."|"..str(h).."|"..str(q).."|"..tostring(n).."|"..str(h2).."|"..z.."|"..marks(r.GetActiveTake(a)).."!"..rate(a).." "..rate(b).." "..apart(a,b)"""
            ).split("|")
            what = "the tempo changes in the middle" + (", auto-stretch" if auto else "")
            T.check(what + ": still ours, nothing to write", a[0] == OK, a[0])
            f.near("  the clicks stay on their beats", a[1], nums(a[2]), 0.0015)
            T.check("  the next step writes", a[3] == "true" and a[5] == OK, a)
            f.near("  and back to 100 %: again on their beats", a[4], nums(a[2]), 0.0015)
            v = nums(a[6].split("!")[1])
            T.check(
                "  removed: as a twin that never was flexed",
                (auto or a[6][0] == "!" and abs(v[0] - v[1]) < 1e-6)
                and v[2] < (0.0005 if auto else 2e-5),
                a[6],
            )
        # markers that somebody else has changed. Remove Flex means: as before Flex ever touched it
        a = f.L(
            S
            + """local a,b=pair{off=.2,len=3.5} put(a,Q) local k=r.GetActiveTake(a) local _,p,s=r.GetTakeStretchMarker(k,3) r.SetTakeStretchMarker(k,3,p+.02,s) local h=hear(a) local o={state(a)} o[2]=tostring(put(a,{strength=50},{12.29,12.33})) o[3]=str(h) o[4]=str(hear(a)) o[5]=state(a) local c=r.SplitMediaItem(a,11.9) local d=r.SplitMediaItem(b,11.9) o[6]=state(a) o[7]=state(c) k=r.GetActiveTake(c) _,p,s=r.GetTakeStretchMarker(k,r.GetTakeNumStretchMarkers(k)-2) r.SetTakeStretchMarker(k,r.GetTakeNumStretchMarkers(k)-2,p-.015,s) o[8]=state(c) put(c,{quantize=true}) o[9]=state(c) bpm(97) o[10]=state(c)
          for i,p in ipairs{{a,b},{c,d}} do o[#o+1]=clear(p[1]) o[#o+1]=marks(r.GetActiveTake(p[1])).."!"..math.abs(rate(p[1])-rate(p[2])).." "..apart(p[1],p[2]) end return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "a marker moved by somebody else is noticed",
            a[0] == "truefalsetruefalse"
            and a[1] == "true"
            and a[4].startswith("false")
            and a[4].endswith("truefalse"),
            a,
        )
        T.check(
            "  after a split, a second foreign change and another tempo",
            a[5].startswith("false")
            and a[6].startswith("false")
            and a[7] == "truefalsetruefalse"
            and a[8] == a[9] == OK,
            a[5:10],
        )
        T.check(
            "  removed: the original from before Flex, not the one with the foreign marker",
            a[10] == a[12] == "true"
            and all(x.startswith("!") and max(nums(x[1:])) < 2e-5 for x in (a[11], a[13])),
            a[10:],
        )
        a = f.L(
            S
            + """local a,b=pair{marks={{0,0},{1.5,1.6,.2},{4,4}}} put(a,Q) local k=r.GetActiveTake(a) local _,p,s=r.GetTakeStretchMarker(k,3) r.SetTakeStretchMarker(k,3,p+.02,s) local o=state(a) local x=clear(a) o=o.."|"..x.."|"..marks(k).."|"..marks(r.GetActiveTake(b)) -- removed at once, nothing written in between
          wipe() a,b=pair() put(a,Q) k=r.GetActiveTake(a) r.DeleteTakeStretchMarkers(k,0,99) for _,q in ipairs{{0,0},{1,1.35},{4,4}} do r.SetTakeStretchMarker(k,-1,q[1],q[2]) end o=o.."|"..state(a) x=clear(a) o=o.."|"..x.."|"..marks(k).."|"..memo(k)
          wipe() a,b=pair{off=.1,len=3.7} put(a,Q,{12.39,12.33}) sel(a,b) r.Main_OnCommand(41051,0) o=o.."|"..state(a) x=clear(a) return o.."|"..x.." "..#marks(r.GetActiveTake(a)).."|"..apart(a,b)"""
        ).split("|")
        T.check(
            "its own markers from before Flex come back, whatever happened to those of Flex",
            a[0] == "truefalsetruefalse" and a[1] == "true" and a[2] == a[3],
            a[:4],
        )
        T.check(
            "all markers of Flex are gone and others stand there: those stay, only the memory goes",
            a[4] == "truefalsetruefalse"
            and a[5] == "true"
            and a[6] == "0.000000<0.000000/0.0000 1.000000<1.350000/0.0000 4.000000<4.000000/0.0000"
            and a[7] == "",
            a[4:8],
        )
        T.check(
            "played backwards after Flex, then removed: as a twin that was only turned",
            a[8].startswith("truefalse") and a[9] == "true 0" and float(a[10]) < 2e-5,
            a[8:],
        )
        # the same marker twice, as REAPER leaves it after auto-stretch; markers that are harmless; really backwards
        a = f.L(
            S
            + """local function try(m,len) wipe() local a=new{marks=m,len=len} local d,why=F.read{a} if not d then return why end local h=hear(a) local n=put(a,Q) local z=state(a) clear(a) local w=0 for i,t in ipairs(hear(a)) do w=math.max(w,math.abs(t-(h[i] or 99))) end return #d.members[1].base..tostring(n)..z..string.format(" %.6f",w) end
          return table.concat({try{{0,0},{2,2.1},{4,4},{4,4}},try{{0,0},{0,0},{2,2.1},{2,2.1},{4,4}},try({{0,0},{2,2.1},{3,3},{3.5,2.5},{4,4}},2.9),try{{0,0},{2,2.1},{2.5,1.5},{4,4}},try({{0,3},{3,1}},2)},"|")"""
        ).split("|")
        T.check(
            "the same marker twice: like one",
            a[0] == "3truefalsetruetruefalse 0.000000" and a[1] == a[0],
            a[:2],
        )
        T.check(
            "a marker that would play backwards behind the region harms nobody",
            a[2].endswith("truefalsetruetruefalse 0.000000"),
            a[2],
        )
        T.check(
            "really backwards: refused, with a sentence",
            all("backwards" in x for x in a[3:]),
            a[3:],
        )
        a = f.L(
            S
            + """local a=new{} r.SetMediaItemInfo_Value(a,"C_AUTOSTRETCH",1) r.SetTempoTimeSigMarker(0,-1,12.1,-1,-1,110,0,0,false) r.UpdateTimeline() local n=r.GetTakeNumStretchMarkers(r.GetActiveTake(a)) return n.." "..tostring(put(a,Q)).." "..state(a)"""
        ).split()
        T.check(
            "a region that REAPER has auto-stretched can be flexed",
            int(a[0]) > 2 and a[1:] == ["true", OK],
            a,
        )
        a = f.L(
            S
            + """local a=new{} r.SetMediaItemInfo_Value(a,"C_AUTOSTRETCH",1) put(a,Q) r.SetTempoTimeSigMarker(0,-1,12.1,-1,-1,110,0,0,false) r.UpdateTimeline() local k=r.GetActiveTake(a) r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","",true) local n=r.GetTakeNumStretchMarkers(k) local _,p=r.GetTakeStretchMarker(k,n-1) local _,q=r.GetTakeStretchMarker(k,n-2) r.BR_SetItemEdges(a,10,last(a)+.3) local h=hear(a) local d,why=F.read{a} local x=marks(k):find("nan") and "nan" or "" x=x.."|"..tostring(p-q<1e-9).."|"..tostring(why).."|"..(d and #d.members[1].base-n or "").."|"..tostring(d and F.blocked(d)).."|"..tostring(d and put(a,Q)) return x.."|"..state(a).."|"..tostring(marks(k):find("nan"))"""
        ).split("|")
        T.check(
            "REAPER itself has left the same marker twice, and one without a place when the region was pulled out",
            a[:2] == ["nan", "true"],
            a,
        )
        T.check(
            "  flexed all the same, and then all is in order",
            a[2:] == ["nil", "-1", "nil", "true", OK, "nil"],
            a,
        )
        a = f.L(
            S
            + """local a=new{len=3.98} r.SetMediaItemInfo_Value(a,"C_AUTOSTRETCH",1) put(a,Q) r.SetTempoTimeSigMarker(0,-1,12.1,-1,-1,110,0,0,false) r.UpdateTimeline() local k=r.GetActiveTake(a) r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","",true) local n=r.GetTakeNumStretchMarkers(k) local _,p=r.GetTakeStretchMarker(k,n-1) local _,q=r.GetTakeStretchMarker(k,n-2) r.SetMediaItemInfo_Value(a,"D_LENGTH",p+.5) local _,why=F.read{a} return tostring(p-q<1e-9).." "..tostring(why).." "..tostring(put(a,Q))"""
        )
        T.check("  or in the middle of a region that somebody made longer", a == "true nil true", a)
        # a memory of the first version, without tempo, hits and id
        a = f.L(
            S
            + """local a,b=pair() put(a,Q,{12.49,12.43}) local k=r.GetActiveTake(a) local s,n=memo(k),0 s=s:gsub("|",function() n=n+1 return n>6 and "#" or "|" end):gsub("#.*",""):gsub("gap=[^;]*;",""):gsub(";id=.*","") r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex",(s:gsub(";$","")),true) local x=state(a) bpm(110) x=x.." "..state(a).." "..#F.sets{a}[1] clear(a) return x.." "..apart(a,b)"""
        ).split()
        T.check(
            "a memory of the first version is still understood",
            a[:3] == [OK, OK, "1"] and float(a[3]) < 1e-5,
            a,
        )
        # a hit right behind the beginning wants to a line before it: it is held by the edge, and
        # also by the old edge when that was pulled out
        a = f.L(
            S
            + """G={{s=2.05,v=1},{s=3.03,v=1}} local a=new{file="l",pos=10.03,off=2.03,len=3} put(a,Q) local function first() local d=F.read{a} return string.format("%.4f ",F.plan(d,ears(d,G)).points[1].t1) end local x=first() r.BR_SetItemEdges(a,9.5,13.03) x=x..first()..state(a).." "..tostring(put(a,{strength=99})).." "..first() put(a,nil,{10.05,9.98}) return x..first()"""
        ).split()
        T.check(
            "the old edge holds as the edge did, only the hand gets by",
            a[0] == a[1] == "10.0400"
            and a[2] == OK
            and a[3] == "true"
            and a[4] == "10.0400"
            and a[5] == "9.9800",
            a,
        )
        # pulled to more than twice its length by hand, then a tempo that is slower than half, then
        # a piece is cut out of it: longer than Flex itself would make it
        a = f.L(
            S
            + """local a,b=pair() for _,x in ipairs{{13.51,13.87},{13.02,13.73},{12.49,13.59},{12.03,13.45},{11.47,11.3}} do put(a,nil,x) end r.SetTempoTimeSigMarker(0,-1,12,-1,-1,55,0,0,false) r.UpdateTimeline() local j=r.SplitMediaItem(a,12.1) local k=r.SplitMediaItem(j,12.5) local d=F.read{j} local m=K(1) return ((d.stop-d.pos)/(d.edges[3]-d.edges[1])).." "..state(j).." "..d.edges[1].." "..d.edges[3]"""
        ).split()
        T.check(
            "a piece that the tempo has stretched beyond the limits of Flex stays as it is",
            float(a[0]) > 4 and a[1] == "falsefalsetruefalse",
            a,
        )
        # a hit that comes to light 20 ms behind the old edge, on which a line lies: it gets there,
        # at the beginning too, and what was there before stays where it is
        a = f.L(
            S
            + """G={{s=1.98,v=1},{s=2.52,v=1},{s=3.47,v=1},{s=4.02,v=1},{s=4.3,v=1}} local a=new{file="l",pos=10,off=2,len=2} put(a,Q) local function all() local d=F.read{a} local o={} for i,p in ipairs(F.plan(d,ears(d,G)).points) do o[i]=string.format("%.4f",p.t1) end return table.concat(o," ") end local o={all(),state(a)} r.BR_SetItemEdges(a,9.6,12.5) o[3]=state(a) o[4]=all() o[5]=state(a) o[6]=F.test.place_of(F.read{a}.members[1].now,0,3.47)+9.6 r.BR_SetItemEdges(a,9.4,12.7) o[7]=state(a) o[8]=all() return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "a new hit right behind the old edge gets to its line",
            a[:6]
            == [
                "10.5000 11.5000",
                OK,
                "falsetruefalsetrue",
                "10.0000 10.5000 11.5000 12.0000 12.2500",
                OK,
                "11.5",
            ]
            and a[6:] == [OK, a[3]],
            a,
        )
        # REAPER's own locking
        a = f.L(
            S
            + """local a=new{} local o={} local function on(id,v) if (r.GetToggleCommandState(id)==1)~=v then r.Main_OnCommand(id,0) end end local function why() local d=F.read{a} d.set.quantize=true d.set.leave=0 local ok,w=F.write(d,F.plan(d,ears(d,G))) o[#o+1]=tostring(ok).." "..tostring(w) end
          for _,k in ipairs{40576,41854} do on(k,true) on(1135,false) wipe() a=new{} why() on(1135,true) wipe() a=new{} why() local d=F.read{a} o[#o+1]=tostring((F.blocked(d))) on(k,false) end why() on(1135,false) return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "locked in the settings of REAPER, but locking is off: written",
            a[0] == a[3] == "true nil",
            a,
        )
        T.check(
            "  locking on: a sentence, nothing written",
            a[1] == "false Regions are locked in REAPER's lock settings."
            and a[2] == a[1][6:]
            and a[4] == "false Stretch markers are locked in REAPER's lock settings."
            and a[5] == a[4][6:],
            a,
        )
        T.check("  other things may be locked", a[6] == "true nil", a)
        # edges pulled out and in after the first and the last hit were moved by hand
        for what, edges, x in (
            ("the beginning pulled out by .1 s", "9.9,14", ""),
            ("  the end", "10,14.2", ""),
            ("  both", "9.6,14.3", ""),
            ("  both pushed in", "10.3,13.8", ""),
            (
                "  out, in and out again",
                "9.8,14",
                "r.BR_SetItemEdges(a,10.2,14) r.BR_SetItemEdges(a,9.7,14)",
            ),
            ("  out, then another tempo", "9.9,14", ""),
        ):
            a = f.L(
                S
                + f"""wipe() local a=new{{file="l",off=1}} local h={{}} for i,t in ipairs(TIMES) do h[i]={{s=t+1,v=.5}} end G=h put(a,nil,{{10.52,10.6}}) put(a,nil,{{13.51,13.42}}) local was={{}} for i=0,80 do was[i]=at(a,10+i/20) end r.BR_SetItemEdges(a,{edges}) {x} local w=0 for i=0,80 do local t=10+i/20 if t>=V(a,"D_POSITION") and t<=last(a) then w=math.max(w,math.abs(at(a,t)-was[i])) end end local s=state(a) local n=put(a,nil,{{12.03,12.05}}) local w2=0 for _,i in ipairs{{8,9,10,11,12,13,14,65,66,67,68,70,72,74}} do w2=math.max(w2,math.abs(at(a,10+i/20)-was[i])) end if {1 if "tempo" in what else 0}==1 then bpm(100) end return w.."|"..s.."|"..tostring(n).."|"..w2.."|"..state(a)"""
            ).split("|")
            T.check(
                what + ": the rest sounds as before, nothing to write",
                float(a[0]) < 1e-6 and a[1] == "falsefalsetruefalse",
                a,
            )
            T.check(
                "  the next step does not spread the stretch",
                a[2] == "true" and float(a[3]) < 1e-5 and a[4] == "falsefalsetruefalse",
                a,
            )
        L = f.L
        # one marker of its own and no edges: another tempo gives the edges a marker, in the region
        # without Flex and in ours
        a = L("""local o={} for _,do_ in ipairs{"remove","off"} do wipe() map({0,120,4,4}) local function CUT(a,b) for i=1,2 do r.BR_SetItemEdges(I(i),a,b) end end for i=1,2 do new{track=i} r.SetMediaItemInfo_Value(I(i),"C_BEATATTACHMODE",1) end r.UpdateTimeline() for i=1,2 do r.SetMediaItemTakeInfo_Value(K(i),"I_STRETCHFLAGS",5) for _,q in ipairs{{0,0},{1,1.05},{2.9,2.8}} do r.SetTakeStretchMarker(K(i),-1,q[1],q[2]) end end flex({I(1)},Q)
          CUT(10,12.8) r.SetCurrentBPM(0,110,true) r.UpdateTimeline() CUT(V(I(1),"D_POSITION"),V(I(1),"D_POSITION")+4) local d=F.read{I(1)} if do_=="remove" then F.clear(d) else d.set.on=false F.write(d,F.plan(d,hits(d))) end o[#o+1]=str(hear(I(1))) o[#o+1]=str(hear(I(2))) end return table.concat(o,"|")""").split(
            "|"
        )
        T.check(
            "own markers, the last one cut off while the tempo changes, then pulled out: Remove Flex and Flex off as the region that never was flexed",
            all(
                len(nums(x)) == len(nums(y)) > 6
                and max(abs(p - q) for p, q in zip(nums(x), nums(y))) < 1e-4
                for x, y in ((a[0], a[1]), (a[2], a[3]))
            ),
            a,
        )
        for own, what, do in (
            (s, w, d)
            for s in ("1.05", "1")
            for w, d in (
                ("Remove Flex", "F.clear(F.read{I(1)})"),
                ("Flex off", "local d=F.read{I(1)} d.set.on=false F.write(d,F.plan(d,hits(d)))"),
            )
        ):
            for how, tempo in (
                ("another tempo", "r.SetCurrentBPM(0,150,true)"),
                (
                    "two other tempos",
                    "r.SetCurrentBPM(0,150,true) r.UpdateTimeline() F.read{I(1)} r.SetCurrentBPM(0,95,true)",
                ),
                (
                    "trimmed, another tempo, pulled out",
                    "CUT(10.3,13.1) r.SetCurrentBPM(0,110,true) r.UpdateTimeline() CUT(10.6,14.6)",
                ),
                (
                    "pulled out, another tempo, pushed in",
                    "CUT(9.8,14.2) r.SetCurrentBPM(0,140,true) r.UpdateTimeline() CUT(8.7,11.8)",
                ),
                ("a tempo change inside", "r.SetTempoTimeSigMarker(0,-1,11.7,-1,-1,90,0,0,false)"),
            ):
                a = L(
                    'local function CUT(a,b) for i=1,2 do r.BR_SetItemEdges(I(i),a,b) end r.UpdateTimeline() end wipe() map({0,120,4,4}) for i=1,2 do new{track=i} r.SetMediaItemTakeInfo_Value(K(i),"I_STRETCHFLAGS",5) r.SetMediaItemInfo_Value(I(i),"C_BEATATTACHMODE",1) r.SetMediaItemInfo_Value(I(i),"C_AUTOSTRETCH",1) end r.UpdateTimeline() for i=1,2 do r.SetTakeStretchMarker(K(i),-1,1,'
                    + own
                    + ") end flex({I(1)},Q) "
                    + tempo
                    + " r.UpdateTimeline() "
                    + do
                    + ' return string.format("%.6f %.6f",V(I(1),"D_POSITION")-V(I(2),"D_POSITION"),V(I(1),"D_LENGTH")-V(I(2),"D_LENGTH")).."|"..str(hear(I(1))).."|"..str(hear(I(2)))'
                ).split("|")
                # there REAPER bends in proportion between the nearest markers, and ours are others:
                # 2.4 ms
                x, y = nums(a[1]), nums(a[2])
                T.check(
                    f"one own marker at 1 for {own}, {how}, then {what}: as the region that never was flexed",
                    len(x) == len(y) > 5
                    and max(abs(p - q) for p, q in zip(x, y))
                    < (3e-3 if what == "Flex off" and "inside" in how else 1e-4),
                    a,
                )
        for where in (11, 11.03, 11.2):
            a = L(
                f'wipe() map({{0,120,4,4}}) new{{}} r.SetMediaItemInfo_Value(I(1),"C_BEATATTACHMODE",1) r.SetMediaItemInfo_Value(I(1),"C_AUTOSTRETCH",1) flex({{I(1)}},Q) local o={{}} for i,bpm in ipairs{{90,70}} do r.SetTempoTimeSigMarker(0,i==1 and -1 or 1,{where},-1,-1,bpm,0,0,false) r.UpdateTimeline() local d=F.read{{I(1)}} local p=F.plan(d,hits(d)) local a,s=hear(I(1)),F.same(d,p) F.write(d,p) local b=hear(I(1)) local w=0 for k,x in ipairs(a) do w=math.max(w,math.abs(x-(b[k] or 0))) end o[i]=tostring(d.foreign)..tostring(s)..#a.." "..(w<.0007 and "still" or w) end return table.concat(o,"|")'
            ).split("|")
            T.check(
                f"a tempo change at {where}, between a hit and its 40 ms: the same plan",
                a[0] == "falsetrue8 still",
                a,
            )
            T.check(
                "  and when that tempo changes again: nobody else did it, no attack moves",
                a[1].startswith("false") and a[1].endswith("8 still"),
                a,
            )
        # the stretch mode
        MODE = 'local function mode(i) return tostring(math.floor(r.GetMediaItemTakeInfo_Value(K(i or 1),"I_STRETCHFLAGS"))) end local function off(on) local d=F.read{I(1)} d.set.on=on or false F.write(d,F.plan(d,hits(d))) return mode() end local function set(v) r.SetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS",v) end '
        a = L(
            MODE
            + 'wipe() map() new{marks={{0,0},{2,2.1},{4,4}}} local o={mode()} flex({I(1)},with{sound="tonal"}) o[2]=mode() o[3]=off() o[4]=F.read{I(1)}.set.sound o[5]=off(true) o[6]=off() F.clear(F.read{I(1)}) o[7]=mode() return table.concat(o," ")'
        )
        T.check(
            "Flex off on a region with own markers: its own stretch mode, on again: the chosen sound",
            a == "0 2 0 tonal 2 0 0",
            a,
        )
        a = L(
            MODE
            + 'wipe() new{marks={{0,0},{2,2.1},{4,4}}} set(4) flex({I(1)},with{sound="precise"}) local o={mode()} set(1) o[2]=F.read{I(1)}.set.sound flex({I(1)},{strength=50}) o[3]=mode() o[4]=off() F.clear(F.read{I(1)}) o[5]=mode() return table.concat(o," ")'
        )
        T.check(
            "a mode chosen in REAPER after Flex stays, also when Flex is removed",
            a == "5 balanced 1 1 1",
            a,
        )


# who counts, whether the grid fits, which sound
# --------------------------------------------------------------------------
def tempo(T):
    """a tempo marker inside of a region: before, after and between cuts; attacks beside it; and the plan of a piece is the same again right after it was written"""
    with Flex(T) as f:
        clicks(f.r.dir + "/l.wav", [], 24.0)
        S = (
            SETS
            + """local function apart(a,b) local w=0 for i=0,200 do local t=V(a,"D_POSITION")+V(a,"D_LENGTH")*i/200 w=math.max(w,math.abs(at(a,t)-at(b,t))) end return w end local G={} for i=1,30 do G[i]={s=i*.27+(i%4)*.012,v=.5+(i%3)*.2} end
          local function put(l,set) local d=F.read(l) for k,v in pairs(set or Q) do d.set[k]=v end local p=F.plan(d,ears(d,G)) local ok=F.write(d,p) return d,p,ok end """
        )
        # Remove Flex against a twin that never was flexed
        own = "marks={{0,0},{1.1,1.0},{2.2,2.3},{3,3.05}},"
        for what, mk in (
            ("", ""),
            ("with markers of its own ", own),
            ("with some in the middle ", "marks={{.9,.9},{1.2,1.12},{1.6,1.7}},"),
        ):
            a = f.L(
                S
                + f"""local o={{}} local function tm(b) r.SetTempoTimeSigMarker(0,-1,11.7,-1,-1,b,0,0,false) r.UpdateTimeline() end local function bpm(b) r.SetCurrentBPM(0,b,true) r.UpdateTimeline() end local function ed(a,b) return function(l) for i=1,2 do r.BR_SetItemEdges(l[i],a or V(l[i],"D_POSITION"),b or last(l[i])) end end end local function cut(t) return function(l) for i=1,2 do r.SplitMediaItem(l[i],t) end end end
              for _,steps in ipairs{{ {{function() tm(92) end}},{{function() tm(92) end,ed(nil,12.63)}},{{function() tm(92) end,ed(10.61,12.33)}},{{function() tm(150) end,cut(12.33)}},{{function() tm(92) end,cut(12.77)}},{{ed(10.61,12.33),function() tm(92) end}},{{ed(nil,12.33),function() tm(150) end}},{{ed(10.61,nil),function() tm(92) end}},{{{"ed(10.61,nil),cut(11.43),function() bpm(107) end" if mk else "function() bpm(107) end,ed(10.61,nil),cut(11.43)"},function() bpm(134) end}},{{ed(10.61,11.43),function() bpm(134) end}} }} do wipe() map()
                local l={{new{{file="l",{mk}pos=10,len=3}},new{{track=2,file="l",{mk}pos=10,len=3}}}} put{{l[1]}} for _,s in ipairs(steps) do s(l) end local d=F.read{{l[1]}} F.clear(d) o[#o+1]=string.format("%.6f",apart(l[1],l[2])) end return table.concat(o," ")""",
                100,
            )
            T.check(
                f"a tempo marker inside of a region {what}before and after it is trimmed or split, another tempo between two cuts: Remove Flex is exact",
                len(nums(a)) == 10 and max(nums(a)) < 2e-5,
                ms(nums(a)),
            )
        # two attacks close together at the tempo marker: both stand where the plan says
        a = f.L(
            S
            + """local o={} for _,c in ipairs{{90,.025,.010},{150,.030,.012},{60,.020,.012},{90,-.012,-.004},{160,.004,.003}} do wipe() map{4,c[1]} local h={.25,.51,.76,1.0,1.24,1.5,1.76,2-c[2],2-c[3],2.35,2.7,3.02,3.4,3.7} for i,s in ipairs(h) do h[i]={s=s,v=i==8 and .4 or 1,l=i==8 and -12 or 0} end
          local it=new{file="l",pos=2,len=4} local d=F.read{it} d.set.quantize=true d.set.leave=0 local p=F.plan(d,F.hits(d,d.members[1],h)) F.write(d,p) local w=0 for _,q in ipairs(p.points) do w=math.max(w,math.abs(at(it,q.t1)-(q.t0-2))) end o[#o+1]=string.format("%.6f",w) end return table.concat(o," ")"""
        )
        T.check(
            "two attacks beside a tempo marker are heard where the plan says",
            len(nums(a)) == 5 and max(nums(a)) < 2e-5,
            ms(nums(a)),
        )
        # pieces of pieces, with other settings each time
        a = f.L(
            S
            + """local R=math.random local bad,n="",0 for c=1,260 do math.randomseed(c) wipe() map() local g,t={},R()*.2 while t<3.9 do g[#g+1]={s=t,v=.3+.7*R(),l=-R()*20} t=t+(R()<.3 and .01+R()*.05 or .08+R()*R()*.7) end local it=new{file="l",pos=10,len=4}
            for step=1,5 do local d=F.read{it} if step>1 and R()<.6 then local a,b=V(it,"D_POSITION"),last(it) if b-a>.6 then local x=r.SplitMediaItem(it,a+(b-a)*(.2+.6*R())) if R()<.5 then it=x end end d=F.read{it} end
              d.set.quantize=true d.set.grid=({"1/8","1/16","1/8T"})[R(3)] d.set.strength=R()<.5 and 100 or R(20,100) d.set.leave=R(0,8) local p=F.plan(d,F.hits(d,d.members[1],g)) if R()<.4 and #p.points>0 then local i=R(#p.points) F.move(d,p,i,p.points[i].t1+(R()-.5)*.2) p=F.plan(d,F.hits(d,d.members[1],g)) end F.write(d,p)
              for k=1,2 do local e=F.read{it} local q=F.plan(e,k==1 and F.hits(e,e.members[1],g) or {}) n=n+1 if not F.same(e,q) then bad=bad.." "..c..":"..step break end end end end return n.."|"..bad""",
            110,
        ).split("|")
        T.check(
            f"pieces of pieces: {a[0]} times the same plan again right after it was written",
            int(a[0]) > 2000 and a[1] == "",
            a[1],
        )


def fit(T):
    with Flex(T) as f:
        clicks(f.r.dir + "/l.wav", [], 24.0)
        S = (
            SETS
            + """wipe() map() local function put(it,H,set) local doc=F.read(type(it)=="table" and it or {it}) for k,v in pairs(set or Q) do doc.set[k]=v end local p=F.plan(doc,ears(doc,H)) return doc,p,F.write(doc,p) end local function flags(it) return math.floor(r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"I_STRETCHFLAGS")) end """
        )
        # a hi-hat 2 ms late, sudden but quiet within its microphone; the kick 20 ms late. The line is at 11.0
        a = f.L(
            S
            + """local it=new{} local o={} for _,l in ipairs{{0,-14},{-14,0},{},{-3,-3}} do local H={{s=1.002,v=.9,l=l[2]},{s=1.020,v=.6,l=l[1]},{s=2.03,v=.5,l=-8}} local _,p=put(it,H) o[#o+1]=string.format("%.4f %.4f",p.points[1].t1,p.points[2].t1) local d=F.read{it} p=F.plan(d,{}) o[#o]=o[#o]..string.format(" %.4f %.4f ",p.points[1].t1,p.points[2].t1)..tostring(F.same(d,p)) F.clear(d) end return table.concat(o,"|")"""
        ).split("|")
        kick, hat = "10.9820 11.0000 10.9820 11.0000 true", "11.0000 11.0180 11.0000 11.0180 true"
        T.check(
            "the louder one takes the line, not the more sudden one, also when read again",
            a[0] == kick and a[1] == hat,
            a,
        )
        T.check(
            "  the strength decides without a loudness or at the same one", a[2] == a[3] == hat, a
        )
        # does the grid fit
        N = """local R=math.random local function take(bpm,gen,n,grid,swing) map{0,bpm,4,4} local q=60/bpm local l={} for i=1,n do local t=gen(i) if t then l[#l+1]={t=16*q+t*q,v=R()} end end table.sort(l,function(a,b) return a.t<b.t end) wipe() local it=new{file="l",pos=0,loop=true,len=1+l[#l].t} local d=F.read{it} d.set.grid=grid or "1/16" d.set.swing=swing or 50 local p=F.plan(d,l) return F.fit(d,p),p,d end
          local function say(a) return string.format("%d %s %s",a.n,a.fit and string.format("%.2f",a.fit) or "-",a.better and a.better.grid.." "..a.better.swing.." "..string.format("%.2f",a.better.fit) or "-") end local function G(s) return (R()+R()+R()-1.5)*2*s end """
        a = f.L(
            S
            + N
            + """math.randomseed(3) local o={} for _,g in ipairs{"1/16","1/8","1/32","1/8T","1/16T"} do local bad,worst,step=0,0,({["1/16"]=.25,["1/8"]=.5,["1/32"]=.125,["1/8T"]=1/3,["1/16T"]=1/6})[g] for c=1,400 do local bpm,n,at,sub=R(70,g=="1/32" and 90 or g=="1/16T" and 130 or 170),R(4,120),0,({1,2,4})[c%3+1] local x=take(bpm,function() at=at+R(1,3)*sub return at*step+(R()-.5)*.04*bpm/60 end,n,g) if x.better then bad=bad+1 end worst=math.max(worst,x.fit or 0) end o[#o+1]=g..": "..bad.." of 400, worst "..string.format("%.2f",worst) end return table.concat(o,", ")""",
            110,
        )
        T.check(
            "loose by 20 ms to both sides: never another grid. " + a,
            re.findall(r": (\d+) of", a) == ["0"] * 5,
            a,
        )
        a = f.L(
            S
            + N
            + """math.randomseed(4) local b=0 for _,n in ipairs{8,12,20,40,100} do for c=1,300 do if take(120,function() return R()*n end,n).better then b=b+1 end end end return b""",
            110,
        )
        T.check(f"places by chance: another grid in {a} of 1500", int(a) <= 5, a)
        a = f.L(
            S
            + N
            + """math.randomseed(5) local o={} local function add(...) o[#o+1]=say((take(...))) end local function shuffle(i) return i//2+(i%2)*2/3+G(.008) end local function funk(i) return i//2/2+(i%2)*.5*.62+G(.006) end local function straight(i) return i*.25+G(.01) end
          add(112,shuffle,60) add(112,shuffle,60,"1/8") add(112,shuffle,60,"1/32") add(100,funk,60) add(100,funk,60,"1/16",62) add(120,straight,60) add(120,straight,60,"1/8") add(120,straight,60,"1/8T") add(120,function(i) return i/3+G(.01) end,60) add(90,function(i) return i/6+G(.01) end,60) add(120,function(i) return i*.5+G(.01) end,40) add(120,function(i) return i+G(.01) end,40) add(112,shuffle,7) return table.concat(o,"|")"""
        ).split("|")
        V = [x.split(" ", 2) for x in a]
        T.check(
            "a shuffle: triplets, from every other grid",
            all(v[2].startswith("1/8T 50") for v in V[:3]),
            a[:3],
        )
        T.check(
            "funk at 62 %: that swing, within 1",
            V[3][2][:5] == "1/16 " and abs(int(V[3][2].split()[1]) - 62) <= 1,
            a[3],
        )
        T.check("  and nothing else when it is set", V[4][2] == "-" and float(V[4][1]) < 0.15, a[4])
        T.check(
            "straight sixteenths: 1/16 fits, from 1/8 and 1/8T it is told",
            V[5][2] == "-" and V[6][2].startswith("1/16 50") and V[7][2].startswith("1/16 50"),
            a[5:8],
        )
        T.check(
            "triplets: told", V[8][2].startswith("1/8T") and V[9][2].startswith("1/16T"), a[8:10]
        )
        T.check(
            "only eighths or quarters: 1/16 is as good, nothing is told",
            V[10][2] == V[11][2] == "-",
            a[10:12],
        )
        T.check("seven hits: no verdict", a[12] == "7 - -", a[12])
        a = f.L(
            S
            + N
            + """math.randomseed(6) local _,p,d=take(112,function(i) return i//2+(i%2)*2/3+G(.008) end,60) local x=F.fit(d,p) local o={say(x)} for k,v in pairs{strength=30,leave=40,quantize=true} do d.set[k]=v local q=F.plan(d,p.hits) o[#o+1]=say(F.fit(d,q)) end d.set.quantize=true d.set.strength=100 F.write(d,F.plan(d,p.hits)) local e=F.read{r.GetMediaItem(0,0)} o[#o+1]=say(F.fit(e,F.plan(e,{}))) return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "strength, leave, quantise and what is written change nothing about it",
            len(a) == 5 and len(set(a)) == 1,
            a,
        )
        a = nums(
            f.L(
                S
                + N
                + """local best,again=9,9 for k=1,12 do local _,p,d=take(120,function(i) return i*.2+G(.05)+k*.01 end,500) d.set.swing=51 local t=r.time_precise() F.fit(d,p) best=math.min(best,r.time_precise()-t) t=r.time_precise() for i=1,20 do F.fit(d,p) end again=math.min(again,(r.time_precise()-t)/20) end return best*1000 .." "..again*1000""",
                100,
            )
        )
        T.check(
            f"500 hits: {a[0]:.2f} ms, the same again {a[1]:.2f} ms", a[0] < 4 and a[1] < 0.6, a
        )
        # the sounds
        a = f.L(
            S
            + """local H=heard_hits() local o={} local function add(...) o[#o+1]=table.concat({...}," ") end for _,v in ipairs{0,1,2,4,5,8,10} do wipe() local it=new{} r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),"I_STRETCHFLAGS",v) local d=put(it,H) local x=flags(it) local s=F.read{it}.set.sound F.clear(F.read{it}) add(d.set.sound,x,s,flags(it)) end
          wipe() local it=new{} put(it,H) put(it,H,{sound="default",strength=90}) add(flags(it)) put(it,H,{strength=80}) add(flags(it)) put(it,H,{sound="tonal"}) add(flags(it),F.read{it}.set.sound) F.clear(F.read{it}) add(flags(it))
          wipe() local a,b=new{},new{track=2} r.SetMediaItemTakeInfo_Value(r.GetActiveTake(b),"I_STRETCHFLAGS",2) local d=put({a,b},H) add(d.set.sound,flags(a),flags(b)) wipe() a,b=new{},new{track=2} r.SetMediaItemTakeInfo_Value(r.GetActiveTake(b),"I_STRETCHFLAGS",2) d=put({a,b},H,{sound="precise",quantize=true}) add(flags(a),flags(b)) F.clear(F.read{b,a}) add(flags(a),flags(b)) wipe() a,b=new{},new{track=2} for i,x in ipairs{a,b} do r.SetMediaItemTakeInfo_Value(r.GetActiveTake(x),"I_STRETCHFLAGS",i) end put({a,b},H) add(flags(a),flags(b)) return table.concat(o,"|")"""
        ).split("|")
        b = f.L(
            S
            + """wipe() local it=new{marks={{0,0,.2},{2,1.8},{4,4}}} local H=heard_hits() local d=put({it},H) local x=d.set.sound.." "..flags(it) put({it},H,{sound="precise"}) return x.." "..flags(it).." "..F.read{it}.set.sound"""
        )
        T.check(
            "bent by somebody before: the sound of REAPER, until another one is chosen",
            b == "default 0 5 precise",
            b,
        )
        b = f.L(
            S
            + """local o={} for _,x in ipairs{.5,.74,.76,1,2} do wipe() local it=new{rate=x} o[#o+1]=put({it},heard_hits()).set.sound end return table.concat(o," ")"""
        )
        T.check(
            "  the same when it is played slowly", b == "default default precise precise precise", b
        )
        T.check(
            "nobody has chosen a sound: precise; what somebody has chosen stays; both come back when Flex is removed",
            a[:7]
            == [
                "precise 5 precise 0",
                "balanced 1 balanced 1",
                "tonal 2 tonal 2",
                "rhythmic 4 rhythmic 4",
                "precise 5 precise 5",
                "precise 13 precise 8",
                "tonal 10 tonal 10",
            ],
            a[:7],
        )
        T.check(
            "  the plain sound of REAPER can be chosen, and stays",
            a[7:11] == ["0", "0", "2 tonal", "0"],
            a[7:11],
        )
        T.check(
            "  two regions: the untouched one gets the sound of the other, a new choice goes to both, each gets its own back",
            a[11:14] == ["tonal 2 2", "5 5", "0 2"],
            a[11:],
        )
        T.check("  two that differ already: both stay", a[14] == "1 2", a[14])


def random_sets(T, seed, n=60):
    """sets of 2 to 5 regions with different spans, flexed, then cut, trimmed, pulled out, the tempo changed: all in phase, each one alone knows its part, and back to a twin that never was flexed"""
    with Flex(T) as f:
        clicks(f.r.dir + "/l.wav", [], 24.0)
        a = f.L(
            SETS
            + f"""local R=math.random local o={{}} local function bad(c,what) if #o<25 then o[#o+1]=c..": "..what end end local stat={{}} local function say(k) stat[k]=(stat[k] or 0)+1 end local many=0
          for c={int(os.environ.get("CASE") or 1)},{n} do math.randomseed({seed}*1000+c) wipe() map() local n=R(2,5) local G={{}} local t=3+R()*.1 while t<14 do G[#G+1]={{s=t,v=R()}} t=t+.045+R()^2*.8 end
            local spans={{{{10+R(),0}}}} spans[1][2]=spans[1][1]+3+R()*3 for i=2,n do local b=spans[R(1,i-1)] local a=b[1]+(b[2]-b[1])*R()*.8 if R()<.3 then a=math.max(9.5,b[1]-R()) end spans[i]={{a,math.min(17.5,a+.4+R()*4)}} end
            local L,twins={{}},{{}} for i,s in ipairs(spans) do L[i]=new{{track=i,file="l",pos=s[1],len=s[2]-s[1],off=s[1]-8}} twins[L[i]]=new{{track=i+5,file="l",pos=s[1],len=s[2]-s[1],off=s[1]-8}} end
            -- each microphone hears about two thirds of the hits, every second time with their loudness
            local hears={{}} for i=1,n do local h={{}} for j,x in ipairs(G) do if (j*7+i*5+c)%3>0 then h[#h+1]={{s=x.s,v=x.v*(.5+.1*i),l=c%2==0 and -30*((x.v*37+i*.13)%1) or nil}} end end hears[i]=h end local function mic(m) return hears[math.floor(r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(m.it),"IP_TRACKNUMBER"))] end
            local tempo=R()<.4 local mode=R(1,5) if #F.sets(L)~=1 then say("not one set") else
            local doc=F.read(L) local set=doc.set set.quantize=R()<.8 set.grid=({{"1/16","1/8","1/8T","1/4"}})[R(1,4)] set.strength=(mode==5) and 100 or ({{100,100,60}})[R(1,3)] set.leave=0 local p=F.plan(doc,ears(doc,G,mic))
            for k=1,set.quantize and R(0,3) or R(1,3) do if #p.points>0 then local i=R(1,#p.points) F.move(doc,p,i,p.points[i].t0+(R()-.5)*.1) p=F.plan(doc,ears(doc,G,mic)) end end
            local hands=#doc.hand if not F.write(doc,p) then say("nothing to do") else say("sets of "..n)
            local function phase(what,l) for _,x in ipairs(l) do for _,y in ipairs(l) do if x~=y then local a,b=math.max(V(x,"D_POSITION"),V(y,"D_POSITION")),math.min(last(x),last(y)) for q=0,12 do local t=a+(b-a)*q/12 if b>a and math.abs(at(x,t)-at(y,t))>5e-5 then bad(c,what..", out of phase by "..(at(x,t)-at(y,t))) return end end end end end end
            local function known(what,l) for _,it in ipairs(l) do for _,s in ipairs{{{{it}},F.sets{{it}}[1]}} do local d=F.read(s) if not d then return bad(c,what..", cannot be read") end local q=F.plan(d,ears(d,G,mic)) many=many+1
              if d.foreign then bad(c,what..", foreign, "..#s) elseif d.mixed then bad(c,what..", mixed, "..#s) elseif not F.same(d,q) then bad(c,what..", not the same, "..#s.." of "..n.." mode "..mode.." cut "..tostring(d.cut[1])..tostring(d.cut[2]).." "..set.strength.." hands "..hands) elseif F.write(d,q) then bad(c,what..", written again") end end end end
            phase("flexed",L) known("flexed",L)
            local other={{}} for i=n,1,-1 do other[#other+1]=L[i] end local d=F.read(other) if d.pos~=doc.pos or d.stop~=doc.stop or #d.hand~=hands then bad(c,"another order, another document") end
            local was={{}} local function look() for _,it in ipairs(L) do local l={{}} for q=0,8 do local t=V(it,"D_POSITION")+V(it,"D_LENGTH")*q/8 l[#l+1]={{t,at(it,t)}} end was[it]=l end end look()
            local function still(what) for _,it in ipairs(L) do for _,q in ipairs(was[it] or {{}}) do if q[1]>=V(it,"D_POSITION") and q[1]<=last(it) and math.abs(at(it,q[1])-q[2])>1.2e-5 then bad(c,what..", sounds different by "..(at(it,q[1])-q[2])) return end end end end
            -- cut or trimmed
            if mode==1 or mode==4 or mode==5 then local cut=doc.pos+(doc.stop-doc.pos)*(.2+R()*.6) for i=1,n do local it=L[i] if V(it,"D_POSITION")<cut-.02 and last(it)>cut+.02 then local tw=twins[it] local j=r.SplitMediaItem(it,cut) L[#L+1]=j twins[j]=r.SplitMediaItem(tw,cut) end end still("split") known("split",L) phase("split",L)
            elseif mode==2 then for i=1,n do local it=L[i] local a,b=V(it,"D_POSITION"),last(it) if R()<.7 then a=a+(b-a)*R()*.4 end if R()<.7 then b=b-(b-a)*R()*.4 end r.BR_SetItemEdges(it,a,b) r.BR_SetItemEdges(twins[it],a,b) end still("trimmed") known("trimmed",L)
            elseif mode==3 then local new=c%2==1 for i,h in ipairs(hears) do for j=#h,1,-1 do local t=h[j].s+8 if not new and (t<doc.pos+.001 or t>doc.stop-.001) then table.remove(h,j) end end end          -- every second time new hits come to light: those are quantised by the next step
              for i=1,n do local it=L[i] local a,b=V(it,"D_POSITION")-R()*.5,last(it)+R()*.5 r.BR_SetItemEdges(it,a,b) r.BR_SetItemEdges(twins[it],a,b) end still("pulled out") phase("pulled out",L) if new then say("new hits") for _,s in ipairs(F.sets(L)) do local d=F.read(s) if d.foreign or d.mixed then bad(c,"new hits, foreign or mixed") end F.write(d,F.plan(d,ears(d,G,mic))) end phase("new hits",L) end known(new and "new hits" or "pulled out",L) end
            if mode==4 and #L>2 then r.DeleteTrackMediaItem(r.GetMediaItemTrack(L[1]),L[1]) table.remove(L,1) known("the first one deleted",L) end
            -- then another tempo
            if tempo or mode==5 then if R()<.5 or set.strength<100 then r.SetCurrentBPM(0,R(80,160),true) say("another tempo") known("another tempo",L) phase("another tempo",L)
              else r.SetTempoTimeSigMarker(0,-1,math.floor(R(21,32))/2,-1,-1,R(80,160),0,0,false) r.UpdateTimeline() say("a tempo marker")
                -- REAPER bends each region where it has markers, a region that ends there is beside the others now: to be noticed and put right by the next step, but nobody else has been at the markers
                for _,s in ipairs(F.sets(L)) do local d=F.read(s) if d.foreign or d.mixed then bad(c,"a tempo marker, "..(d.foreign and "foreign" or "mixed")) end if not F.same(d,F.plan(d,ears(d,G,mic))) then say("bent by it") if #s==1 and not d.cut[1] and not d.cut[2] then bad(c,"a tempo marker, one alone, not the same") end d.set.strength=99.9 F.write(d,F.plan(d,ears(d,G,mic))) end known("after a tempo marker",s) phase("after a tempo marker",s) end end end
            -- a second step on what is there now
            if R()<.4 and #L>0 then for _,s in ipairs(F.sets(L)) do local d=F.read(s) d.set.strength=70 F.write(d,F.plan(d,ears(d,G,mic))) phase("changed again",s) known("changed again",s) end end
            for _,s in ipairs(F.sets(L)) do F.clear(F.read(s)) end for _,it in ipairs(L) do local k,w=r.GetActiveTake(it),r.GetActiveTake(twins[it]) local function v(t,q) return r.GetMediaItemTakeInfo_Value(t,q) end
              if marks(k)~="" or memo(k)~="" or math.abs(v(k,"D_STARTOFFS")-v(w,"D_STARTOFFS"))>1e-5 or math.abs(v(k,"D_STARTOFFS")-v(w,"D_STARTOFFS")+(v(k,"D_PLAYRATE")-v(w,"D_PLAYRATE"))*V(it,"D_LENGTH"))>1e-5 then bad(c,"removed, but not like a twin that never was flexed: "..marks(k).." "..v(k,"D_PLAYRATE").." "..v(w,"D_PLAYRATE").." "..v(k,"D_STARTOFFS").." "..v(w,"D_STARTOFFS").." mode "..mode) break end end
          end end end local l={{}} for k,v in pairs(stat) do l[#l+1]=k.." "..v end table.sort(l) return many.."|"..table.concat(l,", ").."|"..#o.."|"..table.concat(o,"; ")""",
            110,
        ).split("|", 3)
        T.check(
            f"{n} random sets ({a[1]}): in phase, {a[0]} times each one alone or all together the same plan, and back like a twin that never was flexed",
            a[2] == "0" and int(a[0]) > n * 6,
            a[3],
        )


COPIES = """local o={} local function say(...) o[#o+1]=table.concat({...}," ") end
local function name(it) return string.format("%d@%.4g",r.GetMediaTrackInfo_Value(r.GetMediaItemTrack(it),"IP_TRACKNUMBER"),V(it,"D_POSITION")) end
local function sets(it) local s={} for _,z in ipairs(F.sets{it}) do local l={} for _,x in ipairs(z) do l[#l+1]=name(x) end table.sort(l) s[#s+1]=table.concat(l,",")..(z.frozen and " frozen" or "") end return table.concat(s,"/") end
local function T(i) return r.GetTrack(0,i-1) end local function on(t,i) return r.GetTrackMediaItem(T(t),i or 0) end
local function pick(...) for i=1,r.CountTracks(0) do r.SetTrackSelected(T(i),false) end for _,t in ipairs{...} do r.SetTrackSelected(T(t),true) end end local function dup(...) pick(...) r.Main_OnCommand(40062,0) end local function freeze(t) pick(t) r.Main_OnCommand(41223,0) end
local function make(n) for i=1,r.CountTracks(0) do while r.GetMediaTrackInfo_Value(T(i),"I_FREEZECOUNT")>0 do pick(i) r.Main_OnCommand(41644,0) end end wipe() while r.CountTracks(0)>0 do r.DeleteTrack(T(1)) end map() local l={} for i=1,n do l[i]=new{track=i} end flex(l,Q) end
"""


def takes(T):
    """copies and their originals, microphones and players, what the user said"""
    with Flex(T) as f:
        L = f.L
        clicks(f.r.dir + "/l.wav", [], 50.0)

        def sets_are(what, code, want):
            a = L(COPIES + code + ' return table.concat(o," | ")')
            T.check(what + ": " + want, a == want, a)

        # each copied track stands right behind its original: 1 and its copy 2, 3 and its copy 4
        sets_are(
            "a track duplicated, copy and original",
            "make(1) dup(1) say(sets(on(2))) say(sets(on(1)))",
            "2@10 | 1@10",
        )
        sets_are(
            "four microphones duplicated, the copies are a set of their own",
            "make(4) dup(1,2,3,4) say(sets(on(6))) say(sets(on(5)))",
            "2@10,4@10,6@10,8@10 | 1@10,3@10,5@10,7@10",
        )
        sets_are(
            "  what is done to them leaves the originals alone",
            "local n=function(t) return tostring(r.GetTakeNumStretchMarkers(r.GetActiveTake(on(t)))>0) end local d=F.read(F.sets{on(6)}[1]) d.set.quantize=false F.write(d,F.plan(d,hits(d))) for t=1,8 do say(n(t)) end say(sets(on(6)))",
            "true | false | true | false | true | false | true | false | 2@10,4@10,6@10,8@10",
        )
        sets_are(
            "one of four duplicated",
            "make(4) dup(2) say(sets(on(3))) say(sets(on(1)))",
            "3@10 | 1@10,2@10,4@10,5@10",
        )
        sets_are(
            "two copies of a pair",
            "make(2) dup(1,2) pick(1,3) r.Main_OnCommand(40062,0) for t=1,3 do say(sets(on(t))) end",
            "1@10,4@10 | 2@10,5@10 | 3@10,6@10",
        )
        sets_are(
            "all split",
            "make(2) for t=1,2 do r.SplitMediaItem(on(t),12) end say(sets(on(1,1))) say(sets(on(2)))",
            "1@12,2@12 | 1@10,2@10",
        )
        sets_are(
            "one split",
            "make(2) r.SplitMediaItem(on(1),12) say(sets(on(1,1))) say(sets(on(2)))",
            "1@10,1@12,2@10 | 1@10,1@12,2@10",
        )
        sets_are(
            "split, then duplicated",
            "make(2) for t=1,2 do r.SplitMediaItem(on(t),12) end dup(1,2) say(sets(on(1,1))) say(sets(on(4)))",
            "1@12,3@12 | 2@10,4@10",
        )
        sets_are(
            "one moved to another track",
            "make(2) r.InsertTrackAtIndex(2,true) r.MoveMediaItemToTrack(on(2),T(3)) say(sets(on(1)))",
            "1@10,3@10",
        )
        sets_are(
            "copied and the original deleted: the copy takes its place",
            "make(2) dup(1) r.DeleteTrackMediaItem(T(1),on(1)) say(sets(on(2)))",
            "2@10,3@10",
        )
        sets_are(
            "a double 0.05 s later",
            'make(2) dup(1) r.SetMediaItemInfo_Value(on(2),"D_POSITION",10.05) say(sets(on(2))) say(sets(on(1)))',
            "2@10.05 | 1@10,3@10",
        )
        sets_are(
            "a copy with the very same number, as scripts make them",
            'make(2) r.InsertTrackAtIndex(2,true) local _,c=r.GetItemStateChunk(on(1),"",false) local it=r.AddMediaItemToTrack(T(3)) r.SetItemStateChunk(it,c,false) say(sets(it)) say(sets(on(1)))',
            "3@10 | 1@10,2@10",
        )
        a = L(
            COPIES
            + 'make(2) r.Undo_OnStateChangeEx2(0,"a",-1,-1) local a=sets(on(1)) dup(1,2) local b=sets(on(2)) r.Undo_DoUndo2(0) local c=sets(on(1)) r.Undo_DoRedo2(0) return table.concat({a,b,c,sets(on(1)),sets(on(2))}," | ")'
        )
        T.check(
            "undo and redo of a duplicate",
            a == "1@10,2@10 | 2@10,4@10 | 1@10,2@10 | 1@10,3@10 | 2@10,4@10",
            a,
        )
        sets_are(
            "a copy at another time is frozen: not one of them",
            'make(2) r.InsertTrackAtIndex(2,true) local _,c=r.GetItemStateChunk(on(1),"",false) local it=r.AddMediaItemToTrack(T(3)) r.SetItemStateChunk(it,c,false) r.SetMediaItemInfo_Value(it,"D_POSITION",40) freeze(3) r.DeleteTrackMediaItem(T(2),on(2)) say(sets(on(1)))',
            "1@10",
        )
        sets_are(
            "a copy at the same time is frozen, and one of the set deleted",
            "make(2) dup(1) freeze(2) r.DeleteTrackMediaItem(T(3),on(3)) say(sets(on(1)))",
            "1@10",
        )
        sets_are("one of them is frozen", "make(2) freeze(2) say(sets(on(1)))", "1@10 frozen")
        # microphones or players
        R = random.Random(5)

        def pat(n, sd):
            p = [k for k in range(16) if R.random() < 0.7] or [0]
            return [(1 + (k + 16 * b) * 0.125 + R.gauss(0, sd), k) for b in range(n) for k in p]

        # as measured with real drums: the middle half of the lags of two microphones is up to 4.8 ms wide
        def mics(h, n):
            return [
                sorted(t + lag + R.gauss(0, jit) for t, _ in h if R.random() < seen)
                for lag, jit, seen in (
                    (R.uniform(-0.006, 0.006), R.uniform(0.0003, 0.0025), R.uniform(0.5, 1))
                    for _ in range(n)
                )
            ]

        lua = lambda l: (
            "{" + ",".join("{" + ",".join("{t=%.6f}" % t for t in m) + "}" for m in l) + "}"
        )

        def parts(cases, word=""):
            return [
                x.split("/")
                for x in L(
                    'for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end map() local I={} for i=1,8 do I[i]=new{track=i,file="l",len=40,off=.5} end '
                    + word
                    + " local o,w={},0 for _,c in ipairs{"
                    + ",".join(map(lua, cases))
                    + '} do local set={added={I[2]}} for i=1,#c do set[i]=I[i] end local p repeat local t=r.time_precise() p=F.parts(set,c,.005) w=math.max(w,r.time_precise()-t) until p local s={} local function put(l,sign) for i,z in ipairs(l) do s[#s+1]=i>1 and "" or sign for k,it in ipairs(z) do for q=1,8 do if I[q]==it then s[#s]=s[#s]..q end end end end end put(p,"") if p[1].maybe then put(p[1].maybe,"?") end if #p==1 and p[1]~=set or F.parts(set,c)~=p then s={"other list"} end o[#o+1]=table.concat(s,"/") end o[#o+1]=string.format("%.2f",w*1000) return table.concat(o,"|")',
                    90,
                ).split("|")
            ]

        a = parts([mics(pat(R.randint(2, 16), R.uniform(0.002, 0.015)), 4) for _ in range(300)])
        bad = [x for x in a[:-1] if x != ["1234"]]
        T.check("300 takes with four microphones each: never torn apart", not bad, bad[:5])
        a = parts(
            [
                mics(pat(n, 0.008), 3) + mics(pat(n, 0.008), 2)
                for n in (8, 12, 16, 24)
                for _ in range(60)
            ]
        )
        bad = [x for x in a[:-1] if x != ["12345", "?123", "45"]]
        T.check(
            "240 times two players, three and two microphones, but nothing can be heard: together, and the two are told as maybe (a few may be missed)",
            len(bad) <= 5 and all(x == ["12345"] for x in bad),
            (len(bad), bad[:5]),
        )
        T.check(f"  in slices, {a[-1][0]} ms at most", float(a[-1][0]) < 25, a[-1])
        h = pat(12, 0.008)
        two = mics(h, 1) + mics(pat(12, 0.008), 1)
        g = [t for t, _ in h]
        ten = [l[:10] for l in two]
        T.check("two players, ten hits: too little to say, together", parts([ten])[0] == ["12"], 0)
        T.check(
            "a stem and its bounce, 11 ms late: together",
            parts([[g, [t + 0.011 for t in g]]])[0] == ["12"],
            0,
        )
        c = [1 + 0.25 * k for k in range(100)]
        d = lambda s: [t + R.gauss(0, s) for t in c]
        T.check(
            "a doubled guitar and a player with his click: maybe two",
            parts([[d(0.008), d(0.008)], [c, d(0.007)]])[:2] == [["12", "?1", "2"]] * 2,
            0,
        )
        T.check(
            "a unison to 1.5 ms: together, one map is right for both",
            parts([[d(0.0015), d(0.0015)]])[0] == ["12"],
            0,
        )
        T.check(
            "one group of REAPER: together",
            parts(
                [two],
                'r.SetMediaItemInfo_Value(I[1],"I_GROUPID",7) r.SetMediaItemInfo_Value(I[2],"I_GROUPID",7)',
            )[0]
            == ["12"],
            0,
        )
        T.check("  without it: maybe two", parts([two])[0] == ["12", "?1", "2"], 0)
        T.check("the user says together", parts([two], "F.together{I[1],I[2]}")[0] == ["12"], 0)
        T.check(
            "the user says apart",
            parts([[g, g, g]], "F.apart{I[1],{I[2],I[3]}}")[0] == ["1", "23"],
            0,
        )
        # said after they were flexed as one
        a = L("""for i=r.CountTracks(0)-1,0,-1 do r.DeleteTrack(r.GetTrack(0,i)) end map() local a,b,c=new{track=1},new{track=2},new{track=3,pos=9.5,len=3.8,off=-.5} flex({a,b,c},with{strength=80}) local set=F.sets{a} local h function snd() return str(hear(a)).."#"..str(hear(b)).."#"..str(hear(c)) end
          local d=F.read(set[1]) h=F.hits(d,d.members[1],heard_hits()) if d.members[1].it==c then h=F.hits(d,d.members[2],heard_hits()) end F.move(d,F.plan(d,h),2,d.pos+1.56) F.write(d,F.plan(d,h)) r.Undo_OnStateChangeEx2(0,"before",-1,-1)
          local o={snd()} local text=memo(K(1)) r.Undo_BeginBlock2(0) o[2]=tostring(F.apart{{a,b},c}) o[3]=snd() r.Undo_EndBlock2(0,"Apart",4) o[4]=#F.sets{a}[1]..#F.sets{c}[1]..#F.sets{a,b,c}
          local da,dc=F.read(F.sets{b}[1]),F.read(F.sets{c}[1]) o[5]=table.concat({da.set.strength,dc.set.strength,#da.hand,tostring(da.foreign),tostring(da.mixed),tostring(dc.foreign),table.concat(da.edges," "),table.concat(dc.edges," "),tostring(dc.cut[2])}," ")
          dc.set.quantize=false dc.hand={} F.write(dc,F.plan(dc,F.hits(dc,dc.members[1],heard_hits({.52,.98})))) o[6]=snd() o[7]=marks(K(3)) F.clear(F.read{c}) o[8]=#F.sets{a,b,c}..memo(K(3)) o[9]=tostring(F.together{a,b,c})..#F.sets{a,b,c}
          r.Undo_DoUndo2(0) r.Undo_DoRedo2(0) return table.concat(o,"|")""").split("|")
        T.check(
            "apart after they were flexed as one: the sound stays",
            a[1] == "true" and a[0] == a[2],
            a[:3],
        )
        T.check(
            "  two sets from now on, the same settings, nobody changed anything",
            a[3] == "212"
            and a[4] == "80 80 1 false false false 10.0 10.0 14.0 14.0 9.5 9.5 13.3 13.3 false",
            a[3:5],
        )
        T.check(
            "  one off: its own sound comes back, the others stay",
            a[6] == "" and a[5].split("#")[:2] == a[0].split("#")[:2] and a[5] != a[0],
            a[5:7],
        )
        T.check(
            "  the word outlives Remove Flex, and can be taken back",
            a[7] == "2" and a[8] == "true1",
            a[7:9],
        )


SR = 8000


def sounds(path, events, dur):
    """a recording from events (time, sound, loudness); sound = a list of samples"""
    # no microphone is quite silent
    noise = random.Random(path[-9:])
    d = [noise.gauss(0, 0.003) for _ in range(round(dur * SR))]
    for t, s, g in events:
        a = round(t * SR)
        for i in range(max(0, -a), min(len(s), len(d) - a)):
            d[a + i] += g * s[i]
    k = 0.8 / max(map(abs, d))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(struct.pack(f"<{len(d)}h", *(round(x * k * 32000) for x in d)))


def hit(R, lo, hi, decay, noise, fast, n=1600):
    """a stroke: partials between two pitches and noise. Each one with other phases, as in the air: a clean pulse would look like every other one"""
    P = [(R.uniform(lo, hi) * 2 * math.pi / SR, R.uniform(0, 6.28)) for _ in range(8)]
    return [
        math.exp(-i / (decay * SR)) * sum(math.sin(w * i + p) for w, p in P) / 4
        + noise * R.gauss(0, 1) * math.exp(-i / (fast * SR))
        for i in range(n)
    ]


def kit(path, R, bpm=100, bars=16, style=0):
    """A made-up drummer: each limb has a delay of its own, 12 to 25 ms from the others, all of it 15 ms late, loose by 6 ms. Each microphone hears its drum and, weaker and later, the others;
    the overhead hears all, the room 30 ms later; kickG: gated, nothing but the kick is left. Gives the hits of each microphone, as the ear would find them"""

    def drum(name):
        return hit(
            R,
            *{
                "kick": (45, 190, 0.035, 0.25, 0.006),
                "snare": (170, 900, 0.04, 0.6, 0.06),
                "hat": (2500, 3800, 0.08, 1.0, 0.08),
            }[name],
        )

    q = 60 / bpm
    L = []
    own = {"kick": 0, "snare": R.uniform(0.012, 0.018), "hat": -R.uniform(0.012, 0.02)}
    kicks, rim = [({0, 7, 10}, {4, 12}), ({0, 6, 8, 14}, {4, 12}), ({0, 3, 8, 11}, {4, 12, 15})][
        style % 3
    ]
    for b in range(bars):
        for s in range(16):
            for name, on in (("kick", s in kicks), ("snare", s in rim), ("hat", s % 2 == 0)):
                if on and R.random() < 0.95:
                    L.append(
                        (
                            0.5 + (b * 4 + s / 4) * q + 0.015 + own[name] + R.gauss(0, 0.006),
                            name,
                            R.uniform(0.6, 1),
                            drum(name),
                        )
                    )
    near = {"kick": "kick", "snare": "snare", "hat": "hat"}
    H = {}
    dur = 0.5 + bars * 4 * q + 0.6
    for mic in ("kick", "snare", "hat", "oh", "room", "kickG"):
        ev = []
        for t, n, g, s in L:
            own_ = mic.rstrip("G") == n
            if mic == "oh":
                ev.append((t + 0.003 + 0.0004 * len(n), n, g * 0.8, s))
            elif mic == "room":
                ev += [(t + 0.030, n, g * 0.6, s), (t + 0.041, n, g * 0.3, s)]
            elif own_:
                ev.append((t, n, g, s))
            elif mic != "kickG":
                ev.append((t + 0.0015 + 0.0003 * len(n), n, g * 0.12, s))
        sounds(f"{path}{mic}.wav", [(t, s, g) for t, n, g, s in ev], dur)
        top = max(e[2] for e in ev)
        H[mic] = sorted(
            (t, max(0, g / top))
            for t, n, g, s in ev
            if g > 0.25 * top and not (mic == "room" and g < 0.35 * top)
        )
    return H, dur


def ringing(path, hits, R, dur):
    """Drums that ring on, which no drum by itself does. {path}kick808: a long distorted kick with always the same pitch in place of the real one; {path}crush: a room far away behind a hard
    compressor, where the noise of the room is as loud as the stroke. hits: those of the kit"""
    a, x = 0, []
    for i in range(SR):
        a += 2 * math.pi * (52 + 60 * math.exp(-i / (0.02 * SR))) / SR
        x.append(math.tanh(4 * math.sin(a) * math.exp(-i / (0.45 * SR))) * min(1, (SR - i) / 800))
    sounds(path + "kick808.wav", [(t, x, 0.4 + 0.6 * g) for t, g in hits["kickG"]], dur)
    n = round(dur * SR)
    d = [0.0] * n
    for t, g in hits["room"]:
        low = 0.0
        # dull noise that dies away
        for i in range(min(SR // 2, n - round(t * SR))):
            low += 0.35 * (R.gauss(0, 1) - low)
            d[round(t * SR) + i] += g * low * math.exp(-i / (0.12 * SR))
    level = 0.0
    top = max(map(abs, d))
    o = []
    # 12:1 from -34 dB
    for v in d:
        level = max(abs(v) / top, level * math.exp(-1 / (0.08 * SR)))
        o.append(v * min(1, (0.02 / max(level, 1e-6)) ** 0.92))
    sounds(path + "crush.wav", [(0, o, 1 / max(map(abs, o)))], dur)
    hits["kick808"] = hits["kickG"]
    hits["crush"] = hits["room"]


def line(path, R, bpm=100, bars=16, held=True, start=0.5, notes=14):
    """another player: a bass that holds its notes, or a hand drum. Loose in his own way"""
    q = 60 / bpm
    ev = []
    H = []
    for b in range(bars):
        for s in range(8):
            if R.random() < 0.85:
                f = 82.4 * 2 ** (R.randrange(notes) / 12) * R.uniform(0.995, 1.005)
                n = round(0.45 * q * SR)
                t = 0.5 + (b * 4 + s / 2) * q + R.gauss(0.004, 0.016)
                g = R.uniform(0.7, 1)
                P = [
                    (
                        f * k * R.uniform(0.998, 1.002) * 2 * math.pi / SR,
                        R.uniform(0, 6.28),
                        R.uniform(0.5, 1) / k,
                    )
                    for k in range(1, 9)
                ]
                x = (
                    [
                        min(1, i / 16, (n - i) / 80)
                        * math.exp(-i / (0.9 * SR))
                        * (
                            sum(c * math.sin(a * i + b) for a, b, c in P)
                            + R.gauss(0, 1) * (0.05 + 0.3 * math.exp(-i / 40))
                        )
                        for i in range(n)
                    ]
                    if held
                    else hit(R, 200, 700, 0.03, 0.4, 0.01)
                )
                ev.append((t, x, g))
                H.append((t, g))
    sounds(path, ev, 0.5 + bars * 4 * q + 0.6)
    return H


def lua_hits(l):
    return (
        "{"
        + ",".join(
            "{t=%.6f,s=%.6f,v=%.3f,l=%.2f}" % (t, t, min(1, g), 20 * math.log10(max(g, 0.01)))
            for t, g in l
        )
        + "}"
    )


def kits(T, seed=11):
    """a kit stays one whatever its microphones hear; a held sound is another player; what is held gets a longer crossfade"""
    R = random.Random(int(os.environ.get("CASE") or seed))
    with Flex(T) as f:
        L = f.L
        D = f.r.dir
        H = {}
        dur = 0
        for k in range(3):
            h, dur = kit(f"{D}/k{k}", R, style=k)
            ringing(f"{D}/k{k}", h, R, dur)
            H.update({f"k{k}{m}": x for m, x in h.items()})
        H["bass"] = line(D + "/bass.wav", R)
        H["bass2"] = line(D + "/bass2.wav", R)
        H["conga"] = line(D + "/conga.wav", R, held=False)
        H["drone"] = line(D + "/drone.wav", R, notes=1)
        L("HH={" + ",".join(f"{n}={lua_hits(x)}" for n, x in H.items()) + "}")
        PRE = f"""local DUR={dur:.4f} local function put(names,a,b) wipe() while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end map{{0,100,4,4}} a,b=a or 0,b or DUR local set,lists={{added={{}}}},{{}} for i,n in ipairs(names) do set[i]=new{{track=i,file=n,pos=a,len=b-a,off=a}} lists[i]={{}} for _,h in ipairs(HH[n]) do if h.t>a+.02 and h.t<b-.02 then table.insert(lists[i],h) end end end return set,lists end
        local function show(names,set,P) local o={{}} for i,p in ipairs(P or {{}}) do local s={{}} for k,it in ipairs(p) do for j,x in ipairs(set) do if x==it then s[k]=names[j] end end end o[i]=table.concat(s,"+") end return table.concat(o,"/") end
        local function mix(lists) local all={{}} for _,l in ipairs(lists) do for _,h in ipairs(l) do all[#all+1]=h end end table.sort(all,function(x,y) return x.t<y.t end) local o={{}} for _,h in ipairs(all) do local p=o[#o] if p and h.t-p.t<.012 then p.v=math.max(p.v,h.v) p.l=math.max(p.l,h.l) else o[#o+1]={{t=h.t,v=h.v,l=h.l}} end end return o end
        local function fade(it) return string.format("%.4f",r.GetMediaItemTakeInfo_Value(r.GetActiveTake(it),"F_STRETCHFADESIZE")) end
        local function quant(set,lists,more) local d=F.read(set) d.set.quantize=true d.set.leave=0 for k,v in pairs(more or {{}}) do d.set[k]=v end local p=F.plan(d,mix(lists)) return F.write(d,p),d,p end """
        q = lambda l: "{" + ",".join(f'"{x}"' for x in l) + "}"
        SETS_ = [
            ["kick", "snare", "hat", "oh", "room"],
            ["kickG", "snare", "oh"],
            ["kickG", "oh"],
            ["kickG", "oh", "room"],
            ["kickG", "snare", "hat", "oh", "room"],
            ["kick", "snare"],
            ["kick", "hat"],
            ["kick", "room"],
            ["kickG", "snare", "hat"],
        ]
        a = L(
            PRE
            + "local o,may={},0 for _,n in ipairs{"
            + ",".join(q([f"k{k}{m}" for m in s]) for k in range(3) for s in SETS_)
            + '} do for _,c in ipairs{{},{0,13},{12,26},{25,DUR}} do local set,lists=put(n,c[1],c[2]) local P=F.parts(set,lists) if #P>1 then o[#o+1]=show(n,set,P) elseif P[1].maybe then may=may+1 end end end return may.."|"..table.concat(o," ")',
            110,
        ).split("|")
        T.check(
            f'three kits, nine choices of microphones, also gated and with a late room, whole and in parts: never taken apart (of 108 {a[0]} "maybe")',
            a[1] == "",
            a,
        )
        a = L(
            PRE
            + 'local o={} for _,n in ipairs{{"k0kick","k0snare","k0oh","k0room","bass"},{"k1kickG","k1oh","bass"},{"k0kick","k0oh","conga"},{"bass","bass2"}} do local set,lists=put(n) local P=F.parts(set,lists) o[#o+1]=show(n,set,P)..">"..show(n,set,P[1].maybe) end return table.concat(o,"|")',
            110,
        ).split("|")
        T.check("a kit and a bass: two players", a[0] == "k0kick+k0snare+k0oh+k0room/bass>", a[0])
        T.check("  also when the kick is gated", a[1].startswith("k1kickG+k1oh/bass>"), a[1])
        T.check(
            "a kit and a hand drum, could be one kit: together, and the two are told as maybe",
            a[2] == "k0kick+k0oh+conga>k0kick+k0oh/conga",
            a[2],
        )
        T.check("two basses: two players", a[3] == "bass/bass2>", a[3])
        # the same microphones as channels of one file: each region plays one of them
        names = ["k0kick", "k0snare", "k0oh", "bass"]
        tracks = []
        for n in names:
            with wave.open(f"{D}/{n}.wav") as w:
                tracks.append(struct.unpack(f"<{w.getnframes()}h", w.readframes(w.getnframes())))
        with wave.open(D + "/all.wav", "wb") as w:
            w.setparams((4, 2, SR, 0, "NONE", ""))
            w.writeframes(b"".join(struct.pack("<4h", *v) for v in zip(*tracks)))
        a = L(
            PRE
            + f"""local n={q(names)} local set,lists=put(n) for i,it in ipairs(set) do local k=r.GetActiveTake(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{D}/all.wav]])) r.SetMediaItemTakeInfo_Value(k,"I_CHANMODE",i+2) end F.test.forget() local P=F.parts(set,lists) local o={{show(n,set,P)}}
          for i=1,4,3 do local d=F.read{{set[i]}} local held,plays=F.test.held(d.members[1],lists[i],function(f) return f and f() end) o[#o+1]=tostring(held)..","..tostring(plays) end return table.concat(o," ")""",
            110,
        ).split()
        T.check(
            "  also when all of them are channels of one file",
            a[0] == "k0kick+k0snare+k0oh/bass" and a[1].startswith("false") and a[2] == "true,true",
            a,
        )
        # a kit with a drum that rings on
        LOUD = [
            ["kick808", "snare", "oh", "room"],
            ["kick808", "oh"],
            ["kick808", "snare", "hat"],
            ["kickG", "crush"],
            ["kickG", "snare", "oh", "crush"],
            ["kick808", "snare", "crush"],
            ["snare", "crush"],
        ]
        a = L(
            PRE
            + "local o,may={},0 for _,n in ipairs{"
            + ",".join(q([f"k{k}{m}" for m in s]) for k in range(3) for s in LOUD)
            + '} do for _,c in ipairs{{},{0,18},{18,DUR}} do local set,lists=put(n,c[1],c[2]) local P=F.parts(set,lists) if #P>1 then o[#o+1]=show(n,set,P) elseif P[1].maybe then may=may+1 end end end return may.."|"..table.concat(o," ")',
            110,
        ).split("|")
        T.check(
            f'three kits with a long 808 for a kick or a crushed room: never taken apart (of 63 {a[0]} "maybe")',
            a[1] == "" and int(a[0]) > 0,
            a,
        )
        a = L(
            PRE
            + 'local o={} for _,n in ipairs{{"k0kick808","k0snare","k0oh","bass"},{"k1kickG","k1crush","bass"},{"k0kickG","k0oh","drone"}} do local set,lists=put(n) local P=F.parts(set,lists) o[#o+1]=show(n,set,P)..">"..show(n,set,P[1].maybe) end return table.concat(o,"|")',
            110,
        ).split("|")
        T.check(
            "  the bass beside such a kit: another player",
            a[0].split(">")[0].endswith("/bass")
            and a[0].count("/") <= 2
            and a[1].split(">")[0].endswith("/bass"),
            a[:2],
        )
        T.check(
            "a bass that plays one note only could be such a kick: together, and told as maybe",
            a[2] == "k0kickG+k0oh+drone>k0kickG+k0oh/drone",
            a[2],
        )
        a = L(
            PRE
            + 'local o={} for _,n in ipairs{"k0kick808","k0crush","bass","drone"} do local set,lists=put{n} local d=F.read(set) local held,plays=F.test.held(d.members[1],lists[1],function(f) return f and f() end) o[#o+1]=tostring(held)..","..tostring(plays) end return table.concat(o," ")',
            110,
        ).split()
        T.check(
            "  an 808, a crushed room and such a bass are held, but nobody plays notes there",
            a == ["true,false", "true,false", "true,true", "true,false"],
            a,
        )
        a = L(
            PRE
            + 'local n={"k0kick","k0snare","k0oh","k0room","bass"} local set,lists=put(n) F.test.forget() local turns,last,up,most=0,-1,true,0 local P repeat local t=r.time_precise() local far P,far=F.parts(set,lists,.004) most=math.max(most,r.time_precise()-t) turns=turns+1 if not P then up=up and far>=last and far<1 last=far end until P or turns>5000 local again=F.parts(set,lists,.004)==P return table.concat({turns,tostring(up),tostring(again),show(n,set,P),string.format("%.1f",most*1000)}," ")',
            110,
        ).split()
        T.check(
            f"in slices: {a[0]} of them, {a[4]} ms at most, the same answer",
            int(a[0]) > 3
            and a[1] == a[2] == "true"
            and a[3] == "k0kick+k0snare+k0oh+k0room/bass"
            and float(a[4]) < 60,
            a,
        )
        a = L(
            PRE
            + 'local n={"k0kickG","k0oh","conga"} local set,lists=put(n) local P=F.parts(set,lists) local m=P[1].maybe local ok=m and F.apart(m,lists) local s=F.sets{set[1],set[3]} return tostring(ok).." "..#s.." "..show(n,set,s)..tostring(P[1]==set)'
        ).split()
        T.check(
            "  F.apart takes the maybe as it is",
            a[0] == "true" and int(a[1]) >= 2 and a[2].endswith("true"),
            a,
        )
        # flexed apart, then cut into pieces with few hits each
        a = L(
            PRE
            + 'local n={"k0oh","bass"} local set,lists=put(n) quant({set[1]},{lists[1]}) quant({set[2]},{lists[2]}) local m={} for i=1,2 do local x=r.SplitMediaItem(set[i],14.4) r.SplitMediaItem(x,16.8) m[i]=x end local o={} m.added={} for i=1,2 do local l={} for _,h in ipairs(lists[i]) do if h.t>14.42 and h.t<16.78 then l[#l+1]=h end end lists[i]=l end o[1]=show(n,m,F.parts(m,lists)) o[2]=show(n,m,F.parts(m,{})) F.together(m) o[3]=show(n,m,F.parts(m,lists)) return table.concat(o," ").." "..#lists[1].." "..#lists[2]'
        ).split()
        T.check(
            f"flexed apart, then a piece with {a[-2]} and {a[-1]} hits: still two",
            a[0] == "k0oh/bass",
            a,
        )
        T.check("  also before the hits are known", a[1] == "k0oh/bass", a)
        T.check("  until the user says together", a[2] == "k0oh+bass", a)
        # held sounds
        a = L(
            PRE
            + 'local o={} for _,n in ipairs{{"bass"},{"bass2"},{"conga"},{"k0kick","k0snare","k0oh","k0room"},{"k1kickG"},{"k2room"},{"k0kick","bass"}} do local set,lists=put(n) local s=fade(set[1]) quant(set,lists) s=s..">"..fade(set[1]) local d=F.read(set) F.clear(d) o[#o+1]=s..">"..fade(set[1]) end return table.concat(o," ")',
            110,
        ).split()
        T.check(
            "a bass gets a crossfade of 25 ms at its markers, and the old one back",
            a[0] == a[1] == "0.0025>0.0250>0.0025",
            a,
        )
        T.check(
            "  drums, one microphone or all, and a kit with a bass: as before",
            a[2:] == ["0.0025>0.0025>0.0025"] * 5,
            a,
        )
        a = L(
            PRE
            + """local set,lists=put{"bass"} local it=set[1] local k=r.GetActiveTake(it) local o={} local function say(s) o[#o+1]=s end r.SetMediaItemTakeInfo_Value(k,"F_STRETCHFADESIZE",.004) r.Undo_OnStateChangeEx2(0,"a",-1,-1)
          r.Undo_BeginBlock2(0) quant(set,lists) r.Undo_EndBlock2(0,"Flex",4) say(fade(it)) r.Undo_DoUndo2(0) say(fade(I(1))) r.Undo_DoRedo2(0) it=I(1) say(fade(it))
          local d=F.read{it} d.set.quantize=false F.write(d,F.plan(d,{})) say(fade(it)) d=F.read{it} d.set.quantize=true F.write(d,F.plan(d,{})) say(fade(it)) say(tostring(d.ring))
          d.set.on=false F.write(d,F.plan(d,{})) say(fade(it)) d.set.on=true F.write(d,F.plan(d,{})) say(fade(it))
          local x=r.SplitMediaItem(it,14.4) say(fade(x)) F.clear(F.read{x}) say(fade(x)) say(fade(it))
          r.SetMediaItemTakeInfo_Value(r.GetActiveTake(it),"F_STRETCHFADESIZE",.01) d=F.read{it} d.set.strength=70 F.write(d,F.plan(d,{})) say(fade(it)) d=F.read{it} d.set.strength=80 F.write(d,F.plan(d,{})) say(fade(it)) F.clear(F.read{it}) say(fade(it)) return table.concat(o," ")"""
        ).split()
        T.check("  undo and redo", a[:3] == ["0.0250", "0.0040", "0.0250"], a)
        T.check(
            "  Quantize off and Flex off: the old one, on again: 25 ms",
            a[3:5] == ["0.0040", "0.0250"] and a[5] == "1" and a[6:8] == ["0.0040", "0.0250"],
            a,
        )
        T.check(
            "  a split piece has it too, and its old one comes back alone",
            a[8:11] == ["0.0250", "0.0040", "0.0250"],
            a,
        )
        T.check("  what somebody chooses after Flex stays", a[11:] == ["0.0100"] * 3, a)
        a = L(
            PRE
            + """local set,lists=put{"bass"} quant(set,lists) local o={} local few={{}} for i=1,#lists[1],3 do few[1][#few[1]+1]=lists[1][i] end for _,g in ipairs{"1/8","1/4","1/16"} do local d=F.read(set) d.set.grid=g d.set.sense=20 F.write(d,F.plan(d,mix(few))) o[#o+1]=d.ring..fade(set[1]) end
          set,lists=put{"k0oh"} quant(set,lists) for _,g in ipairs{"1/8","1/4"} do local d=F.read(set) d.set.grid=g F.write(d,F.plan(d,mix(lists))) o[#o+1]=d.ring..fade(set[1]) end return table.concat(o," ")"""
        ).split()
        T.check(
            "  decided once: other settings and hits change nothing",
            a == ["10.0250"] * 3 + ["00.0025"] * 2,
            a,
        )


def shift(T):
    """early or late as a whole; F.shift; laid back; loose"""
    with Flex(T) as f:
        L = f.L
        clicks(f.r.dir + "/l.wav", [], 60.0)
        BAND = """local function G(s) return math.sqrt(-2*math.log(1-math.random()))*math.cos(6.2831853*math.random())*s end
        -- limb: ms of kick, snare and hat; common: ms of all; loose: ms; ghost: soft sixteenths between, swung by so many ms
        local function band(o) local H={} for b=0,(o.bars or 16)-1 do for s=0,15 do local on={(s==0 or s==7 or s==10) and 1,(s==4 or s==12) and 2,s%2==0 and 3,o.ghost and s%4==3 and 4} for l=1,4 do if on[l] and math.random()<.95 then H[#H+1]={t=2+b*2+s*.125+((o.limb or {0,0,0})[l] or o.ghost or 0)/1000+((o.common or 0)+G(o.loose or 5))/1000,v=l==4 and .4 or .8,l=({-4,-3,-8,-18})[l]} end end end end
          table.sort(H,function(x,y) return x.t<y.t end) local m={} for _,h in ipairs(H) do local p=m[#m] if p and h.t-p.t<.012 then p.l=math.max(p.l,h.l) p.v=math.max(p.v,h.v) else m[#m+1]=h end end return m end
        local function doc(H,set) wipe() map() local it=new{file="l",pos=0,len=44} local d=F.read{it} d.set.quantize=true for k,v in pairs(set or {}) do d.set[k]=v end return d,F.plan(d,H),it end
        local function say(d,p) local a=F.fit(d,p) return string.format("%.2f:%s:%s:%s",a.fit or 9,a.better and a.better.grid or "-",a.shift and string.format("%.1f",a.shift) or "-",tostring(a.loose or "-")) end """
        a = L(
            BAND
            + 'math.randomseed(1) local o={} for _,c in ipairs{0,3,12,-16,25,-25,40} do o[#o+1]=say(doc(band{common=c,limb={9,14,0}})) end return table.concat(o," ")'
        ).split()
        V = [x.split(":") for x in a]
        T.check(
            "late or early as a whole, by the middle of all limbs: told to 3 ms",
            [v[2] for v in V[:2]] == ["-", "-"]
            and all(
                v[2] != "-" and abs(float(v[2]) - c - 3.5) < 3
                for v, c in zip(V[2:], (12, -16, 25, -25, 40))
            ),
            a,
        )
        T.check(
            "  and the grid still fits, no other one is offered",
            all(float(v[0]) < 0.5 and v[1] == "-" and v[3] == "-" for v in V),
            a,
        )
        a = L(
            BAND
            + 'math.randomseed(2) local o={} for c=1,60 do local d,p=doc(band{loose=3+c%20,bars=8}) o[#o+1]=F.fit(d,p).shift and 1 or 0 end local n=0 for _,x in ipairs(o) do n=n+x end local H=band{loose=4} for i,h in ipairs(H) do h.t=h.t+(i/#H-.5)*.08 end local x=say(doc(H)) H=band{loose=4} for i,h in ipairs(H) do if i>#H/2 then h.t=h.t+.03 end end return n.." "..x.." "..say(doc(H))'
        ).split()
        T.check(
            "60 loose takes on the grid, one that drifts across it, one that is late in its second half only: no shift",
            a[0] == "0" and a[1].split(":")[2] == "-" and a[2].split(":")[2] == "-",
            a,
        )
        a = L(
            BAND
            + 'math.randomseed(3) local o={say(doc(band{loose=27}))} local n,l=0,0 for c=1,200 do local H={} for i=1,120 do H[i]={t=2+math.random()*32,v=.5,l=-5} end table.sort(H,function(x,y) return x.t<y.t end) local d,p=doc(H) local a=F.fit(d,p) if a.loose then l=l+1 end if a.shift then n=n+1 end end return o[1].." "..l.." "..n'
        ).split()
        T.check(
            'played to the grid, but very loosely: loose, that is not "no grid"',
            float(a[0].split(":")[0]) > 0.6 and a[0].endswith(":-:-:true"),
            a,
        )
        T.check(
            "  200 takes with places by chance: never loose, never a shift", a[1:] == ["0", "0"], a
        )
        # moving it
        a = L(
            BAND
            + """math.randomseed(4) local H=band{common=25} local d,p,it=doc(H,{quantize=false}) local two=new{track=2,file="l",pos=0,len=44} for _,x in ipairs{it,two} do r.SetMediaItemInfo_Value(x,"D_POSITION",1) end local o={} local function P(x) return string.format("%.6f",V(x,"D_POSITION")) end
          for _,h in ipairs(H) do h.t=h.t+1 end d=F.read{it,two} d.set.quantize=false p=F.plan(d,H) F.move(d,p,3,p.points[3].t1+.02) p=F.plan(d,H) F.write(d,p) local m,sound=marks(K(1)),F.fit(d,p).shift r.Undo_OnStateChangeEx2(0,"a",-1,-1)
          local ms=F.fit(d,p).shift r.Undo_BeginBlock2(0) local ok,why=F.shift({it,two},ms) r.Undo_EndBlock2(0,"Shift",-1) o[1]=tostring(ok) o[2]=string.format("%.7f",math.abs(1-ms/1000-V(it,"D_POSITION"))+math.abs(V(it,"D_POSITION")-V(two,"D_POSITION"))) o[3]=tostring(marks(K(1))==m)
          local e=F.read(F.sets{it}[1]) local q=F.plan(e,{}) o[4]=#e.hand..tostring(e.foreign)..tostring(F.same(e,q)) o[5]=tostring(F.fit(e,q).shift or 0) r.Undo_DoUndo2(0) o[6]=P(I(1))..","..P(I(2)) o[7]=tostring(marks(K(1))==m) return table.concat(o," ")"""
        ).split()
        T.check(
            "F.shift: both regions earlier by that much, the markers as before",
            a[0] == "true" and float(a[1]) < 1e-6 and a[2] == "true",
            a,
        )
        T.check(
            "  what the hand did is still known, and nothing is left to shift",
            a[3] == "1falsetrue" and a[4] == "0",
            a,
        )
        T.check("  one step back", a[5] == "1.000000,1.000000" and a[6] == "true", a)
        a = L("""wipe() map() local o={} local function mk(t,p,l,off) return new{track=t,file="l",pos=p,len=l,off=off or 5} end local a,b,c,d=mk(1,2,3),mk(2,2,3),mk(1,8,3),mk(1,5.01,1) for _,x in ipairs{a,b,c} do r.SetMediaItemInfo_Value(x,"I_GROUPID",5) end r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(c,true) r.Main_OnCommand(40311,0)
          local function go(l,ms) local ok,why=F.shift(l,ms) o[#o+1]=(ok and "yes" or why:match("^(.-)%.")).." "..string.format("%.3f %.3f %.3f %.3f",V(a,"D_POSITION"),V(b,"D_POSITION"),V(c,"D_POSITION"),V(d,"D_POSITION")) end
          go({a,b},20) go({a,b},-40) go({a,b,d},-20) go({a,b},2100) o[#o+1]=tostring(r.IsMediaItemSelected(c) and r.CountSelectedMediaItems(0)==1 and r.GetToggleCommandState(40311)==1 and r.GetToggleCommandState(1156)==1) r.Main_OnCommand(40309,0)
          r.SetMediaItemInfo_Value(d,"D_POSITION",4.99) go({a,b},20) r.SetMediaItemInfo_Value(d,"D_POSITION",6) r.SetMediaItemInfo_Value(b,"C_LOCK",1) go({a,b},20) r.SetMediaItemInfo_Value(b,"C_LOCK",0)
          local tr=r.GetTrack(0,0) r.SetOnlyTrackSelected(tr) r.Main_OnCommand(40406,0) local e=r.GetTrackEnvelopeByName(tr,"Volume") r.InsertEnvelopePoint(e,3,.5,0,0,false,false) local was=r.GetToggleCommandState(40070) for _,w in ipairs{0,1} do if r.GetToggleCommandState(40070)~=w then r.Main_OnCommand(40070,0) end F.shift({a,b},20) local s="" for i=0,r.CountEnvelopePoints(e)-1 do local _,t,v=r.GetEnvelopePoint(e,i) if math.abs(v-.5)<1e-6 and s=="" then s=string.format("%.3f",t) end end o[#o+1]=s end if r.GetToggleCommandState(40070)~=was then r.Main_OnCommand(40070,0) end r.Main_OnCommand(40406,0)
          r.SetMediaItemInfo_Value(d,"D_POSITION",V(a,"D_POSITION")+3) o[#o+1]=select(2,F.shift({a,b},20)) o[#o+1]=string.format("%.3f",V(a,"D_POSITION")) r.SetMediaItemInfo_Value(d,"D_POSITION",20) local m=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),V(a,"D_POSITION")+3,V(a,"D_POSITION")+4) o[#o+1]=select(2,F.shift({a,b},20)) r.DeleteTrackMediaItem(r.GetTrack(0,0),m) r.SetMediaItemInfo_Value(d,"D_POSITION",V(a,"D_POSITION")+3)
          o[#o+1]=tostring(F.shift({a,b,d},20)) o[#o+1]=string.format("%.6f",V(d,"D_POSITION")-V(a,"D_POSITION")-3) return table.concat(o,"|")""").split(
            "|"
        )
        T.check(
            "  only these regions, though grouped with others and with ripple editing on",
            a[0] == "yes 1.980 1.980 8.000 5.010"
            and a[2] == "yes 2.000 2.000 8.000 5.030"
            and a[4] == "true",
            a,
        )
        T.check(
            "  no: over the next one, before the beginning, out of a crossfade, locked",
            a[1] == "It would lie over the region next to it 1.980 1.980 8.000 5.010"
            and a[3].startswith("One of the regions would begin before the start")
            and a[5].startswith("It is crossfaded")
            and a[6].startswith("One of these regions is locked"),
            a,
        )
        T.check(
            "  automation stays or goes along, as chosen in REAPER", a[7:9] == ["3.000", "2.980"], a
        )
        T.check(
            "  no: a region that touches it would leave a gap; one that cannot be flexed is not one to select; both together: no gap",
            a[9].startswith("It touches the region next to it")
            and a[9].endswith("Select both, then they move together.")
            and a[10] == "1.960"
            and a[11].endswith("Move them by hand.")
            and a[12] == "true"
            and abs(float(a[13])) < 1e-5,
            a,
        )
        # laid back
        FEEL_ = """local function feel(o,set) local d,p=doc(band(o),set) local w=F.feel(d,p) local s={} for i,q in ipairs(w and w.steps or {}) do s[i]=q.step..":"..string.format("%.0f",q.ms) end return #s>0 and table.concat(s,",") or "-" end """
        a = L(
            BAND
            + FEEL_
            + 'math.randomseed(5) local o={} for _,c in ipairs{{limb={0,14,0},loose=9},{limb={0,14,0},loose=9,common=20},{limb={0,-14,0},loose=9,common=20},{limb={0,14,0},loose=6,common=-20,ghost=25},{limb={0,5,0},loose=3},{limb={0,0,0},loose=6,ghost=30},{limb={0,0,0},loose=9,common=25}} do o[#o+1]=feel(c) end return table.concat(o," ")'
        ).split()
        late = lambda s, sign: (
            bool(re.fullmatch(r"5:(-?\d+),13:(-?\d+)", s))
            and all(9 < sign * int(x.split(":")[1]) < 20 for x in s.split(","))
        )
        T.check(
            "2 and 4 are 14 ms late, the take is loose: offered, also when all of it is late or early, and with swung ghost notes",
            late(a[0], 1) and late(a[1], 1) and late(a[2], -1) and late(a[3], 1),
            a,
        )
        T.check("  5 ms, swung ghost notes alone, all of it late: no offer", a[4:] == ["-"] * 3, a)
        a = L(
            BAND
            + FEEL_
            + 'math.randomseed(8) local o={} for _,x in ipairs{8,1.5} do local H=band{loose=x,bars=20} for _,h in ipairs(H) do if math.floor((h.t-2)/.125+.5)%16==10 then h.t=h.t+.018 end end local d,p=doc(H) local w=F.feel(d,p) o[#o+1]=w and #w.steps..":"..w.steps[1].step or "-" end for _,ms in ipairs{5,11} do local H=band{loose=3} for _,h in ipairs(H) do if math.floor((h.t-2)/.125+.5)%8==4 then h.t=h.t+ms/1000 end end local d,p=doc(H) o[#o+1]=F.feel(d,p) and "yes" or "no" end return table.concat(o," ")'
        ).split()
        T.check(
            "  one single step late: only offered when all the rest is very tight",
            a[:2] == ["-", "1:11"],
            a,
        )
        T.check(
            "  all of 2 and 4 are 5 ms late: too little, 11 ms: offered", a[2:] == ["no", "yes"], a
        )
        a = nums(
            L(
                BAND
                + """math.randomseed(6) local o={} for _,c in ipairs{{0,14},{20,14},{-15,-12}} do local d,p=doc(band{common=c[1],limb={0,c[2],0},loose=8},{feel=true,leave=0}) local a,b={},{} for _,q in ipairs(p.points) do local z=q.second and 1 or math.floor((q.t0-2)/.125+.5) local off=(q.t1-2-z*.125)*1000 local was=(q.t0-2-z*.125)*1000 if z%8==4 then a[#a+1]={off,was} elseif z%2==0 then b[#b+1]={off,was} end end for k=2,1,-1 do for _,l in ipairs{a,b} do table.sort(l,function(x,y) return x[k]<y[k] end) l.m=l[(#l+1)//2][k] end o[#o+1]=string.format("%.2f",a.m-b.m) end end return table.concat(o," ")"""
            )
        )
        T.check(
            "  switched on, 2 and 4 stay as far behind (or before) the others as they were played, to 3 ms",
            all(abs(a[i]) > 8 and abs(a[i] - a[i + 1]) < 3 for i in (0, 2, 4)),
            a,
        )


def feel(T):
    """what is done on purpose stays, second hits, the default"""
    with Flex(T) as f:
        L = f.L
        clicks(f.r.dir + "/l.wav", [], 24.0)
        BAND = """local function G(s) return math.sqrt(-2*math.log(1-math.random()))*math.cos(6.2831853*math.random())*s end
        local function sd(l) local m=0 for _,x in ipairs(l) do m=m+x/#l end local v=0 for _,x in ipairs(l) do v=v+(x-m)^2/#l end return m,math.sqrt(v) end
        local function long(H) wipe() local it=new{file="l",pos=0,loop=true,len=H[#H].t+1} return F.read{it} end
        local function band(bars,late,loose) local H={} for b=0,bars-1 do for s=0,15 do local snare=s==4 or s==12 if snare or s%8==0 or s==10 or s%2==0 then H[#H+1]={t=2+b*2+s*.125+((snare and late or 0)+G(loose))/1000,v=.8,l=-10,snare=snare} end end end return H end """
        a = nums(
            L(
                BAND
                + 'math.randomseed(3) map() local o={} for _,late in ipairs{13,0,-12} do for _,feel in ipairs{false,true} do local H=band(24,late,4) local d=long(H) d.set.quantize=true d.set.feel=feel local p=F.plan(d,H) local k,s,left,line={},{},0,0 for _,q in ipairs(p.points) do local z=math.floor((q.t0-2)/.125+.5)%16 local off=(q.t1-(2+math.floor((q.t0-2)/.125+.5)*.125))*1000 if z==4 or z==12 then s[#s+1]=off elseif z%2==0 then k[#k+1]=off end left=math.max(left,math.abs(q.left)) line=math.max(line,math.abs(q.left_line-off)) end local a,b=sd(k) local c,e=sd(s) for _,x in ipairs{c-a,b,e,left,line} do o[#o+1]=string.format("%.2f",x) end end end return table.concat(o," ")'
            )
        )
        a = [a[i : i + 5] for i in range(0, 30, 5)]
        T.check("snare 13 ms late, without feel it goes to the line", abs(a[0][0]) < 1.5, a[0])
        T.check(
            "  with feel it stays late, the others as tight as before",
            10 < a[1][0] < 15.5 and a[1][1] < a[0][1] + 1 and a[1][2] < 4,
            a[:2],
        )
        T.check("  straight playing: feel changes nothing to speak of", abs(a[3][0]) < 2, a[3])
        T.check("  early on purpose stays early", -15 < a[5][0] < -9, a[5])
        T.check("  p.left_line is the way to the line", all(x[4] < 0.01 for x in a), a)
        a = L(
            BAND
            + 'math.randomseed(3) map() local o={} for _,late in ipairs{13,0} do local H=band(24,late,4) local d=long(H) local w=F.feel(d,F.plan(d,H)) local s={} for i,q in ipairs(w and w.steps or {}) do s[i]=string.format("%d:%.0f:%d",q.step,q.ms,q.n) end o[#o+1]=table.concat(s," ")..(w and string.format(" %.0f",w.ms) or "none") end return table.concat(o,"|")'
        ).split("|")
        T.check(
            "it is offered for the late snare, for steps 5 and 13",
            re.fullmatch(r"5:1\d:24 13:1\d:24 1\d", a[0]),
            a,
        )
        T.check("  not for the straight one", a[1] == "none", a)
        a = L(
            BAND
            + 'math.randomseed(3) map() local H=band(24,13,4) local d=long(H) d.set.quantize,d.set.feel=true,true F.write(d,F.plan(d,H)) local e=F.read(F.sets{I(1)}[1]) local p=F.plan(e,H) local o={tostring(e.set.feel),tostring(F.same(e,p)),F.defaults().leave,tostring(F.defaults().feel)} local s=memo(K(1)):gsub(";feel=yes",""):gsub("leave=%d+","leave=10") r.GetSetMediaItemTakeInfo_String(K(1),"P_EXT:reapertino_flex",s,true) e=F.read{I(1)} o[#o+1]=tostring(e.set.feel)..e.set.leave return table.concat(o," ")'
        )
        T.check(
            "remembered; an old text is still read and keeps its value; 5 ms is the default",
            a == "true true 5 false false10",
            a,
        )
        # thousands of takes without intention
        SIM = r"""math.randomseed(17) local bad,ex=0,"" for c=1,%d do local kind="%s" local bpm=math.random(60,180) local q=60/bpm map{0,bpm,4,4} local bars=math.random(6,30) local sd=math.random()*10+2 local step=({.25,.25,.5})[math.random(3)] local n=math.floor(4/step)
          local pat={} for j=0,n-1 do pat[j]=math.random()<.75 and (math.random()<.3 and .6 or 1) or 0 end local H,walk={},0 local per,amp=math.random(8,60),math.random(10,60) local late=kind=="late" and G(15) or 0
          for b=0,bars-1 do for j=0,n-1 do walk=walk*.98+G(3) if math.random()<pat[j] then local d=G(sd)+late if kind=="outliers" and math.random()<.15 then d=d+G(30) elseif kind=="drift" then d=d+amp*math.sin((b*4+j*step)*1.5708/per) elseif kind=="wander" then d=d+walk end H[#H+1]={t=(b*4+j*step+4)*q+d/1000,v=math.random(),l=-math.random()*20} end end end
          table.sort(H,function(x,y) return x.t<y.t end) if #H>0 then local d=long(H) d.set.grid=step==.5 and "1/8" or "1/16" local w=F.feel(d,F.plan(d,H)) if w then bad=bad+1 ex=ex..string.format(" [%%d bars, loose %%.0f, step %%d %%.0f ms]",bars,sd,w.steps[1].step,w.ms) end end end return bad..ex"""
        for kind in ("loose", "outliers", "drift", "wander", "late"):
            a = L(BAND + SIM % (240, kind), 90)
            T.check(f"240 {kind} takes: no intention claimed", a == "0", a)
        # soft second attacks behind the hits say nothing about the grid, however the grid is set
        a = L(
            """map() local o={} for _,c in ipairs{{8,.5,"1/16",.03},{8,.5,"1/4",.03},{16,.5,"1/8",.02},{48,.125,"1/4",9},{48,.125,"1/16",.03}} do wipe() local it=new{file="l",pos=0,len=20} local d=F.read{it} d.set.grid=c[3] local H={} for i=0,c[1]-1 do local t=2+i*c[2]+(i%3-1)*.004 H[#H+1]={t=t,v=.9,l=-6} if c[4]<1 then H[#H+1]={t=t+c[4],v=.3,l=-20} end end local f=F.fit(d,F.plan(d,H)) o[#o+1]=string.format("%d %s %.2f %s",f.n,c[3],f.fit or 9,f.better and f.better.grid or "-") end return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "eight beats, each with a soft second attack 30 ms later: the grid fits",
            a[0].startswith("8 1/16 0.")
            and float(a[0].split()[2]) < 0.2
            and a[0].endswith("-")
            and float(a[1].split()[2]) < 0.1
            and float(a[2].split()[2]) < 0.2,
            a,
        )
        T.check(
            "  sixteenths beside 1/4: 1/16 is still offered; with second attacks they fit",
            a[3].startswith("48 1/4") and a[3].endswith("1/16") and float(a[4].split()[2]) < 0.2,
            a,
        )
        # a second hit beside the one on the line
        a = L(
            """map() wipe() local it=new{file="l",pos=0,len=20} local d=F.read{it} d.set.quantize=true local H={} for i=0,7 do H[#H+1]={t=2+i*.5+.01,v=.9,l=-6} end H[#H+1]={t=3.03,v=.3,l=-25} table.sort(H,function(x,y) return x.t<y.t end) local p=F.plan(d,H) local o={} for _,q in ipairs(p.points) do o[#o+1]=string.format("%.2f:%s:%.0f",q.t0,tostring(q.second or false),q.left_line) end o[#o+1]=string.format("%.1f",p.stats.after) return table.concat(o," ")"""
        ).split()
        T.check(
            "a second hit 20 ms behind is marked, and only that one",
            [x for x in a[:-1] if "true" in x and x.startswith("3.03")]
            and sum("true" in x for x in a[:-1]) == 1,
            a,
        )
        T.check("  and does not spoil the average", float(a[-1]) < 0.5, a)


def write(T):
    with Flex(T) as f:
        r = f.r
        L = f.L
        CH = """local function change(name,fn,flags) r.Undo_BeginBlock2(0) r.PreventUIRefresh(1) local res=fn() r.PreventUIRefresh(-1) if res==false then r.Undo_EndBlock2(0,"",0) else r.Undo_EndBlock2(0,"ReaPertino: "..name,flags or -1) end r.UpdateArrange() end
        local function now(i) local k=K(i or 1) return marks(k).."/"..memo(k).."/"..r.GetMediaItemTakeInfo_Value(k,"I_STRETCHFLAGS") end local function top() return tostring(r.Undo_CanUndo2(0)) end """
        a = L(
            CH
            + """wipe() map() new{marks={{0,0},{2,2.1,.3},{4,4}}} new{track=2} r.SetMediaItemTakeInfo_Value(K(1),"I_STRETCHFLAGS",8+2) r.Undo_OnStateChangeEx2(0,"new",-1,-1) local o={now().."#"..now(2)}
          for _,s in ipairs{with{sound="rhythmic"},with{strength=50}} do change("Flex",function() local doc,p,ok=flex({I(1),I(2)},s) return ok end,4) o[#o+1]=now().."#"..now(2) end local n=top() for i=1,2 do r.Undo_DoUndo2(0) o[#o+1]=now().."#"..now(2) end for i=1,2 do r.Undo_DoRedo2(0) o[#o+1]=now().."#"..now(2) end return n.."\\n"..table.concat(o,"\\n")"""
        ).split("\n")
        T.check(
            "one step of undo brings markers, sound and text back, step by step",
            a[0] == "ReaPertino: Flex" and a[4] == a[2] and a[5] == a[1] and len(set(a[1:4])) == 3,
            a,
        )
        N = r"-?\d+\.\d+"
        same = lambda x, y: (
            re.sub(N, "", x) == re.sub(N, "", y)
            and all(
                abs(float(p) - float(q)) < 2e-6 for p, q in zip(re.findall(N, x), re.findall(N, y))
            )
        )
        T.check("  and redo brings them again", same(a[6], a[2]) and same(a[7], a[3]), (a[6], a[2]))
        T.check(
            "the sound of the stretching: rhythmic, other bits stay",
            a[2].split("#")[0].endswith("/12.0") and a[2].endswith("/4.0"),
            a[2],
        )
        T.check(
            "the bend that was there is still there",
            a[1].count("/0.3000") == 1 and "/0.0000" in a[2],
            a[1:3],
        )
        # nothing to do
        a = L(
            CH
            + """wipe() new{} r.Undo_OnStateChangeEx2(0,"new",-1,-1) local u,c=top(),r.GetProjectStateChangeCount(0) local o={} local function try(s) change("Flex",function() local doc,p,ok=flex({I(1)},s) o[#o+1]=tostring(ok) return ok end,4) end try{} try{quantize=false} o[#o+1]=now() o[#o+1]=top()==u and "same" or top() try(Q) o[#o+1]=top() r.SetMediaTrackInfo_Value(r.GetTrack(0,0),"D_VOL",.5) r.Undo_OnStateChangeEx2(0,"other",-1,-1) try(Q) try{} o[#o+1]=top() return table.concat(o,"|")"""
        ).split("|")
        T.check(
            "nothing asked for: nothing written, no step",
            a[:4] == ["false", "false", "//0.0", "same"],
            a,
        )
        T.check(
            "asked for: one step, the same again: none",
            a[4:] == ["true", "ReaPertino: Flex", "false", "false", "other"],
            a,
        )
        # not allowed
        a = L("""wipe() local it,b=new{},new{track=2} r.SetMediaItemInfo_Value(it,"C_LOCK",1) local o={} local function try(l) local d,p,ok,why=flex(l,Q) o[#o+1]=tostring(ok).." "..tostring(why).." "..marks(K(1))..marks(K(2)) end try{it} try{b,it} r.SetMediaItemInfo_Value(it,"C_LOCK",0)
          local doc=F.read{it} doc.set.quantize=true local p=F.plan(doc,hits(doc)) r.SetMediaItemInfo_Value(it,"D_POSITION",11) o[#o+1]=tostring(select(2,F.write(doc,p))) local gone=F.read{b} gone.set.quantize=true p=F.plan(gone,hits(gone)) r.DeleteTrackMediaItem(r.GetTrack(0,1),b) o[#o+1]=tostring(select(2,F.write(gone,p))) return table.concat(o,"|")""").split(
            "|"
        )
        T.check(
            "locked: nothing, and why",
            a[:2]
            == [
                "false This region is locked. Unlock it first. ",
                "false One of these regions is locked. Unlock it first. ",
            ],
            a,
        )
        T.check(
            "moved or deleted meanwhile: nothing, and why",
            a[2:]
            == [
                "The region has changed meanwhile. Try again.",
                "The region is not there any more.",
            ],
            a,
        )
        L(
            "wipe() new{} r.SetOnlyTrackSelected(r.GetTrack(0,0)) r.defer(function() r.Main_OnCommand(41223,0) end)"
        )
        T.until(
            "the track is frozen",
            lambda: L('return r.GetMediaTrackInfo_Value(r.GetTrack(0,0),"I_FREEZECOUNT")') == "1.0",
            lambda: r.windows(),
            30,
        )
        a = L("local d,p,ok,why=flex({I(1)},Q) return tostring(ok)..tostring(why)..marks(K(1))")
        T.check("frozen: nothing, and why", a == "falseThis track is frozen. Unfreeze it first.", a)
        L("r.Main_OnCommand(41644,0)")
        # back to before Flex
        for what, o in (
            ("without markers", ""),
            ("without markers, trimmed", "off=.7,len=2.5"),
            (
                "with markers, some outside, bent",
                "off=.8,len=2.6,marks={{-.8,0,.2},{-.1,.75},{.9,1.6,-.4},{3.3,4}}",
            ),
            ("a loop", "loop=true,off=1.3,len=9"),
        ):
            a = L(
                CH
                + f"""wipe() local it=new{{{o}}} local k=K(1) r.SetMediaItemTakeInfo_Value(k,"I_STRETCHFLAGS",5) local function all() return now().." "..r.GetMediaItemTakeInfo_Value(k,"D_STARTOFFS").." "..r.GetMediaItemTakeInfo_Value(k,"D_PLAYRATE").." "..V(it,"D_LENGTH") end local a=all() local none=F.clear(F.read{{it}}) flex({{it}},with{{sound="tonal"}}) flex({{it}},{{strength=30}}) local b=all() local ok=F.clear(F.read{{it}}) return tostring(none)..tostring(ok).."|"..a.."|"..all().."|"..b"""
            ).split("|")
            T.check(
                "cleared: as before Flex, " + what, a[0] == "falsetrue" and a[1] == a[2] != a[3], a
            )
        a = L(
            'wipe() local it=new{off=.7,len=2.5} flex({it},Q) local doc=F.read{it} doc.set.on=false F.write(doc,F.plan(doc,hits(doc))) local a=marks(K(1)) local s=F.read{it}.set flex({it},{on=true}) return a.."|"..tostring(s.quantize)..tostring(s.on).."|"..str(hear(it))'
        ).split("|")
        T.check("off: no markers, but the settings stay", a[0] == "" and a[1] == "truefalse", a)
        f.near("  and on again", a[2], [10.25, 10.5, 10.75, 11.375, 11.75, 12.375])
        # markers changed by others, with REAPER's own commands
        S = """local function sel(it) r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(it,true) end local function look(it) local d=F.read{it} return tostring(d.foreign)..tostring(d.set.quantize)..#d.hand..#d.members[1].base end """
        a = L(
            S
            + """wipe() map() local it=new{} flex({it},Q) local o={look(it)} sel(it) r.SetEditCurPos(12.9,false,false) r.Main_OnCommand(41842,0) local quiet=look(it) for i=0,r.GetTakeNumStretchMarkers(K(1))-1 do local _,p,s=r.GetTakeStretchMarker(K(1),i) if math.abs(p-2.9)<1e-6 then r.SetTakeStretchMarker(K(1),i,p+.05,s) end end o[#o+1]=look(it) local h=hear(it) local d=F.read{it} F.write(d,F.plan(d,hits(d))) o[#o+1]=str(h) o[#o+1]=str(hear(it))
          wipe() it=new{} flex({it},with{strength=50}) sel(it) r.Main_OnCommand(41846,0) o[#o+1]=look(it) wipe() it=new{} flex({it},Q) sel(it) r.SetEditCurPos(11,false,false) r.Main_OnCommand(41859,0) o[#o+1]=look(it) sel(it) r.Main_OnCommand(41844,0) o[#o+1]=look(it).." "..r.GetTakeNumStretchMarkers(K(1)) o[#o+1]=quiet return table.concat(o,"|")"""
        ).split("|")
        T.check("ours: not foreign, the base is empty", a[0] == "falsetrue00", a[0])
        T.check(
            "a marker added in the arrange window that changes nothing is no change",
            a[7] == "falsetrue00",
            a[7],
        )
        T.check(
            "  moved, it is noticed, quantise is off, all markers are the base now",
            a[1] == "truefalse019",
            a[1],
        )
        f.near("  nothing changes by itself", a[3], nums(a[2]), 1e-6)
        T.check(
            "markers snapped to the grid are noticed", re.fullmatch("truefalse0[1-9]+", a[4]), a[4]
        )
        T.check("markers removed are noticed", a[6] == "truefalse00 0", a[6])
        a = L(
            S
            + "wipe() local it=new{} flex({it},Q) local k=K(1) local _,p,s=r.GetTakeStretchMarker(k,4) r.SetTakeStretchMarker(k,4,p+.004,s) local a=look(it) r.SetTakeStretchMarker(k,4,p,s) local b=look(it) r.SetTakeStretchMarker(k,4,p,s+.004) return a..b..look(it)"
        )
        T.check(
            "one marker moved by 4 ms is noticed, moved back it is ours again, with another source place not",
            a == "truefalse018falsetrue00truefalse018",
            a,
        )
        # saved and opened again, with 500 points: nothing may be cut off or rounded away
        a = L("""wipe() map({0,97.3,4,4}) math.randomseed(4) local a=new{pos=3.123456789,len=200,loop=true,rate=1.0371,off=.3} local b=new{pos=1,track=2,marks={{0,0,.21},{1.2345678901,1.3,0},{4,4,0}}} local d=F.read{a} d.set.quantize=true d.set.leave=3 d.set.swing=61.5 d.set.sound="tonal" local h={} for i=1,520 do h[i]={t=3.2+i*.37+math.random()*.1,v=math.random()} end for i=1,40 do F.move(d,F.plan(d,h),i*9,h[i*9].t+.02) end F.write(d,F.plan(d,h)) flex({b},Q) H=h
          r.Main_SaveProjectEx(0,OUT.."/flex.rpp",0) return marks(K(1)).."|"..marks(K(2)).."|"..memo(K(1)).."|#"..str(hear(b))""").rsplit(
            "|#", 1
        )
        L('r.Main_openProject("noprompt:"..OUT.."/flex.rpp")')
        wait(lambda: L("return r.CountMediaItems(0)") == "2")
        b = L(
            'return marks(K(1)).."|"..marks(K(2)).."|"..memo(K(1)).."|#"..str(hear(I(2)))'
        ).rsplit("|#", 1)
        T.check(
            f"saved and opened: {a[0].split('|')[0].count('<')} markers and a text of {len(a[0].split('|', 2)[2])} letters are the same",
            a[0] == b[0] and a[0].split("|")[0].count("<") > 400,
            (a[0][:300], b[0][:300]),
        )
        f.near("  and the sound", b[1], nums(a[1]), 1e-5)
        a = L(
            'local d,e=F.read{I(1)},F.read{I(2)} local p=F.plan(d,H) return tostring(d.foreign)..tostring(e.foreign)..#d.hand.." "..d.set.swing..d.set.sound..tostring(F.same(d,p))..tostring(F.write(d,p))'
        )
        T.check(
            "  the same document, not foreign, nothing to write",
            a == "falsefalse40 61.5tonaltruefalse",
            a,
        )
        a = L(
            'local k=K(2) local _,old=r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","",false) local text,n=old:gsub("leave=","unknown=3;leave=",1) r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex",text,true) local s=F.read{I(2)}.set r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex",old,true) return n..tostring(s.unknown)..s.sound'
        )
        T.check("a setting that nobody knows is left out", a == "1nildefault", a)
        a = L(
            'local k=K(2) r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","1|broken",true) local d=F.read{I(2)} local x=#d.members[1].base..tostring(d.foreign) r.GetSetMediaItemTakeInfo_String(k,"P_EXT:reapertino_flex","2|on=yes",true) local d,w=F.read{I(2)} return x..tostring(d)..w'
        )
        T.check(
            "a broken text counts as none, a newer one is left alone",
            re.fullmatch(
                r"\d+falsenilThis region was flexed with a newer version of ReaPertino\.", a
            ),
            a,
        )


def main():
    T = Report("flex " + PART)
    dict(
        tempo=tempo,
        places=places,
        plan=plan,
        rules=rules,
        heard=heard,
        members=members,
        life=life,
        write=write,
        sets=sets,
        changes=changes,
        fit=fit,
        takes=takes,
        kits=kits,
        shift=shift,
        feel=feel,
        random1=lambda T: random_sets(T, 1),
        random2=lambda T: random_sets(T, 2),
    )[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
