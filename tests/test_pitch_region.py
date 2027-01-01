#!/usr/bin/env python3
"""Flex Pitch in the project (scripts/reapertino_pitch_region.lua): the notes of a self-made voice are changed, then the region is cut, moved, stretched. At the place of each note the
effect must still get the right shift.
  python3 tests/test_pitch_region.py write     what is written, undone, removed; locked, frozen, MIDI, several rounds of a loop, transposed, faster
  python3 tests/test_pitch_region.py turned    reversed, transposed, glued, another file
  python3 tests/test_pitch_region.py looped    looped with the key L while the panel is closed
  python3 tests/test_pitch_region.py pulled    made longer while the panel is closed: the helper corrects the new part
  python3 tests/test_pitch_region.py sound     rendered and heard again: every note at its new pitch and time, untouched ones as they were
  python3 tests/test_pitch_region.py later     cut, trimmed and split afterwards, saved and opened again; Flex Time before and after it; notes as MIDI"""

import math, struct, sys, time, wave
from common import *
from rendering import TIME_SELECTION, Sound, render_file

PART = (sys.argv + ["write"])[1]
NOTES = [
    (0.3, 0.8, 57.3),
    (0.8, 1.3, 59.8),
    (1.3, 1.7, 61.2),
    (2.0, 2.6, 64.35),
    (2.6, 3.1, 62.0),
    (3.4, 3.9, 57.7),
]  # from, to, pitch in MIDI notes: with pauses at 1.7 and 3.1
DUR = 4.2


def voice(path, notes=NOTES, dur=DUR, sr=44100):
    """a buzz with two formants, glides of 40 ms between notes that touch"""
    n = int(dur * sr)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / sr
        q = next((x for x in notes if x[0] <= t < x[1]), None)
        if not q:
            ph = 0
            continue
        p = q[2]
        for a in notes:
            if abs(a[1] - q[0]) < 1e-9 and t - q[0] < 0.04:
                p = a[2] + (q[2] - a[2]) * (t - q[0]) / 0.04
        f = 440 * 2 ** ((p - 69) / 12)
        ph += 2 * math.pi * f / sr
        e = min(
            1,
            (t - q[0]) / 0.02 if not any(abs(a[1] - q[0]) < 1e-9 for a in notes) else 1,
            (q[1] - t) / 0.02 if not any(abs(a[0] - q[1]) < 1e-9 for a in notes) else 1,
        )
        out[i] = (
            0.12
            * e
            * sum(
                math.sin(k * ph)
                * (
                    1 / k
                    + 0.6 * math.exp(-(((k * f - 650) / 180) ** 2))
                    + 0.3 * math.exp(-(((k * f - 1200) / 220) ** 2))
                )
                for k in range(1, 12)
            )
        )
    w = wave.open(path, "wb")
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(sr)
    w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32000)) for x in out))
    w.close()
    return path


def two_voices(path, notes=NOTES):
    """a stereo file: these notes at the left, another singer at the right. Gives the notes of that one"""
    other = [(0.1, 1.1, 50.2), (1.5, 2.4, 52.3), (3.0, 3.9, 48.7)]
    sides = []
    for sung in (notes, other):
        with wave.open(voice(path + ".mono", sung)) as f:
            sides.append(f.readframes(f.getnframes()))
    with wave.open(path, "wb") as f:
        f.setparams((2, 2, 44100, 0, "NONE", ""))
        left, right = sides
        f.writeframes(b"".join(left[i : i + 2] + right[i : i + 2] for i in range(0, len(left), 2)))
    return other


LUA = (
    """local r=reaper local S=r.GetResourcePath().."/%s/" local F=dofile(S.."reapertino_flex_engine.lua") local E=dofile(S.."reapertino_pitch_engine.lua") local ear=dofile(S.."reapertino_pitch_ear.lua") local R=dofile(S.."reapertino_pitch_region.lua")(E,F)
local function I(i) return r.GetMediaItem(0,i-1) end local function K(i) return r.GetActiveTake(I(i)) end local floor,abs=math.floor,math.abs
local function step(name,fn) r.Undo_BeginBlock2(0) local a,b=fn() r.Undo_EndBlock2(0,name,a==false and 0 or 4) return a,b end
local function load(i) local d,why=R.read(I(i)) if not d then return nil,why end local j=ear.job(d.src) while not j.done and not j.fault do j:step(1) end local l={} for k,n in ipairs(j.notes) do l[k]={a=n.s0,b=n.s1,p=n.p+d.tune} end
 d.track=R.track(d,j.track) d.notes=d.notes and E.merge(d.notes,l) or l return d end
local function write(d,name) return step(name or "pitch",function() return R.write(d,E.curve(d.track,d.notes,d.set),d.track) end) end
-- the shift that arrives in the middle of each note, of all regions: "57>58.00" the pitch that is heard there
local function heard() local o={} for i=1,r.CountMediaItems(0) do local tk=K(i) if tk and not r.TakeIsMIDI(tk) then local d=load(i) local e=r.TakeFX_GetCount(tk)>0 and r.TakeFX_GetEnvelope(tk,0,0,false) local en=r.TakeFX_GetCount(tk)>0 and r.TakeFX_GetEnabled(tk,0)
 local l={} for _,s in ipairs{.55,1.05,1.5,2.3,2.85,3.65} do for _,o in ipairs(d.rounds) do local t=d.time(s+o) if t>d.pos and t<d.pos+d.len then local v=0 if e and en then _,v=r.Envelope_Evaluate(e,(t-d.pos)*d.rate,0,0) end
  local p for _,n in ipairs(d.notes) do if n.a<=s and n.b>s then p=n.p end end l[#l+1]=string.format("%%.2f",(p or 0)+v) end end end o[#o+1]=table.concat(l," ") end end return table.concat(o," | ") end
"""
    % SCR_DIR
)


def new(r, more=""):
    f = (
        voice(r.dir + "/voice.wav")
        if not os.path.exists(r.dir + "/voice.wav")
        else r.dir + "/voice.wav"
    )
    return r.lua(
        'local r=reaper while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end r.InsertTrackAtIndex(0,true) local t=r.GetTrack(0,0) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[%s]])) r.SetMediaItemInfo_Value(it,"D_POSITION",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",0) %s r.SetMediaItemSelected(it,true) r.UpdateArrange() r.Undo_OnStateChangeEx2(0,"base",-1,-1)'
        % (f, more)
    )


def near(a, b, e=0.08):
    a = [[float(x) for x in q.split()] for q in a.split("|")]
    b = [[float(x) for x in q.split()] for q in b.split("|")]
    return len(a) == len(b) and all(
        len(p) == len(q) and all(abs(x - y) <= e for x, y in zip(p, q)) for p, q in zip(a, b)
    )


SUNG = "57.30 59.80 61.20 64.35 62.00 57.70"
RIGHT = "57 60 61 64 62 58"


def write(T, r):
    g = lambda c: r.lua(LUA + c, 60)
    ok = lambda what, v, w, e=0.08: T.check(what, near(v, w, e), v)
    new(r)
    v = g('local d=load(1) return #d.notes.." "..heard()')
    T.check("six notes, as sung", v[:2] == "6 " and near(v[2:], SUNG), v)
    FX = 'r.TakeFX_GetCount(K(1)).." "..tostring(select(2,r.GetSetMediaItemTakeInfo_String(K(1),"P_EXT:reapertino_pitch","",false))~="")'
    v = g(
        'local d=load(1) local ok,why=write(d) return tostring(ok).." "..tostring(why).." "..' + FX
    )
    T.check("nothing to correct: no effect", v == "true nil 0 true", v)
    ok("all corrected", g("local d=load(1) d.set.correct=100 write(d) return heard()"), RIGHT)
    ok(
        "half corrected",
        g("local d=load(1) d.set.correct=50 write(d) return heard()"),
        "57.15 59.9 61.1 64.18 62 57.85",
    )
    v = g('return r.Undo_CanUndo2(0).." "..' + FX)
    T.check("one effect, one undo step", v == "pitch 1 true", v)
    ok("undone", g("r.Undo_DoUndo2(0) return heard()"), RIGHT)
    ok("and all of it", g("r.Undo_DoUndo2(0) r.Undo_DoUndo2(0) return heard()"), SUNG)
    v = g("return " + FX)
    T.check("nothing left after Undo", v == "0 false", v)
    ok(
        "one note by hand, its neighbours stay",
        g("local d=load(1) d.notes[2].to=62 write(d) return heard()"),
        "57.3 62 61.2 64.35 62 57.7",
    )
    v = g(
        'local d=load(1) d.changed=not R.same(d,E.curve(d.track,d.notes,d.set)) local a=d.changed local e=r.TakeFX_GetEnvelope(K(1),0,0,false) r.DeleteEnvelopePointRange(e,.9,1.2) r.InsertEnvelopePoint(e,1.05,-3,0,0,false,false) return tostring(a).." "..tostring(R.same(d,E.curve(d.track,d.notes,d.set)))'
    )
    T.check("it sees that somebody drew in the envelope", v == "false false", v)
    v = g(
        'local d=load(1) local ok=step("off",function() return R.clear(d) end) return tostring(ok).." "..'
        + FX
    )
    T.check("removed", v == "true 0 false", v)
    ok("as sung again", g("return heard()"), SUNG)
    # the glide between a changed note and an untouched one is written to its end, on both sides, and before the untouched one behind it the way back: a line to 0 that ends together with the shift
    new(r)
    BACK = 'local function back() local e=r.TakeFX_GetEnvelope(K(1),0,4,false) local o={} for i=0,(e and r.CountEnvelopePoints(e) or 0)-1 do local _,t,v=r.GetEnvelopePoint(e,i) o[#o+1]=string.format("%.4f:%.3f",t,v) end return table.concat(o," ") end '
    v = g(
        BACK
        + """local d=load(1) d.notes[2].to=62 write(d) local c=E.curve(d.track,d.notes,d.set) local e=r.TakeFX_GetEnvelope(K(1),0,0,false) local w,last=0,0 for i=1,d.track.n do local s=d.track.t0+(i-1)*d.track.dt if s<4.1 then local _,x=r.Envelope_Evaluate(e,s,0,0) w=math.max(w,abs(x-(c.shift[i] or 0)))
      if (c.shift[i] or 0)~=0 then last=s+d.track.dt end end end return string.format("%.3f %.4f ",w,last)..back()"""
    ).split()
    T.check("the glides into and out of a changed note are whole", float(v[0]) < 0.05, v)
    p = [tuple(map(float, q.split(":"))) for q in v[2:]]
    T.check(
        "the way back is one line to the end of the shift",
        len(p) == 3
        and p[0][1] == 0
        and p[1][1] > 1
        and p[2][1] == 0
        and abs(p[2][0] - float(v[1])) < 0.002
        and 0.85 < p[1][0] < 1.25,
        v,
    )
    v = g(BACK + 'dofile(S.."reapertino_pitch_tune.lua").mirror(I(1)) return back()')
    T.check(
        "turned around it would lead the wrong way: gone",
        all(float(q.split(":")[1]) == 0 for q in v.split()),
        v,
    )
    new(r, 'r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",10)')
    v = g(BACK + "local d=load(1) d.notes[2].to=62 write(d) return back()").split()
    T.check(
        "a loop: a way back in every round",
        len(v) == 9
        and all(
            abs(float(v[i + 3].split(":")[0]) - float(v[i].split(":")[0]) - 4.2) < 0.002
            for i in range(6)
        ),
        v,
    )
    # a hole in the voice (a consonant) right beside the middle of each note is no change by somebody else
    new(r)
    v = g(
        'local o="" for side=0,1 do local d=load(1) d.set.correct=100 local p={table.unpack(d.track.p)} for _,n in ipairs(d.notes) do local i=floor(((n.a+n.b)/2-d.track.t0)/d.track.dt)+1 for k=1,6 do p[side==0 and i+k or i+1-k]=false end end d.track=setmetatable({p=p},{__index=d.track}) write(d) o=o..tostring(R.same(d,E.curve(d.track,d.notes,d.set),d.track)).." " end return o'
    )
    T.check("holes in the voice: still ours", v == "true true ", v)
    v = g("local e=r.TakeFX_GetEnvelope(K(1),0,1,false) return r.CountEnvelopePoints(e)")
    T.check("few points", int(v) < 90, v)
    new(
        r,
        'r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",1.25) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2/1.25)',
    )
    ok(
        "faster, the pitch kept",
        g("local d=load(1) d.set.correct=100 write(d) return heard()"),
        RIGHT,
    )
    new(r, 'r.SetMediaItemTakeInfo_Value(k,"D_PITCH",2.4)')
    ok(
        "transposed: corrected to what is heard",
        g("local d=load(1) d.set.correct=100 write(d) return heard()"),
        "60 62 64 67 64 60",
    )
    ok(
        "and transposed again: the correction stays the same",
        g('r.SetMediaItemTakeInfo_Value(K(1),"D_PITCH",0) return heard()'),
        "57.6 59.6 61.6 64.6 61.6 57.6",
    )
    new(r, 'r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",10)')
    v = g("local d=load(1) d.notes[1].to=60 write(d) return heard()").split()
    T.check("a loop: the note is moved in every round", v[:3] == ["60.00"] * 3 and len(v) == 15, v)
    for what, code, say in (
        (
            "locked",
            'r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)',
            "This region is locked. Unlock it first.",
        ),
        (
            "gone",
            "r.DeleteTrackMediaItem(r.GetTrack(0,0),I(1))",
            "The region is not there any more.",
        ),
    ):
        new(r)
        v = g(
            "local d=load(1) d.set.correct=100 "
            + code
            + ' local ok,why=write(d) return tostring(ok).." "..tostring(why)'
        )
        T.check(what, v == "false " + say, v)


def later(T, r):
    g = lambda c: r.lua(LUA + c, 60)
    ok = lambda what, v, w, e=0.08: T.check(what, near(v, w, e), v)
    do = "local d=load(1) d.set.correct=100 write(d) "
    new(r)
    ok("split", g(do + "r.SplitMediaItem(I(1),3.1) return heard()"), "57 60 61 | 64 62 58")
    ok(
        "the second half goes on by itself",
        g("local d=load(2) d.notes[4].to=66 write(d) return heard()"),
        "57 60 61 | 66 62 58",
    )
    v = g(
        'local o="" for i=1,2 do local d=load(i) o=o..tostring(R.same(d,E.curve(d.track,d.notes,d.set))).." " end return o'
    )
    T.check("both are what the panel shows", v == "true true ", v)
    new(r)
    ok(
        "left edge trimmed with the mouse",
        g(
            do
            + "r.SetEditCurPos(2.0,false,false) r.SelectAllMediaItems(0,true) r.Main_OnCommand(41305,0) return heard()"
        ),
        "60 61 64 62 58",
    )
    v = g("local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))")
    T.check("the panel agrees", v == "true", v)
    ok(
        "pulled out again",
        g("r.SetEditCurPos(1.0,false,false) r.Main_OnCommand(41305,0) return heard()"),
        RIGHT,
    )
    new(r)
    ok("moved", g(do + 'r.SetMediaItemInfo_Value(I(1),"D_POSITION",7.3) return heard()'), RIGHT)
    v = g(
        'local d=load(1) r.SetMediaItemTakeInfo_Value(K(1),"D_STARTOFFS",.4) local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))'
    )
    T.check("slipped by somebody: it is noticed", v == "false", v)
    ok("and Update brings it right", g("local d=load(1) write(d) return heard()"), RIGHT)
    # Flex Time: markers move the notes, the shifts go along
    mark = "r.SetTakeStretchMarker(K(1),-1,0,0) r.SetTakeStretchMarker(K(1),-1,1.1,.8) r.SetTakeStretchMarker(K(1),-1,1.5,1.3) r.SetTakeStretchMarker(K(1),-1,2.4,2.0) r.SetTakeStretchMarker(K(1),-1,4.2,4.2) "
    new(r)
    ok("on a stretched region", g(mark + do + "return heard()"), RIGHT)
    new(r)
    ok(
        "stretched afterwards",
        g(do + "local b=R.before{I(1)} " + mark + "R.follow(b) return heard()"),
        RIGHT,
    )
    v = g("local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set)))")
    T.check("the panel agrees after that", v == "true", v)
    new(r)
    p = r.dir + "/saved.rpp"
    ok(
        "saved and opened again",
        g(
            do
            + f'r.Main_SaveProjectEx(0,[[{p}]],0) r.Main_openProject("noprompt:"..[[{p}]]) return heard()'
        ),
        RIGHT,
    )
    new(r)
    v = g(
        do
        + 'local ok=step("midi",function() return R.midi(d,d.notes,d.track) end) local tk=r.GetActiveTake(r.GetTrackMediaItem(r.GetTrack(0,1),0)) local o={} local _,n=r.MIDI_CountEvts(tk) for i=0,n-1 do local _,_,_,a,b,_,p,v=r.MIDI_GetNote(tk,i) o[#o+1]=string.format("%d %.2f",p,r.MIDI_GetProjTimeFromPPQPos(tk,a)) end return table.concat(o," ")'
    ).split()
    T.check(
        "notes as MIDI, where they are heard",
        v[::2] == ["57", "60", "61", "64", "62", "58"]
        and all(abs(float(a) - 1 - q[0]) < 0.06 for a, q in zip(v[1::2], NOTES)),
        v,
    )


def render(r, code, sec=4.2):
    """the project as REAPER plays it: its notes as our ear hears them, and the samples as whole numbers of 16 bits"""
    # in one go: what was just written must be heard without a pause for REAPER
    write = LUA + code + f" r.GetSet_LoopTimeRange2(0,true,false,1,1+{sec},false)"
    path = render_file(r, TIME_SELECTION, 44100, 1, "wav16", write)
    v = r.lua(
        LUA
        + f"""local j=ear.job(r.PCM_Source_CreateFromFile("{path}")) while not j.done and not j.fault do j:step(1) end local o={{}} for _,n in ipairs(j.notes) do o[#o+1]=string.format("%.3f:%.3f:%.3f",n.s0,n.s1,n.p) end return table.concat(o," ")""",
        90,
    )
    d = [round(x * 32768) for x in Sound(path).channels[0]]
    return [tuple(map(float, q.split(":"))) for q in v.split()], d


def lag(d, t, p, sr=44100):
    """the pitch of the samples d around t, looked for within two semitones of p"""
    a = int((t - 0.012) * sr)
    w = d[a : a + 1060]
    f = 440 * 2 ** ((p - 69) / 12)
    best = (-2, 0)
    for k in range(int(sr / f / 1.123), int(sr / f * 1.123) + 2):
        v = d[a + k : a + k + 1060]
        q = sum(x * y for x, y in zip(w, v)) / math.sqrt(
            sum(x * x for x in w) * sum(y * y for y in v) + 1
        )
        best = max(best, (q, k))
    return 69 + 12 * math.log2(sr / best[1] / 440)


def through(T, r):
    """the shift comes to 0 in the middle of a note, or passes it: no reason to go over to the sound itself there, that is heard as a jump"""
    for name, how in (("ends at 0 in the middle", "n.t0=.7"), ("passes 0", "n.t0=-.5 n.t1=.5")):
        new(r)
        _, d = render(r, "local d=load(1) for _,n in ipairs(d.notes) do " + how + " end write(d)")
        off = []
        for a, b, p in NOTES:
            q = [lag(d, a + 0.1 + 0.01 * i, p) for i in range(int((b - a - 0.2) / 0.01))]
            off.append(max(abs(y - x) for x, y in zip(q, q[1:])))
        T.check(
            f"a shift that {name}: no jump of the pitch", max(off) < 0.3, [round(v, 2) for v in off]
        )


def itself(T, r):
    # Steady for one note: the one bound to it, and one left as sung, stay the sound itself
    new(r)
    _, x = render(r, "")
    new(r)
    _, y = render(
        r,
        "local d=load(1) d.set.steady=30 for i,n in ipairs(d.notes) do if i==1 then n.steady=80 n.to=n.p+.4 else E.as_sung(n) end end write(d)",
    )
    u, v = x[44100 : int(3.95 * 44100)], y[44100 : int(3.95 * 44100)]
    d = max(abs(p - q) for p, q in zip(u, v))
    T.check("left as sung with Steady for all: sample for sample", d <= 1, d)
    """what is not changed is the sound itself, sample for sample: also behind a changed note that is bound to it"""
    new(r)
    _, x = render(r, "")
    new(r)
    _, y = render(r, "local d=load(1) d.notes[1].to=d.notes[1].p+.5 write(d)")
    for a, b in ((1.0, 1.7), (1.95, 3.95)):
        u, v = x[int(a * 44100) : int(b * 44100)], y[int(a * 44100) : int(b * 44100)]
        d = max(abs(p - q) for p, q in zip(u, v))
        T.check(f"{a} to {b} s: nothing changed there, sample for sample", d <= 1, d)


def sound(T, r):
    itself(T, r)
    through(T, r)

    def there(n, want, by=0.06, late=0.03):
        return len(n) == len(want) and all(
            abs(a[2] - p) <= by and abs(a[0] - q[0]) <= late and abs(a[1] - q[1]) <= late
            for a, p, q in zip(n, want, NOTES)
        )

    new(r)
    a, dry = render(r, "")
    T.check("as sung", there(a, [q[2] for q in NOTES]), a)
    new(r)
    b, wet = render(r, "local d=load(1) d.set.correct=100 write(d)")
    T.check("all corrected", there(b, [57, 60, 61, 64, 62, 58]), b)
    new(r)
    b, wet = render(r, "local d=load(1) d.notes[4].to=68 write(d)")
    T.check("one note four higher, the others stay", there(b, [57.3, 59.8, 61.2, 68, 62, 57.7]), b)
    cut = lambda x, a, b: x[int(a * 44100) : int(b * 44100)]
    same = lambda a, b: max(abs(p - q) for p, q in zip(cut(dry, a, b), cut(wet, a, b)))
    T.check(
        "sample for sample as before away from it",
        same(0, 1.7) <= 1 and same(3.2, 4.1) <= 1,
        (same(0, 1.7), same(3.2, 4.1)),
    )

    # an untouched note joined to a changed one: at its right pitch at once, the changed one and the glide between them as they were drawn
    def period(x, at, T):
        a = round(at * 44100)
        l = range(int(T * 0.8), int(T * 1.25) + 2)
        w = int(1.3 * T)
        c = []
        for k in l:
            p = a - (w + k) // 2
            u, v = x[p : p + w], x[p + k : p + k + w]
            c.append(
                sum(i * j for i, j in zip(u, v))
                / math.sqrt(sum(i * i for i in u) * sum(j * j for j in v) + 1)
            )
        i = max(range(1, len(c) - 1), key=c.__getitem__)
        return l[i] + 0.5 * (c[i - 1] - c[i + 1]) / (c[i - 1] - 2 * c[i] + c[i + 1])

    for by, play in ((3.65, 1), (-2.35, 1), (-0.35, 1), (0.3, 1), (-2.35, 0.8)):
        slow = (
            'r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",.8) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2/.8)'
            if play < 1
            else ""
        )
        new(r, slow)
        ref = render(r, "", 4.2 / play)[1] if slow else dry
        shift = [
            float(v)
            for v in r.lua(
                LUA
                + f'local d=load(1) d.notes[4].to=d.notes[4].p+{by} write(d) local c=E.curve(d.track,d.notes,d.set) local o={{}} for i=0,60 do o[#o+1]=string.format("%.4f",c.shift[floor((2.45+i*.005-c.t0)/c.dt+.5)+1] or 0) end return table.concat(o," ")',
                60,
            ).split()
        ]
        b, wet = render(r, "", 4.2 / play)
        off = []
        for i in range(0, 61, 2):
            at = (2.45 + i * 0.005) / play
            t = 44100 / (440 * 2 ** (((64.35 if i < 30 else 62.0) - 69) / 12))
            P = period(ref, at, t)
            off.append(
                abs(
                    1200 * math.log2(P / period(wet, at, P * 2 ** (-shift[i] / 12)))
                    - 100 * shift[i]
                )
            )
        T.check(
            f"note four by {by:g}{', slower' if slow else ''}: the next one is right at once",
            max(off[18:]) < 25 and max(off[21:]) < 3,
            [round(v) for v in off],
        )
        T.check("and the glide as drawn", max(off) < 45, round(max(off)))
        T.check(
            "soon sample for sample",
            max(
                abs(p - q)
                for p, q in zip(
                    ref[int(2.68 / play * 44100) : int(3.3 / play * 44100)],
                    wet[int(2.68 / play * 44100) :],
                )
            )
            <= 1,
        )
    new(r)
    b, _ = render(r, "local d=load(1) for _,n in ipairs(d.notes) do n.to=n.p-5 end write(d)")
    T.check("a fourth lower", there(b, [q[2] - 5 for q in NOTES]), b)
    new(r)
    b, wet = render(r, "local d=load(1) d.notes[4].gain=-12 write(d)")
    power = lambda x: sum(v * v for v in cut(x, 2.2, 2.5))
    db = 10 * math.log10(power(wet) / power(dry))
    T.check(
        "12 dB quieter, same pitch", abs(db + 12) < 0.3 and there(b, [q[2] for q in NOTES]), (db, b)
    )
    new(
        r,
        'r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",.8) r.SetMediaItemInfo_Value(it,"D_LENGTH",4.2/.8)',
    )
    b, _ = render(r, "local d=load(1) d.set.correct=100 write(d)", 5.25)
    T.check(
        "slower and corrected",
        len(b) == 6
        and all(
            abs(x[2] - p) < 0.1 and abs(x[0] * 0.8 - q[0]) < 0.04
            for x, p, q in zip(b, [57, 60, 61, 64, 62, 58], NOTES)
        ),
        b,
    )
    # moved in time and in pitch: the fourth note comes 80 ms later, up to the end all is heard at its place
    new(
        r,
        "r.SetTakeStretchMarker(k,-1,0,0) r.SetTakeStretchMarker(k,-1,1.86,1.86) r.SetTakeStretchMarker(k,-1,2.08,2.0) r.SetTakeStretchMarker(k,-1,3.25,3.25)",
    )
    b, _ = render(r, "local d=load(1) d.set.correct=100 write(d)")
    T.check(
        "moved in time and corrected",
        len(b) == 6
        and all(abs(x[2] - p) < 0.1 for x, p in zip(b, [57, 60, 61, 64, 62, 58]))
        and abs(b[3][0] - 2.08) < 0.03
        and abs(b[5][0] - 3.4) < 0.03,
        b,
    )
    new(r, 'r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1) r.SetMediaItemInfo_Value(it,"D_LENGTH",8.4)')
    b, _ = render(r, "local d=load(1) d.set.correct=100 write(d)", 8.4)
    T.check(
        "looped: corrected in each round",
        len(b) == 12 and all(abs(x[2] - p) < 0.06 for x, p in zip(b, [57, 60, 61, 64, 62, 58] * 2)),
        b,
    )


def looped(T, r):
    """the region is looped with the key L while the panel is closed, whole or a part of it: each round sounds as corrected. Off again, and longer: what stood behind it is there still"""
    want = [57, 60, 61, 66, 62, 58]
    part = 'r.SetEditCurPos2(0,3.3,false,false) L.edge_to_playhead("end") r.SetEditCurPos2(0,1.85,false,false) L.edge_to_playhead("start") '
    longer = 'r.SetMediaItemInfo_Value(I(r.CountMediaItems(0)),"D_LENGTH",3.3) '

    def g(code):
        select = 'local L=dofile(S.."reapertino_core.lua") r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true) r.SetOnlyTrackSelected(r.GetTrack(0,0)) '
        return r.lua(LUA + select + code, 60)

    def corrected():
        new(r)
        g("local d=load(1) d.set.correct=100 d.notes[4].to=66 write(d)")

    def sounds(name, sec, pitches):
        notes, _ = render(r, "", sec)
        T.check(
            name,
            len(notes) == len(pitches) and all(abs(a[2] - b) < 0.1 for a, b in zip(notes, pitches)),
            notes,
        )

    def is_same(name):
        v = g(
            "local d=load(r.CountMediaItems(0)) return tostring(R.same(d,E.curve(d.track,d.notes,d.set),d.track))"
        )
        T.check(name + ": nobody drew in the envelopes", v == "true", v)

    corrected()
    g("L.toggle_loop()")
    sounds("the whole file looped", 8.4, want * 2)
    corrected()
    g(part + "L.toggle_loop()")
    sounds("a part looped", 6, [60, 61, 66] * 2)
    is_same("a part looped")
    g("local d=load(1) write(d)")
    notes, _ = render(r, "", 6)
    T.check(
        "written by the panel: the last note keeps its pitch to the end of the round",
        len(notes) == 6 and abs(notes[2][1] - 2.3) < 0.02,
        notes,
    )
    corrected()
    g(part + "L.toggle_loop() L.transpose(-2) L.toggle_loop() " + longer)
    sounds("transposed in the loop, off again, longer", 6, [58, 59, 64, 60, 56])
    is_same("off again")
    corrected()
    g(part + "L.toggle_loop() L.loops_to_regions() " + longer)
    sounds("loops made into regions, the last one longer", 7, [60, 61, 66] + want[1:])

    # made longer without the key L, as with the mouse: the helper repeats what is behind the end of the file
    def pull(length):
        g(
            f'r.Undo_BeginBlock2(0) r.SetMediaItemInfo_Value(I(1),"D_LENGTH",{length}) r.Undo_EndBlock2(0,"Longer",4)'
        )

    LOOPED = 'r.SetMediaItemInfo_Value(I(1),"B_LOOPSRC",1) '
    corrected()
    g(LOOPED)
    pull(8.4)
    points = lambda: g(
        "return r.CountEnvelopePoints(r.TakeFX_GetEnvelope(K(1),0,1,false))..r.Undo_CanUndo2(0)"
    )
    T.until("two rounds", lambda: int(points()[:-6]) > 50, points)
    sounds("pulled out behind the end of the file", 8.4, want * 2)
    longer_points = points()
    g("r.Undo_DoUndo2(0)")
    T.until("Undo: short again, one step", lambda: points().endswith("pitch"), points)
    g("r.Undo_DoRedo2(0)")
    T.until("Redo: two rounds again", lambda: points() == longer_points, points)
    corrected()
    g(part + "L.toggle_loop()")
    pull(5.8)
    time.sleep(0.5)
    sounds("a part looped, then pulled out", 5.8, ([60, 61, 66] * 4)[:-1])
    is_same("pulled out")


# ten notes, all beside their pitch, and a long one at the end
SONG = [
    (0.3 + k * 0.9, 0.9 + k * 0.9, p)
    for k, p in enumerate([57.3, 59.8, 61.2, 64.3, 62.25, 57.7, 59.7, 61.3, 60.3, 57.3])
]
SONG_LENGTH = 9.6


def pulled(T, r):
    """written by the panel, which hears 2 s beside the region. Then an edge is pulled out further than that while it is closed"""
    song = voice(r.dir + "/song.wav", SONG, SONG_LENGTH)
    other = voice(r.dir + "/other.wav", [(0.3, 1.2, 57.3), (1.5, 12, 61.3)], 12)
    right = [round(n[2]) for n in SONG]
    NEAR = """local function near(i) local d=R.read(I(i)) local j=ear.job(d.src,math.max(0,d.from-2),math.min(d.size,d.to+2)) while not j.done do j:step(1) end local l={} for k,n in ipairs(j.notes) do l[k]={a=n.s0,b=n.s1,p=n.p+d.tune} end
      d.track=R.track(d,j.track) d.notes=d.notes and E.merge(d.notes,l) or l return d end """

    def g(code):
        return r.lua(LUA + NEAR + code, 60)

    def region(start, length, more="", how="d.set.correct=100", file=song):
        """the region plays so much of the file from there on, at the same place as in the file"""
        new(r)
        g(
            f"""local it,k=I(1),K(1) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{file}]])) r.SetMediaItemInfo_Value(it,"D_POSITION",1+{start}) r.SetMediaItemInfo_Value(it,"D_LENGTH",{length}) r.SetMediaItemTakeInfo_Value(k,"D_STARTOFFS",{start}) {more}
            local d=near(1) {how} write(d)"""
        )

    def pull(length, more=""):
        g(
            f'step("Longer",function() r.SetMediaItemInfo_Value(I(1),"D_LENGTH",{length}) {more} end)'
        )

    def points():
        count = "r.CountEnvelopePoints(r.TakeFX_GetEnvelope(K(i),0,0,false))"
        return int(float(g(f"local n=0 for i=1,r.CountMediaItems(0) do n=n+{count} end return n")))

    def grows(name, before):
        T.until(name, lambda: points() > before, points, timeout=20)

    def heard(name, sec, want, by=0.1):
        notes, _ = render(r, "", sec)
        T.check(
            name,
            len(notes) == len(want) and all(abs(a[2] - b) < by for a, b in zip(notes, want)),
            [round(n[2], 2) for n in notes],
        )

    def step():
        return g("return r.Undo_CanUndo2(0)")

    region(0, 2)
    before = points()
    pull(1.2)
    pull(3.8)
    time.sleep(1)
    T.check("not further than was written: nothing happens", points() == before, points())
    pull(9.5)
    grows("the right edge is pulled out by more than 2 s: the new part is written", before)
    heard("... and heard as corrected", 9.5, right)
    long = points()
    time.sleep(1)  # REAPER adds "Edit FX parameter" a moment after a control was set
    T.check("no undo step of its own", step() == "Longer", step())
    v = g(
        "local d=load(1) return tostring(R.same(d,E.curve(d.track,d.notes,d.set),d.track))..#d.notes"
    )
    T.check("the panel has nothing to update", v == "true10", v)
    g("r.Undo_DoUndo2(0)")
    T.until("Undo: as it was", lambda: points() == before, points)
    g("r.Undo_DoRedo2(0)")
    T.until("Redo: corrected again", lambda: points() == long, points)

    # the left one, with REAPER's own action as with the mouse
    edge = (
        "r.SelectAllMediaItems(0,true) r.SetEditCurPos(1.1,false,false) r.Main_OnCommand(41305,0)"
    )
    region(7, 2.5)
    before = points()
    g(edge)
    grows("the left edge", before)
    heard("... is heard as corrected", 9.5, right)

    # other ways to play the file
    region(0, 2, 'r.SetMediaItemTakeInfo_Value(k,"D_PITCH",2)')
    before = points()
    pull(9.5)
    grows("a transposed region", before)
    heard("... goes to the same notes", 9.5, [p + 2 for p in right])
    region(0, 2.5, 'r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",.8)')
    before = points()
    pull(11.9)
    grows("a slower region", before)
    heard("... is heard as corrected", 11.9, right)
    LOOPED = 'r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1)'
    region(0, 2, LOOPED)
    before = points()
    pull(SONG_LENGTH * 1.5)
    grows("behind the end of the file, in a loop", before)
    heard("... each round is heard as corrected", SONG_LENGTH * 1.5, right + right[:5])
    region(0, 2, how="d.set.correct=50 d.notes[1].to=60")
    before = points()
    pull(9.5)
    grows("half corrected, and a note moved by hand", before)
    heard("... the hand stays", 9.5, [60] + [(n[2] + b) / 2 for n, b in zip(SONG[1:], right[1:])])
    region(0, 1, file=other)
    pull(11.9)
    time.sleep(3)
    heard("a long note that reaches behind what was written", 11.9, [57, 61])

    # REAPER takes the corrections beside each half away when a region is split
    region(0, 9.5)
    g(
        'step("Split",function() r.SplitMediaItem(I(1),3.9) r.DeleteTrackMediaItem(T(1),I(2)) end)'.replace(
            "T(1)", "r.GetTrack(0,0)"
        )
    )
    before = points()
    pull(4.7)
    grows("split, then pulled out again", before)
    heard("... is heard as corrected", 4.7, right[:5])

    # what must stay as it is
    def stays(name, code="", length=9.5, sec=1.5):
        region(0, 2)
        g(code)
        before = points()
        pull(length)
        time.sleep(sec)
        T.check(name + ": nothing is written", points() == before, (before, points()))
        return before

    stays(
        "somebody else has changed the corrections",
        "local e=r.TakeFX_GetEnvelope(K(1),0,0,false) for i=0,r.CountEnvelopePoints(e)-1 do local _,t,v=r.GetEnvelopePoint(e,i) r.SetEnvelopePoint(e,i,t,v+.5,0,0,false,true) end r.Envelope_SortPoints(e)",
    )
    stays("the effect is bypassed", "r.TakeFX_SetEnabled(K(1),0,false)")
    stays(
        "written by an older version",
        'r.GetSetMediaItemTakeInfo_String(K(1),"P_EXT:reapertino_pitch_ends","",true)',
    )
    before = stays("a locked region", 'r.SetMediaItemInfo_Value(I(1),"C_LOCK",1)')
    g('step("Unlock",function() r.SetMediaItemInfo_Value(I(1),"C_LOCK",0) end)')
    grows("... and when it is unlocked it is written", before)

    # in the middle of it
    region(0, 2)
    before = points()
    path = r.dir + "/middle.rpp"
    g(
        f'step("Longer",function() r.SetMediaItemInfo_Value(I(1),"D_LENGTH",9.5) end) r.Main_SaveProjectEx(0,[[{path}]],0)'
    )
    saved = open(path).read()
    T.check("saved before it was written", saved.count("PT ") < 3 * before, saved.count("PT "))
    g(f'r.Main_openProject("noprompt:"..[[{path}]])')
    grows("... opened again: the new part is written", before)
    region(0, 2)
    g(
        'step("Longer",function() r.SetMediaItemInfo_Value(I(1),"D_LENGTH",9.5) end) r.DeleteTrack(r.GetTrack(0,0))'
    )
    time.sleep(0.5)
    region(0, 2)
    before = points()
    g(
        'step("Longer",function() r.SetMediaItemInfo_Value(I(1),"D_LENGTH",9.5) end) r.Main_OnCommand(40859,0)'
    )
    time.sleep(1)
    g("r.Main_OnCommand(40861,0)")
    grows("another project in front meanwhile: goes on when this one is back", before)


def turned(T, r):
    """the region gets another sound under its notes: reversed, transposed, glued, another file, a piece of a long note"""
    g = lambda c: r.lua(LUA + c, 60)
    only = "r.SelectAllMediaItems(0,false) r.SetMediaItemSelected(I(1),true) "
    pitches = lambda n: [round(q[2], 1) for q in n]
    same = "tostring(R.same(d,E.curve(d.track,d.notes,d.set)))"
    fits = lambda n, want, by=0.12: (
        len(n) == len(want) and all(abs(a[2] - b) <= by for a, b in zip(n, want))
    )
    hand = "local d=load(1) d.set.correct=100 d.notes[4].to=66 d.notes[4].t0=.3 write(d) "
    new(r)
    v = g(
        hand
        + only
        + f'r.Main_OnCommand(41051,0) local d=load(1) local n=d.notes[3] return {same}.." "..#d.notes.." "..tostring(n.to).." "..tostring(n.t0).." "..tostring(n.t1)'
    )
    T.check("reversed: noticed, and what the hand did is mirrored", v == "false 6 66.0 nil 0.3", v)
    n, _ = render(r, "local d=load(1) d.notes[3].t1=nil write(d)")
    T.check("and Update brings it right", fits(n, [58, 62, 66, 61, 60, 57]), n)
    v = g(
        only
        + f'r.Main_OnCommand(41051,0) local d=load(1) return {same}.." "..#d.notes.." "..tostring(d.notes[4].to)'
    )
    T.check("turned back", v == "false 6 66.0", v)
    new(r)
    r.lua(
        LUA
        + hand
        + only
        + 'r.UpdateArrange() r.Main_OnCommand(r.NamedCommandLookup("_RSREAPERTINO_REVERSE"),0)'
    )
    v = g(
        f'local d=load(1) return {same}.." "..tostring(d.notes[3].to).." "..tostring(r.Undo_CanUndo2(0))'
    )
    T.check(
        "Reverse by key or menu: the correction is turned around as well",
        v == "true 66.0 ReaPertino: Reverse regions",
        v,
    )
    new(r)
    v = g(
        'local d=load(1) d.set.correct=100 write(d) step("Transpose",function() dofile(S.."reapertino_pitch_tune.lua").to(K(1),7) end) local d=load(1) return '
        + same
    )
    T.check("transposed with our commands: goes along", v == "true", v)
    n, _ = render(r, "")
    T.check("and sounds a fifth higher, in tune", fits(n, [64, 67, 68, 71, 69, 65]), n)
    TUNE = 'local tune=dofile(S.."reapertino_pitch_tune.lua") '
    sung = 'local function sung() local e,o=r.TakeFX_GetEnvelope(K(1),0,1,false),{} for i=0,r.CountEnvelopePoints(e)-1 do o[#o+1]=string.format("%.2f",select(3,r.GetEnvelopePoint(e,i))) end return table.concat(o," ") end '
    v = g(
        TUNE
        + sung
        + 'local a=sung() tune.to(K(1),-90) local low=sung() tune.to(K(1),-40) tune.to(K(1),7) local b=sung() tune.to(K(1),127) tune.to(K(1),7) return tostring(a==b).." "..tostring(a==sung()).." "..tostring(a~=low)'
    )
    T.check("a drag far down or up and back: nothing is lost", v == "true true true", v)
    v = g('r.SetMediaItemTakeInfo_Value(K(1),"D_PITCH",0) local d=load(1) return ' + same)
    T.check("transposed by somebody else: noticed", v == "false", v)
    new(r)
    v = g(
        'local d=load(1) d.set.correct=100 d.set.tune=-39 d.set.root=9 d.set.scale="minor" write(d) '
        + TUNE
        + 'local function goals(by) local d=load(1) local o={} for i,n in ipairs(d.notes) do o[i]=string.format("%.2f",E.goal(d.set,n)-by) end return table.concat(o," "),d end local a=goals(0) tune.to(K(1),2) local b,d=goals(2) local h=d.set.root.." "..d.set.tune.." "..'
        + same
        + ' tune.to(K(1),.39) local c,d=goals(0) return tostring(a==b).." "..h.." | "..tostring(a==c).." "..d.set.root.." "..string.format("%.0f",d.set.tune).." | "..a'
    )
    T.check(
        "transposed: the scale goes along. Fine Tune: the singer is less flat now, the notes stay those that were meant",
        v.startswith("true 11 -39.0 true | true 9 0 |")
        or v.startswith("true 11 -39 true | true 9 0 |"),
        v,
    )
    new(r)
    v = g(
        hand
        + only
        + f"{TUNE} r.Main_OnCommand(41051,0) tune.mirror(I(1)) local d=load(1) return {same}"
    )
    T.check("reversed in the inspector: the correction is turned around as well", v == "true", v)
    n, _ = render(r, "")
    T.check("and heard so", fits(n, [58, 62, 66, 61, 60, 57]), n)
    new(r)
    n, _ = render(r, hand + "d.notes[4].t0=nil write(d) " + only + "r.Main_OnCommand(41588,0)")
    T.check("glued: it sounds the same", fits(n, [57, 60, 61, 66, 62, 58]), n)
    v = g('local d=load(1) return r.TakeFX_GetCount(K(1)).." "..tostring(d.text)')
    T.check("and starts anew, nothing is corrected twice", v == "0 nil", v)
    q = r.dir + "/long.wav"
    if not os.path.exists(q):
        voice(q, [(0.3, 11.5, 57.3)], 12, 16000)
    new(r)
    v = g(
        f'local d=load(1) d.set.correct=100 d.notes[4].to=66 write(d) r.SetMediaItemTake_Source(K(1),r.PCM_Source_CreateFromFile([[{q}]])) local d=load(1) return {same}.." "..#d.notes.." "..tostring(d.notes[1].to).." "..d.set.correct'
    )
    T.check("another file: its own notes, the settings stay", v == "false 1 nil 100", v)
    v = g(
        f'r.SetMediaItemTakeInfo_Value(K(1),"D_STARTOFFS",5) r.SetMediaItemInfo_Value(I(1),"D_LENGTH",1) local d=load(1) write(d) d=load(1) local e=r.TakeFX_GetEnvelope(K(1),0,0,false) local _,x=r.Envelope_Evaluate(e,.5,0,0) return {same}.." "..string.format("%.1f",x)'
    )
    T.check("a piece out of the middle of a long note", v == "true -0.3", v)


if __name__ == "__main__":
    T = Report("pitch region " + PART)
    with installed() as r:
        {
            "write": write,
            "later": later,
            "sound": sound,
            "looped": looped,
            "pulled": pulled,
            "turned": turned,
        }[PART](T, r)
    sys.exit(T.end())
