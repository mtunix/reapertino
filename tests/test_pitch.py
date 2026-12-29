#!/usr/bin/env python3
"""The engine of Flex Pitch (scripts/reapertino_pitch_engine.lua): scales, notes, the curve of the correction. The voices are numbers with known drift and vibrato, no sound.
python3 tests/test_pitch.py notes     scales, the nearest note, what the hand does, cutting and joining, the text in the take
python3 tests/test_pitch.py curve     centre, drift and vibrato one by one, glides between notes, nothing where nothing was changed
python3 tests/test_pitch.py line      the tuning and the key of a whole line, few points for a curve, quick with long takes"""

import sys
from common import *

PART = (sys.argv + ["notes"])[1]
SRC = (
    os.environ.get("PITCH_ENGINE") or ROOT + "/scripts/reapertino_pitch_engine.lua"
)  # another file: to see that the tests notice a mistake
LUA = f"""local E=dofile([[{SRC}]]) local pi=math.pi
-- a voice: notes {{a, b, pitch, drift from .. to, depth of the vibrato}}, legato ones glide in 60 ms
local function voice(l,dur) local dt=.005 local t={{t0=0,dt=dt,n=math.floor(dur/dt)+1,p={{}},c={{}},e={{}}}} for i=1,t.n do t.p[i]=false end
  for x,q in ipairs(l) do for i=1,t.n do local s=(i-1)*dt if s>=q[1]-1e-9 and s<=q[2]+1e-9 then local u=(s-q[1])/(q[2]-q[1]) t.p[i]=q[3]+(q[4] or 0)*(1-u)+(q[5] or 0)*u+(q[6] or 0)*math.sin(2*pi*5.5*(s-q[1])) end end end
  for x=1,#l-1 do local a,b=l[x],l[x+1] if b[1]-a[2]<.02 then for i=1,t.n do local s=(i-1)*dt local u=(s-(b[1]-.03))/.06 if u>=0 and u<=1 then t.p[i]=a[3]+(b[3]-a[3])*u*u*(3-2*u) end end end end return t end
local function notes(l) local o={{}} for i,q in ipairs(l) do o[i]={{a=q[1],b=q[2],p=q[3]}} end return o end
local function set(o) local s=E.defaults() for k,v in pairs(o or {{}}) do s[k]=v end return s end
local function at(c,s) return c.shift[math.floor(s/c.dt+.5)+1] end
local function f(...) local o={{}} for i=1,select("#",...) do local v=select(i,...) o[i]=type(v)=="number" and string.format("%.4f",v) or tostring(v) end return table.concat(o," ") end
"""


def nums(s):
    return [float(x) for x in s.split()]


def near(a, b, e=0.001):
    return len(a) == len(b) and all(abs(x - y) <= e for x, y in zip(a, b))


def notes(T, r):
    g = lambda c: r.lua(LUA + c)
    v = g(
        'local o={} for _,p in ipairs{60.2,61.1,61.4,61.6,63.5,66.49,66.51,70.9} do o[#o+1]=E.nearest(set{scale="major"},p) end return f(table.unpack(o))'
    )
    T.check("nearest note of C major", near(nums(v), [60, 62, 62, 62, 64, 67, 67, 71]), v)
    # by brute force: the nearest of all notes of the scale
    v = g("""local bad=0 for _,s in ipairs(E.SCALES) do for root=0,11 do local q=set{scale=s[1],root=root} for k=0,400 do local p=48+k*.0601 local n=E.nearest(q,p) local d=99 for m=30,90 do if E.in_scale(q,m) then d=math.min(d,math.abs(m-p)) end end
      if not E.in_scale(q,n) or math.abs(math.abs(n-p)-d)>1e-9 then bad=bad+1 end end end end return bad""")
    T.check("nearest note in all scales and keys, 43000 cases", v == "0", v)
    v = g(
        'local q=set{scale="major",root=2} return f(E.step(q,62,1),E.step(q,62,-1),E.step(q,62.3,1),E.step(q,62.3,-1),E.step(set(),60,1),E.step(set(),60.4,-1))'
    )
    T.check(
        "arrow keys go from note to note of D major", near(nums(v), [64, 61, 64, 62, 61, 60]), v
    )
    v = g(
        'return E.name(60).." "..E.name(69,true).." "..E.name(60.12,true).." "..E.name(59.96,true).." "..E.name(0)'
    )
    T.check("names as in Logic", v == "C3 A3 C3 +12 C3 -4 C-2", v)
    v = g(
        'local n={a=0,b=1,p=60.3} local s=set{correct=50} local o={E.goal(s,n)} E.put(n,64) o[2]=E.goal(s,n) o[3]=E.perfect(s,n) and 1 or 0 E.reset(n) E.perfect(s,n) o[4]=n.to E.as_sung(n) o[5]=E.goal(set{correct=100},n) E.change(n,"gain",99) o[6]=n.gain E.change(n,"gain",0) o[7]=n.gain==nil and 1 or 0 E.change(n,"vib",1) o[8]=n.vib==nil and 1 or 0 return f(table.unpack(o))'
    )
    T.check(
        "the hand counts more than the slider", near(nums(v), [60.15, 64, 0, 60, 60.3, 12, 1, 1]), v
    )
    v = g("""local l=notes{{0,1,60},{1,2,62.5}} l[1].to=61 l[1].gain=3 l[1].t0=.5 l[1].t1=-.4 local ok=E.split(l,1,.4,function(a,b) return a<.2 and 59.8 or 60.1 end) local a=#l
      local s=f(l[1].p,l[1].to,l[2].p,l[2].to,l[2].gain,l[1].t0) local two=(l[1].t1==nil and l[2].t0==nil and math.abs(l[2].t1+.4)<1e-9) local j=E.join(l,1,function() return 60 end) return f(ok,a,two,j,#l,l[1].a,l[1].b,l[1].p,l[1].to,E.split(l,1,.01,function() end)).." / "..s""")
    T.check(
        "cut and joined it sounds as before",
        v
        == "true 3.0000 true true 2.0000 0.0000 1.0000 60.0000 61.0000 false / 59.8000 60.8000 60.1000 61.1000 3.0000 0.5000",
        v,
    )
    v = g("""local l=notes{{.1234567,1.5,60.1234},{1.5,2.25,64.5}} l[1].to=62 l[1].vib=.5 l[2].form=-2 l[2].own=true l[2].t1=-.25 local s=set{correct=70,scale="blues",root=9,on=false} local x=E.text(s,l) local q=E.parse(x) local same=E.text(q.set,q.notes)==x
      return f(same,q.set.on,q.set.root,q.notes[1].a,q.notes[1].to,q.notes[1].vib,q.notes[1].gain,q.notes[2].a,q.notes[2].form,q.notes[2].t1,q.notes[2].own,E.parse(""),select(2,E.parse("2|x|y")),E.parse("1|on=yes|1:x:3"))""")
    T.check(
        "text and back",
        v == "true false 9.0000 0.1235 62.0000 0.5000 nil 1.5000 -2.0000 -0.2500 true nil true nil",
        v,
    )
    v = g(
        'local k=notes{{1,2,60},{3,4,62}} k[1].to=61 local o=E.merge(k,notes{{.2,.8,59},{1.1,1.9,60},{2,3,61},{3.5,5,62},{6,7,65}}) local s={} for i,n in ipairs(o) do s[i]=f(n.a,n.to or 0) end return table.concat(s,"/")'
    )
    T.check(
        "new notes never touch known ones",
        v == "0.2000 0.0000/1.0000 61.0000/2.0000 0.0000/3.0000 0.0000/6.0000 0.0000",
        v,
    )


def curve(T, r):
    g = lambda c: r.lua(LUA + c)
    # Steady for single notes: 0 counts too, nil follows all others. Text and back, cut, joined, left as sung, reset
    v = g("""local l={{0,1,60,.4,-.4},{2,3,60,.4,-.4},{4,5,60,.4,-.4}} local t,n=voice(l,5),notes(l) n[1].steady=0 n[2].steady=100 local q=E.parse(E.text(set{steady=50},n)) local c=E.curve(t,q.notes,q.set) local o={} for k=0,2 do o[#o+1]=at(c,2*k+.2)/(t.p[math.floor((2*k+.2)/.005+.5)+1]-60) end
      local s=q.set return f(o[1],o[2],o[3],E.busy(s,q.notes[1]),E.busy(s,q.notes[2]),E.busy(s,q.notes[3]),q.notes[3].steady)""")
    T.check(
        "Steady for one note, the others follow all",
        near(
            nums(v.replace("false", "0").replace("true", "1").replace("nil", "9")),
            [0, -1, -0.5, 0, 1, 1, 9],
            0.02,
        ),
        v,
    )
    v = g(
        'local n=notes{{0,1,60.3},{1,2,62}} local s=set{correct=100,steady=30} local a=E.busy(s,n[1]) E.as_sung(n[1]) local b,c=E.busy(s,n[1]),E.as_sung(n[1]) E.reset(n[1]) local d=n[1].steady E.change(n[1],"steady",0) local e=n[1].steady E.change(n[1],"steady",70) E.split(n,1,.5,function() return 60.3 end) local x,y=n[1].steady,n[2].steady E.join(n,1,function() return 60.3 end) return f(a,b,c,d,e,x,y,n[1].steady,E.idle(n,set()),E.idle(notes{{0,1,60}},set{steady=30}),E.idle(notes{{0,1,60}},set()))'
    )
    T.check(
        "left as sung is as sung, also with Steady for all",
        v == "true false false nil 0.0000 70.0000 70.0000 70.0000 false false true",
        v,
    )
    v = g(
        "local l={{.5,1.5,60.3,.1,-.2,.3},{2,3,64.8}} local t,n=voice(l,4),notes(l) local c=E.curve(t,n,set()) local bad=0 for i,x in pairs(c.shift) do if x~=0 then bad=bad+1 end end return f(bad,E.idle(n,set()),E.idle(n,set{correct=1}),E.idle(n,set{correct=100,on=false}),next(E.curve(t,n,set{on=false}).shift)==nil)"
    )
    T.check("nothing changed: exactly 0", v == "0.0000 true false true true", v)
    v = g(
        "local l={{.5,1.5,60.3,.1,-.2,.3},{2,3,64.8}} local t,n=voice(l,4),notes(l) local c=E.curve(t,n,set{correct=100}) return f(at(c,.6),at(c,1),at(c,1.4),at(c,2.5),at(c,1.75),c.owner[211],c.owner[501])"
    )
    T.check(
        "only the centre moves, drift and vibrato stay",
        near(nums(v.replace("nil", "9")), [-0.3, -0.3, -0.3, 0.2, 9, 1, 2]),
        v,
    )
    # what is heard afterwards = sung + correction: vibrato gone, centre and drift as before
    v = g(
        "local l={{0,2,60,.4,-.4,.5}} local t,n=voice(l,2),notes(l) n[1].vib=0 local c=E.curve(t,n,set()) local w=0 for i=30,t.n-30 do local s=(i-1)*.005 w=math.max(w,math.abs(t.p[i]+c.shift[i]-(60.4-.8*s/2))) end return f(w)"
    )
    T.check("vibrato taken out, the drift stays", nums(v)[0] < 0.06, v)
    v = g(
        "local l={{0,2,60,.4,-.4,.5}} local t,n=voice(l,2),notes(l) local c=E.curve(t,n,set{steady=100}) local w=0 for i=30,t.n-30 do local s=(i-1)*.005 w=math.max(w,math.abs(t.p[i]+c.shift[i]-(60+.5*math.sin(2*pi*5.5*s)))) end return f(w)"
    )
    T.check("drift taken out, the vibrato stays", nums(v)[0] < 0.06, v)
    # a voice that goes too far and comes back, or wavers without a rhythm, has no vibrato. Behind it one may begin, and that stays
    over = "local function over(s) return .6*math.exp(-s/.1)*math.cos(2*pi*4*s) end local function waver(s) return .12*math.sin(2*pi*3.1*s)*math.sin(2*pi*.9*s+1)+.1*math.sin(2*pi*2.3*s+2) end "
    v = g(
        over
        + "local o={} for _,h in ipairs{over,waver} do for _,k in ipairs{100,50} do local t,n=voice({{0,1.2,60}},1.2),notes{{0,1.2,60}} for i=1,t.n do t.p[i]=60+h((i-1)*.005) end local c=E.curve(t,n,set{steady=k}) local w=0 for i=8,t.n-8 do w=math.max(w,math.abs(c.shift[i]+(t.p[i]-60)*k/100)) end o[#o+1]=w end end return f(table.unpack(o))"
    )
    T.check(
        "an overshoot and a waver go out with Steady, half of them with half",
        max(nums(v)) < 0.03,
        v,
    )
    v = g(
        over
        + "local t,n=voice({{0,2,60}},2),notes{{0,2,60}} local function vib(s) return .4*math.sin(2*pi*5.5*s)*math.max(0,math.min(1,(s-.5)/.15)) end for i=1,t.n do local s=(i-1)*.005 t.p[i]=60+over(s)+vib(s) end local c=E.curve(t,n,set{steady=100}) local a,b=0,0 for i=8,t.n-8 do local s=(i-1)*.005 local x=math.abs(t.p[i]+c.shift[i]-60-vib(s)) if s<.45 then a=math.max(a,x) elseif s>.8 then b=math.max(b,x) end end return f(a,b)"
    )
    T.check(
        "the overshoot goes, the vibrato behind it stays",
        nums(v)[0] < 0.12 and nums(v)[1] < 0.06,
        v,
    )
    v = g(
        "local l={{0,2,60,0,0,.5}} local t,n=voice(l,2),notes(l) n[1].vib=2 local c=E.curve(t,n,set()) local a,b=9e9,-9e9 for i=100,300 do local x=t.p[i]+c.shift[i] a,b=math.min(a,x),math.max(b,x) end return f(b-a)"
    )
    T.check("twice the vibrato", abs(nums(v)[0] - 2) < 0.06, v)
    v = g(
        "local l={{0,1,60}} local t,n=voice(l,1),notes(l) n[1].t0=.5 n[1].t1=-1 local c=E.curve(t,n,set()) return f(at(c,0),at(c,.25),at(c,.5),at(c,.75),at(c,1))"
    )
    T.check("beginning and end bent", near(nums(v), [0.5, 0.25, 0, -0.5, -1]), v)
    # the way back: only where a changed note goes over into one that stays as it was, up to the frame where the shift is 0 for good
    v = g("""local l={{0,1,60},{1,2,65},{2,3,62},{3.5,4,60}} local t=voice(l,4) local function back(o,s) local n=notes(l) for i,q in pairs(o) do for k,v in pairs(q) do n[i][k]=v end end local c=E.curve(t,n,set(s)) local x={} for _,b in ipairs(c.back or {}) do
        x[#x+1]=string.format("%.2f %s",(b[3]-1)*.005,tostring(b[1]<b[2] and b[2]<b[3] and c.shift[b[3]]==0 and c.shift[b[3]-1]~=0)) end return "["..table.concat(x," ").."]" end
      return back{[1]={to=61}}..back{[2]={to=66}}..back{[1]={to=61},[2]={to=66}}..back{[4]={to=61}}..back{[1]={gain=3}}..back{[1]={to=61},[2]={vib=0}}..back({[1]={to=61}},{on=false})..back{}""")
    q = v[1:-1].split("][")
    T.check(
        "the way back leads into untouched notes only",
        len(q) == 8
        and [x.split()[1::2] for x in q] == [["true"], ["true"], ["true"], [], [], ["true"], [], []]
        and all(
            abs(float(q[i].split()[0]) - w) < 0.05
            for i, w in ((0, 1.03), (1, 2.03), (2, 2.03), (5, 2))
        ),
        v,
    )
    # legato: monotone, the shape of the glide, right at both notes
    v = g(
        "local l={{0,1,60},{1,2,65}} local t,n=voice(l,2),notes(l) n[2].to=64 local c=E.curve(t,n,set()) local up,big=true,0 for i=2,t.n do local a,b=t.p[i-1]+c.shift[i-1],t.p[i]+c.shift[i] if b<a-1e-9 then up=false end big=math.max(big,b-a) end return f(up,big,at(c,.5),at(c,1.5),t.p[201]+at(c,1))"
    )
    q = v.split()
    T.check(
        "a glide of 5 becomes one of 4, no kink",
        q[0] == "true"
        and float(q[1]) < 0.75
        and near([float(x) for x in q[2:4]], [0, -1])
        and abs(float(q[4]) - 62) < 0.15,
        v,
    )
    v = g(
        "local l={{0,1,60},{1,2,60.1}} local t,n=voice(l,2),notes(l) n[2].to=63 local c=E.curve(t,n,set()) local big=0 for i=2,t.n do big=math.max(big,math.abs(c.shift[i]-c.shift[i-1])) end return f(big,at(c,.9),at(c,1.1))"
    )
    q = nums(v)
    T.check(
        "two notes on one pitch, one is moved: no jump", q[0] < 0.5 and near(q[1:], [0, 2.9]), v
    )
    v = g(
        "local l={{0,1,60},{1.3,2,60}} local t,n=voice(l,2),notes(l) n[2].to=63 n[2].gain=4 n[1].form=2 local c=E.curve(t,n,set()) return f(at(c,1),at(c,1.3),c.gain[201],c.gain[262],c.form[100],c.form[300],c.shift[230])"
    )
    T.check(
        "after a pause at once at the new pitch",
        near(nums(v.replace("nil", "9")), [0, 3, 0, 4, 2, 0, 9]),
        v,
    )
    # a vibrato that swings up to both ends of the note, cut anywhere: gone everywhere, and the drift alone goes out of it
    v = g(
        """local w,x=0,0 for k=0,7 do local t={t0=0,dt=.005,n=201,p={},c={},e={}} for i=1,201 do t.p[i]=60+.6*math.sin(2*pi*5.3*(i-1)*.005+k*pi/4) end local n=notes{{0,1,60}} n[1].vib=0 local a=E.curve(t,n,set()) n[1].vib=nil local b=E.curve(t,n,set{steady=100}) for i=1,201 do w=math.max(w,math.abs(t.p[i]+a.shift[i]-60)) x=math.max(x,math.abs(b.shift[i])) end end return f(w,x)"""
    )
    T.check("vibrato taken out up to the last swing", max(nums(v)) < 0.15, v)
    v = g(
        """local t={t0=0,dt=.005,n=161,p={},c={},e={}} for i=1,161 do local s=(i-1)*.005 t.p[i]=60-2*math.max(0,1-s/.12)^2-3*math.max(0,(s-.68)/.12)^2 end local n=notes{{0,.8,60}} n[1].vib=0 local c=E.curve(t,n,set()) local w=0 for i=1,161 do w=math.max(w,math.abs(c.shift[i])) end return f(w)"""
    )
    T.check("no vibrato to take out: scoop and fall stay as sung", nums(v)[0] < 0.25, v)
    v = g("""local w=0 for k=0,7 do local l={{0,.8,60},{.8,1.6,65}} local t,n=voice(l,1.6),notes(l) local ideal={} for i=1,t.n do ideal[i]=t.p[i] local s=(i-1)*.005 t.p[i]=t.p[i]+.5*math.sin(2*pi*5.5*s+k*pi/4)*math.min(1,math.abs(s-.8)/.06) end n[2].a=.74 n[1].b=.74 n[1].vib=0 n[2].vib=0
      local c=E.curve(t,n,set()) for i=1,t.n do w=math.max(w,math.abs(t.p[i]+c.shift[i]-ideal[i])) end end return f(w)""")
    T.check(
        "vibrato taken out of two notes: the glide between them stays as sung, also when its border was heard early",
        nums(v)[0] < 0.5,
        v,
    )
    v = g("""math.randomseed(5) local worst,jump=0,0 for run=1,300 do local l,x,p={},0,60 for i=1,8 do local d=.08+math.random()*.8 l[i]={x,x+d,p,math.random()-.5,math.random()-.5,math.random()*.8} x=x+d+(math.random()<.5 and 0 or math.random()*.3) p=p+math.random(-7,7) end
      local t,n=voice(l,x),notes(l) for _,q in ipairs(n) do if math.random()<.5 then q.to=q.p+math.random()*6-3 end if math.random()<.3 then q.vib=math.random()*2 end if math.random()<.2 then q.t0=math.random()-.5 end end
      local s=set{correct=math.random(0,100),steady=math.random(0,100)} local c=E.curve(t,n,s) for i,v in pairs(c.shift) do if v~=v or math.abs(v)>12 then worst=worst+1 end if c.shift[i+1] and c.owner[i]==c.owner[i+1] and t.p[i] and t.p[i+1] and math.abs(t.p[i]-t.p[i+1])<.3 then jump=math.max(jump,math.abs(c.shift[i+1]-v)) end end end return f(worst,jump)""")
    q = nums(v)
    T.check(
        "300 random lines: no nonsense, no jump where the voice makes none",
        q[0] == 0 and q[1] < 1.6,
        v,
    )


def line(T, r):
    g = lambda c: r.lua(LUA + c)
    v = g(
        'local l,x={},0 for k,p in ipairs{57,59,60,62,64,65,64,62,60,59,57,64,69,67,65,64,57} do l[k]={x,x+.5,p-.22} x=x+.5 end local tune,key=E.listen(notes(l)) return f(tune).." "..key.root.." "..key.scale.." "..f(key.sure,key.out)'
    )
    q = v.split()
    T.check(
        "A minor, 22 cents flat",
        abs(float(q[0]) + 22) < 1 and q[1:3] == ["9", "minor"] and float(q[3]) > 0.6,
        v,
    )
    v = g(
        "local l,x={},0 for k=0,23 do l[k+1]={x,x+.5,60+k%12+(k*37%100-50)/100} x=x+.5 end local tune,key=E.listen(notes(l)) return f(tune,key and key.sure or 0)"
    )
    q = v.split()
    T.check(
        "all twelve notes, out of tune: no key, no tuning", q[0] == "nil" and float(q[1]) < 0.3, v
    )
    # the first notes of old melodies: semitones from the key note. In all keys, and one that changes its key
    SONG = 'local function song(q,root,off) local l,x={},0 for p in q:gmatch("%S+") do l[#l+1]={x,x+.5,root+p+(off or 0)} x=x+.5 end return notes(l) end '
    for what, q, scale in (
        ("Ode to Joy", "4 4 5 7 7 5 4 2 0 0 2 4 4 2 2", "major"),
        (
            "a lullaby of Brahms",
            "4 4 7 4 4 7 4 7 12 11 9 9 7 2 4 5 2 2 4 5 2 5 11 9 7 11 12",
            "major",
        ),
        ("Hatikva", "0 2 3 5 7 7 8 7 8 12 7 5 5 5 3 3 2 0 2 3 0", "minor"),
    ):
        v = g(
            SONG
            + 'local n=0 for root=55,66 do local _,k=E.listen(song("%s",root)) if (k.root+(k.scale=="minor" and 3 or 0))%%12==(root+%d)%%12 then n=n+1 end end return n'
            % (q, 3 if scale == "minor" else 0)
        )
        T.check("key of " + what + ", in all 12 keys", v == "12", v)
    v = g(
        SONG
        + 'local a,b="4 4 5 7 7 5 4 2 0 0 2 4 4 2 2 4 4 5 7 7 5 4 2 0 0 2 4 2 0 0","" for p in a:gmatch("%S+") do b=b.." "..(p+2) end local _,k=E.listen(song(a..b,60)) return f(k.sure)'
    )
    T.check("the second half is two higher: no key for all", float(v) < 0.4, v)
    v = g(
        "math.randomseed(3) local l,x={},0 for k=1,60 do l[k]={x,x+.5,60+math.random(0,12)-.3+.26*math.sqrt(-2*math.log(1-math.random()))*math.cos(2*pi*math.random())} x=x+.5 end return f(E.listen(notes(l)))"
    )
    T.check(
        "an unsteady singer, 30 cents flat: heard all the same",
        v[:3] != "nil" and abs(float(v.split()[0]) + 30) < 10,
        v,
    )
    v = g(
        "local v={} for i=1,2000 do v[i]=math.sin(i/40) end local o=E.points(v,1,2000,.01) local w=0 for k=2,#o do local a,b=o[k-1],o[k] for i=a[1],b[1] do w=math.max(w,math.abs(v[i]-(a[2]+(b[2]-a[2])*(i-a[1])/(b[1]-a[1])))) end end return f(#o,w)"
    )
    q = nums(v)
    T.check("few points, one hundredth beside it at most", q[0] < 200 and q[1] <= 0.01001, v)
    v = g(
        "local v={} for i=1,48000 do local k=i%80 v[i]=k<20 and 0 or k<40 and .3 or .3+.2*math.sin(i) end local c=os.clock() local o=E.points(v,1,48000,.012) c=os.clock()-c local at,bad={},0 for _,q in ipairs(o) do at[q[1]]=q[2] end for k=2,#o do local a,b=o[k-1],o[k] for i=a[1],b[1] do if v[i]==0 and a[2]+(b[2]-a[2])*(i-a[1])/(b[1]-a[1])~=0 then bad=bad+1 end end end return f(c,bad)"
    )
    q = nums(v)
    T.check(
        "4 minutes in %.0f ms, and exactly nothing where nothing is to do" % (q[0] * 1000),
        q[0] < 0.1 and q[1] == 0,
        v,
    )
    v = g(
        "local l,x={},0 for k=1,600 do l[k]={x,x+.35,60+k%7,.1,-.1,.3} x=x+.4 end local t,n=voice({},x),notes(l) for i=1,t.n do t.p[i]=60+math.sin(i) end local c=os.clock() E.curve(t,n,set{correct=50}) local a=os.clock()-c c=os.clock() for i=1,5 do E.curve(t,n,set{correct=50+i}) end return f(a,(os.clock()-c)/5)"
    )
    q = nums(v)
    T.check(
        "600 notes, 4 minutes: %.0f ms, then %.0f ms each time" % (q[0] * 1000, q[1] * 1000),
        q[0] < 0.6 and q[1] < 0.25,
        v,
    )
    v = g(
        "local n=notes{{0,1,60.3},{1,2,61.8}} return f(E.off(set(),n),E.off(set{correct=50},n,true),E.off(set{correct=100},n,true))"
    )
    T.check("how far off on average", near(nums(v), [25, 12.5, 0]), v)
    v = g(
        "local n=notes{{0,1,61.14},{1,2,60.44},{2,3,57.72}} n[3].to=59 local a,b=set{correct=100},set{correct=100,tune=-39} return f(E.goal(a,n[1]),E.goal(a,n[2]),E.goal(b,n[1]),E.goal(b,n[2]),E.goal(b,n[3]),E.beside(b,n[2])*100,E.beside(b,n[2],true),E.parse(E.text(b,n)).set.tune)"
    )
    T.check(
        "a singer who is always 39 cents flat: the notes that were meant",
        near(nums(v), [61, 60, 62, 61, 59, -56, 0, -39]),
        v,
    )
    v = g(
        'local n=notes{{0,1,60.44},{1,2,60.44},{2,3,60.44},{3,4,60.44}} E.as_sung(n[1]) n[2].to=60.6 n[3].to=60 n[4].to=66 local s=set{correct=100,tune=-39,scale="major"} s.scale="chromatic" local c=set{scale="major"} return f(E.target(s,n[1]),E.beside(s,n[1],true)*100,E.target(s,n[2]),E.target(s,n[3]),E.named(s,n[1]),E.named(s,n[3]),E.named(c,n[4]))'
    )
    T.check(
        "left as sung it is still the note that was meant, a hand that says another note is believed, also beside the scale",
        near(nums(v), [61, -56, 61, 60, 61, 60, 66]),
        v,
    )


if __name__ == "__main__":
    T = Report("pitch " + PART)
    with lab() as r:
        {"notes": notes, "curve": curve, "line": line}[PART](T, r)
    sys.exit(T.end())
