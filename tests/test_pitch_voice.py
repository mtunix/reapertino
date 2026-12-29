#!/usr/bin/env python3
"""The pitch shifter of Flex Pitch (effects/reapertino_voice.jsfx) as take FX with envelopes, on sounds made here whose pitch and formants are known. What counts is what REAPER renders.
python3 tests/test_pitch_voice.py pass       nothing to do: the sound sample for sample, also at its first one, in mono and stereo, at three sample rates; gain
python3 tests/test_pitch_voice.py pitch      a sung vowel moved by up to an octave: the pitch, the formants and the noise against the same voice made at that pitch
python3 tests/test_pitch_voice.py notes      one note of three moved: the others and the consonants stay as they are, and where it goes over nothing clicks
python3 tests/test_pitch_voice.py clear      a voice with small irregularities: no more noise between its harmonics than when it is sung at the new pitch, and no period of a wrong length
python3 tests/test_pitch_voice.py vibrato    a vibrato taken out and one put in
python3 tests/test_pitch_voice.py formants   formants moved without the pitch, and with it
python3 tests/test_pitch_voice.py rates      44.1 and 96 kHz, a slower region, one that begins and ends inside a note, a render that begins in the middle
python3 tests/test_pitch_voice.py odd        noise, silence, sides against each other, wrong pitches, the longest and shortest periods: never loud, never stuck
python3 tests/test_pitch_voice.py play       playing gives the same as rendering, also in a loop"""

import base64, math, random, struct
from array import array
from common import *

PART = (sys.argv + ["pass"])[1]
FX = (
    os.environ.get("VOICE_FX") or ROOT + "/effects/reapertino_voice.jsfx"
)  # another file: to see that the tests notice a mistake
NAME = "ReaPertino/reapertino_voice.jsfx"
PI2 = 2 * math.pi
FORM = ((620, 80), (1180, 90), (2500, 140), (3500, 220))  # formants of the vowel: Hz, width


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def tract(f, move=1.0):
    """what the mouth does to a line at f: the resonances and a slope, as a complex number"""
    s = 2j * math.pi * f
    h = 1
    for a, b in FORM:
        w, b = PI2 * a * move, math.pi * b
        h *= (w * w + b * b) / ((s + b) ** 2 + w * w)
    return h / (1 + (f / 900) ** 2) ** 0.5


def voice(m, sr=48000, move=1.0, breath=0.0, top=9000, seed=3, rise=0.02):
    """a vowel along the pitches m (one MIDI value per 5 ms). Exact: a sum of lines, each with the strength and phase of the tract at its place"""
    step = round(sr * 0.005)
    n = (len(m) - 1) * step
    f = [hz(m[i // step] + (m[i // step + 1] - m[i // step]) * (i % step) / step) for i in range(n)]
    o = [0.0] * n
    K = int(top / max(f))
    memo = {}

    def H(x):
        x = round(x)
        if x not in memo:
            memo[x] = tract(x, move)
        return memo[x]

    ph = []
    p = 0.0
    for x in f:
        p += PI2 * x / sr
        ph.append(p)
    grid = [[H(k * f[min(i * step, n - 1)]) for i in range(len(m) + 1)] for k in range(1, K + 1)]
    for k in range(1, K + 1):
        g = grid[k - 1]
        for i in range(n):
            a = i // step
            u = (i - a * step) / step
            h = g[a] + (g[a + 1] - g[a]) * u
            x = k * ph[i]
            o[i] += h.real * math.cos(x) - h.imag * math.sin(x)
    r = random.Random(seed)
    e = max(1, int(rise * sr))
    s = 0.12 / math.sqrt(sum(x * x for x in o) / n)
    return [
        (o[i] * s + (breath * r.gauss(0, 1) if breath else 0)) * min(1, i / e, (n - i) / e)
        for i in range(n)
    ]


def noise(t, sr=48000, level=0.05, seed=1):
    r = random.Random(seed)
    a = 0
    o = []
    n = int(t * sr)
    for i in range(n):
        b = r.gauss(0, 1)
        o.append((b - a) * level * min(1, i / 200, (n - i) / 200))
        a = b  # no lows: like an s
    return o


def save(path, x, sr=48000, right=None):
    d = array("f", x if right is None else [v for p in zip(x, right) for v in p])
    c = 1 if right is None else 2
    b = d.tobytes()
    with open(path, "wb") as f:
        f.write(
            b"RIFF"
            + struct.pack("<I", 36 + len(b))
            + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 3, c, sr, sr * c * 4, c * 4, 32)
            + b"data"
            + struct.pack("<I", len(b))
            + b
        )


def load(path):
    b = open(path, "rb").read()
    i = 12
    while b[i : i + 4] != b"data":
        if b[i : i + 4] == b"fmt ":
            c, sr, bits = struct.unpack("<HI", b[i + 10 : i + 16]) + struct.unpack(
                "<H", b[i + 22 : i + 24]
            )
        i += 8 + struct.unpack("<I", b[i + 4 : i + 8])[0]
    n = struct.unpack("<I", b[i + 4 : i + 8])[0]
    d = b[i + 8 : i + 8 + n]
    if bits == 24:
        a = [
            int.from_bytes(d[k : k + 3], "little", signed=True) / 8388608
            for k in range(0, len(d) // 3 * 3, 3)
        ]
    else:
        a = array("f")
        a.frombytes(d[: len(d) // 4 * 4])
    return [list(a[k::c]) for k in range(c)]


def lines(x, sr, f, at, cycles=6, top=5000):
    """the harmonics of f around the sample at: [complex strength], and how much of the sound they are (dB over the rest). f: Hz, the pitch stands still there"""
    h = round(cycles * sr / f / 2)
    a = at - h
    K = int(top / f)
    w = [0.5 + 0.5 * math.cos(math.pi * i / (h + 1)) for i in range(-h, h + 1)]
    W = sum(w)
    s = x[a : a + 2 * h + 1]
    o = []
    rest = list(s)
    for k in range(1, K + 1):
        c = PI2 * k * f / sr
        co = [math.cos(c * i) for i in range(-h, h + 1)]
        si = [math.sin(c * i) for i in range(-h, h + 1)]
        z = (
            complex(
                sum(v * p * q for v, p, q in zip(s, w, co)),
                -sum(v * p * q for v, p, q in zip(s, w, si)),
            )
            * 2
            / W
        )
        o.append(z)
        for i in range(2 * h + 1):
            rest[i] -= z.real * co[i] - z.imag * si[i]
    e = sum(p * v * v for p, v in zip(w, s))
    r = sum(p * v * v for p, v in zip(w, rest))
    return o, 10 * math.log10(e / (r + 1e-12) + 1e-12)


def cents(x, sr, m, at):
    """how far the pitch around the sample at is from the MIDI pitch m: by how much the strong harmonics turn in two periods"""
    f = hz(m)
    d = round(2 * sr / f)
    a, _ = lines(x, sr, f, at - d // 2, 3, 2500)
    b, _ = lines(x, sr, f, at - d // 2 + d, 3, 2500)
    best = (-1, 0)
    z = [(q * p.conjugate(), k + 1) for k, (p, q) in enumerate(zip(a, b))]
    for i in range(-240, 241):
        g = 1 + i / 4000
        s = sum(
            abs(c) * math.cos(math.atan2(c.imag, c.real) - PI2 * k * f * d / sr * g) for c, k in z
        )
        best = max(best, (s, g))
    return 1200 * math.log2(best[1])


def db(z):
    return 20 * math.log10(abs(z) + 1e-9)


def shape(x, sr, f, at, like):
    """dB, how far the harmonics are from those of like at the same pitch, without the difference in loudness. Only lines within 40 dB of the loudest"""
    a, _ = lines(x, sr, f, at)
    b, _ = lines(like, sr, f, at)
    t = max(map(db, b))
    d = [db(p) - db(q) for p, q in zip(a, b) if db(q) > t - 40]
    g = sum(d) / len(d)
    return math.sqrt(sum((v - g) ** 2 for v in d) / len(d))


def rms(x):
    return math.sqrt(sum(v * v for v in x) / max(1, len(x)))


def apart(a, b, tol=1e-9):
    """first and last sample at which two sounds differ, None: nowhere"""
    d = [i for i, (p, q) in enumerate(zip(a, b)) if not abs(p - q) <= tol]
    return (d[0], d[-1]) if d else None


def const(m, t):
    return [m] * (round(t / 0.005) + 1)


class Voice:
    def __init__(s, T, **k):
        s.T = T
        s.r = lab(0, **k)

    def __enter__(s):
        r = s.r.start()
        r.close_about()
        r.put("Effects/" + NAME, FX)
        s.rate(48000)
        return s

    def __exit__(s, *a):
        s.r.stop()

    def L(s, code, timeout=60):
        return s.r.lua("local r=reaper " + code, timeout)

    def rate(s, sr):
        s.sr = sr
        s.L(
            f'r.GetSetProjectInfo(0,"PROJECT_SRATE",{sr},true) r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true)'
        )

    def scene(
        s,
        x,
        shift=0,
        pitch=0,
        form=0,
        gain=0,
        right=None,
        sr=48000,
        off=0,
        length=None,
        rate=1,
        fx=True,
        loop=False,
    ):
        """a region with the sound x. The controls: a number, or a list of (second, value), or a function of the time.
        fx=False: the effect is there but off. REAPER leaves out the very last sample of a region as soon as it has any take FX"""
        save(s.r.dir + "/x.wav", x, sr, right)
        L = length or len(x) / sr / rate
        e = ""
        for k, v in enumerate((shift, pitch, form, gain)):
            if callable(v):
                v = [(i * 0.005, v(i * 0.005)) for i in range(int(L * rate / 0.005) + 2)]
            if isinstance(v, (int, float)):
                e += f"r.TakeFX_SetParam(k,0,{k},{v}) "
            else:
                open(s.r.dir + f"/e{k}", "w").write("\n".join("%.9f %.9f" % p for p in v))
                e += f'do local e=r.TakeFX_GetEnvelope(k,0,{k},true) r.DeleteEnvelopePointRange(e,-1,1e9) for l in io.lines([[{s.r.dir}/e{k}]]) do local a,b=l:match("(%S+) (%S+)") r.InsertEnvelopePoint(e,tonumber(a),tonumber(b),0,0,false,true) end r.Envelope_SortPoints(e) end '
        s.L(f"""r.Main_OnCommand(1016,0) while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end r.InsertTrackAtIndex(0,false) local t=r.GetTrack(0,0) r.SetMediaTrackInfo_Value(t,"D_VOL",1) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it)
          r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{s.r.dir}/x.wav]])) for n,v in pairs{{D_POSITION=0,D_LENGTH={L},B_LOOPSRC={int(loop)},D_FADEINLEN=0,D_FADEOUTLEN=0,D_FADEINLEN_AUTO=0,D_FADEOUTLEN_AUTO=0}} do r.SetMediaItemInfo_Value(it,n,v) end
          r.SetMediaItemTakeInfo_Value(k,"D_STARTOFFS",{off}) r.SetMediaItemTakeInfo_Value(k,"D_PLAYRATE",{rate})
          if r.TakeFX_AddByName(k,"JS:{NAME}",-1000)<0 then error("the effect is not there") end {e} r.TakeFX_SetEnabled(k,0,{str(bool(fx)).lower()}) r.UpdateArrange()""")
        s.len = L

    def render(s, a=0, b=None):
        o = s.r.dir + "/out.wav"
        if os.path.exists(o):
            os.remove(o)
        s.L(
            f'''for k,v in pairs{{RENDER_SETTINGS=0,RENDER_BOUNDSFLAG=0,RENDER_STARTPOS={a},RENDER_ENDPOS={b or s.len},RENDER_SRATE={s.sr},RENDER_CHANNELS=2,RENDER_TAILFLAG=0,RENDER_ADDTOPROJ=0,RENDER_DITHER=0,RENDER_NORMALIZE=0}} do r.GetSetProjectInfo(0,k,v,true) end
          for k,v in pairs{{RENDER_FILE=[[{s.r.dir}]],RENDER_PATTERN="out",RENDER_FORMAT="{base64.b64encode(b"evaw" + bytes([32, 0, 0])).decode()}"}} do r.GetSetProjectInfo_String(0,k,v,true) end r.Main_OnCommand(42230,0)''',
            120,
        )
        return load(o)

    def heard(s, x, **k):
        s.scene(x, **k)
        return s.render()


def pass_(T):
    with Voice(T) as v:
        x = voice(const(57, 0.5))
        x[0] = 0.3
        y = [a * 0.6 + b for a, b in zip(x, noise(0.5, level=0.02))]
        for sr in (48000, 44100, 96000):
            v.rate(sr)
            for what, right in (("mono", None), ("stereo", y)):
                dry = v.heard(x, right=right, fx=False)
                wet = v.heard(x, right=right)
                T.check(
                    f"{sr} Hz, {what}: all at 0 is the sound itself",
                    apart(dry[0], wet[0]) == apart(dry[1], wet[1]) == None
                    and len(dry[0]) == len(wet[0])
                    and rms(dry[0]) > 0.05,
                    (apart(dry[0], wet[0]), apart(dry[1], wet[1])),
                )
            wet = v.heard(x, right=y, pitch=57)
            T.check(
                "  also with a pitch and no shift",
                apart(dry[0], wet[0]) == apart(dry[1], wet[1]) == None,
            )
            wet = v.heard(x, right=y, shift=3, form=2)
            T.check(
                "  and with a shift and no pitch",
                apart(dry[0], wet[0]) == apart(dry[1], wet[1]) == None,
            )
        v.rate(48000)
        dry = v.heard(x, right=y, fx=False)
        wet = v.heard(x, right=y, gain=-6)
        g = 10 ** (-6 / 20)
        T.check(
            "gain -6 dB",
            apart([a * g for a in dry[0]], wet[0], 1e-7)
            == apart([a * g for a in dry[1]], wet[1], 1e-7)
            == None,
            rms(wet[0]) / rms(dry[0]),
        )
        wet = v.heard(x, gain=[(0, 0), (0.2, 0), (0.3, -12), (0.5, -12)])
        dry = v.heard(x, fx=False)
        T.check(
            "gain as an envelope: at its time",
            apart(dry[0][:9600], wet[0][:9600]) == None
            and apart([a * 10 ** (-12 / 20) for a in dry[0][14410:]], wet[0][14410:], 1e-7) == None,
        )
        T.check(
            "  and in between a straight line in dB",
            abs(20 * math.log10(rms(wet[0][11900:12100]) / rms(dry[0][11900:12100])) + 6) < 0.1,
        )


def pitch(T):
    with Voice(T) as v:
        for m, shifts in ((45, (1, -4)), (57, (0.3, -1, 3, 12, -12)), (69, (2, -5))):
            x = voice(const(m, 0.4), breath=0.0008)
            for s in shifts:
                o = v.heard(x, shift=s, pitch=m)[0]
                ideal = voice(const(m + s, 0.4), breath=0.0008)
                at = [9000, 11000, 13000]
                c = [cents(o, 48000, m + s, a) for a in at]
                e = shape(o, 48000, hz(m + s), 11000, ideal)
                n = lines(o, 48000, hz(m + s), 11000)[1]
                q = lines(ideal, 48000, hz(m + s), 11000)[1]
                T.check(f"{m} by {s}: the pitch", max(map(abs, c)) < 5, [round(a, 1) for a in c])
                T.check(
                    "  the formants where they were", e < (1.5 if m < 69 else 3.5), f"{e:.2f} dB"
                )
                T.check(
                    "  no more noise than in a voice sung there",
                    n > q - 7 or n > 30,
                    f"{n:.1f} instead of {q:.1f} dB",
                )
                T.check(
                    "  as loud",
                    abs(20 * math.log10(rms(o[8000:14000]) / rms(x[8000:14000])))
                    < (2.5 if abs(s) < 12 else 6.5),
                    rms(o[8000:14000]) / rms(x[8000:14000]),
                )


def three():
    """three notes, an s between the first two, the last two bound. The notes are at 0 to .3, .4 to .7, .7 to 1"""
    a = voice(const(57, 0.3))
    m = const(59, 0.3)[:-1] + const(61, 0.3)
    b = voice(m)
    x = a + noise(0.1) + b

    def p(t):
        return 57 if t < 0.298 else 0 if t < 0.402 else 59 if t < 0.7 else 61 if t < 0.998 else 0

    return x, p


def notes(T):
    with Voice(T) as v:
        x, p = three()
        dry = v.heard(x, fx=False)[0]
        for what, (a, b), shift in (
            ("the first", (0, 0.3), 2),
            ("the middle one", (0.4, 0.7), -1.5),
            ("the last", (0.7, 1), 1),
        ):
            for way in (0, 1):
                # both ways of writing it: the shift is 0 at the others, or the pitch
                o = v.heard(
                    x,
                    shift=(lambda t: shift if a <= t < b else 0) if way == 0 else shift,
                    pitch=p if way == 0 else lambda t: p(t) if a <= t < b else 0,
                )[0]
                d = apart(dry, o)
                T.check(
                    f"{what}, {('shift', 'pitch')[way]} at 0 elsewhere: nothing changes before",
                    d and d[0] / 48000 >= a - 0.006,
                    d,
                )
                # the pitch says when a note is over. A shift that comes to 0 before is no reason to go over to the sound itself: that would be a jump
                if way:
                    T.check(
                        "  and nothing later than 65 ms behind",
                        d and d[1] / 48000 < b + 0.065,
                        d and d[1] / 48000,
                    )
                elif a == 0.4:
                    T.check(
                        "  the one bound to it stays at its pitch",
                        abs(cents(o, 48000, 61, 40800)) < 4,
                        cents(o, 48000, 61, 40800),
                    )
                else:
                    T.check(
                        "  and nothing later than 65 ms behind",
                        d and d[1] / 48000 < b + 0.065,
                        d and d[1] / 48000,
                    )
                at = round((a + b) / 2 * 48000)
                m = p((a + b) / 2) + shift
                T.check(
                    "  it is where it should be",
                    abs(cents(o, 48000, m, at)) < 4,
                    cents(o, 48000, m, at),
                )
                if b < 0.4:
                    T.check(
                        "  the s stays the same",
                        apart(dry[round(0.315 * 48000) : 19200], o[round(0.315 * 48000) : 19200])
                        == None,
                        apart(dry[14400:19200], o[14400:19200]),
                    )
                j = lambda z: max(
                    abs(z[i + 1] - 2 * z[i] + z[i - 1])
                    for r in (range(200, 14300), range(19300, 47800))
                    for i in r
                )
                T.check("  no clicks", j(o) < 1.6 * j(dry), (j(o), j(dry)))
        o = v.heard(x, shift=lambda t: 2 if t < 0.3 else -2 if t < 0.7 else 1, pitch=p)[0]
        T.check(
            "all three, each its own way",
            max(
                abs(cents(o, 48000, m, round(t * 48000)))
                for t, m in ((0.15, 59), (0.55, 57), (0.85, 62))
            )
            < 5,
            [cents(o, 48000, m, round(t * 48000)) for t, m in ((0.15, 59), (0.55, 57), (0.85, 62))],
        )
        # a long note: what is left of its first period must not come back when the rings of the effect have gone round
        w = [
            sum(math.cos(PI2 * k * i / 200 + k * k) / k for k in range(1, 30)) * 0.05
            for i in range(200)
        ]
        x = [0.0] * 4800 + [w[i % 200] for i in range(96000)]
        o = v.heard(x, shift=12, pitch=lambda t: 69 + 12 * math.log2(240 / 440) if t >= 0.1 else 0)[
            0
        ]
        d = [abs(o[i + 100] - o[i]) for i in range(9600, 96000)]
        k = max(d) / max(map(abs, o[9600:96000]))
        T.check("a long steady note stays steady", k < 0.01, (k, (d.index(max(d)) + 9600) / 48000))


def alike(x, sr, m, at):
    """a period against the next one, over two and a half of them around the sample at: how much repeats against what does not (dB), and how far its length is from the pitch m (cents)"""
    t = sr / hz(m)
    n = round(2.5 * t)
    lo = round(t * 0.94) - 1
    hi = round(t * 1.06) + 1
    a = at - (n + round(t)) // 2
    u = x[a : a + n]
    e = sum(v * v for v in u)
    c = []
    for d in range(lo, hi + 1):
        w = x[a + d : a + d + n]
        c.append(sum(p * q for p, q in zip(u, w)) / math.sqrt(e * sum(v * v for v in w)))
    k = max(range(1, len(c) - 1), key=lambda i: c[i])
    p, q, r = c[k - 1 : k + 2]
    b = min(0.99999, q + (p - r) ** 2 / 8 / max(1e-12, 2 * q - p - r))
    return 10 * math.log10(b / (1 - b)), 1200 * math.log2(
        t / (lo + k + 0.5 * (p - r) / (p - 2 * q + r))
    )


def clear(T):
    with Voice(T) as v:
        for m, much, breath, s, least in (
            (66, 0.05, 0.0005, -5, 6.8),
            (57, 0.03, 0.001, 2, 2),
            (57, 0.03, 0.001, 5, 4.6),
        ):
            r = random.Random(7)
            q = [0, 0]
            w = []
            for i in range(161):
                q = [0.8 * q[0] + r.gauss(0, 1), q[0]]
                w.append(m + much * q[0] + 0.25 * math.sin(PI2 * 5.5 * i * 0.005))
            x = voice(w, breath=breath)
            at = range(6000, 32000, 1300)
            mid = lambda z: sorted(alike(z, 48000, w[a // 240] + s, a)[0] for a in at)[len(at) // 2]
            o = v.heard(x, shift=s, pitch=lambda t: w[min(160, int(t / 0.005 + 0.5))])[0]
            a, b = mid(o), mid(voice([p + s for p in w], breath=breath))
            T.check(
                f"{m} by {s}: as clear as sung there",
                a > b - least,
                f"{a:.1f} instead of {b:.1f} dB",
            )
        # now and then a period of another length: when others are left out it must not count for them too
        r = random.Random(2)
        x = voice([57 + (r.choice((-1, 1)) * 0.8 if i % 16 == 0 else 0) for i in range(161)])
        o = v.heard(x, shift=-7, pitch=57)[0]
        d = max(
            abs(alike(o, 48000, 50, a)[1] - alike(x, 48000, 57, a)[1])
            for a in range(6000, 32000, 700)
        )
        T.check("one period of another length stays one", d < 25, d)


def vibrato(T):
    with Voice(T) as v:
        wave = lambda t: 0.6 * math.sin(PI2 * 5.5 * t)
        n = round(0.8 / 0.005) + 1
        x = voice([60 + wave(i * 0.005) for i in range(n)])
        at = range(6000, 34000, 1500)
        o = v.heard(x, shift=lambda t: -wave(t), pitch=lambda t: 60 + wave(t))[0]
        c = [cents(o, 48000, 60, a) for a in at]
        T.check("60 cents of vibrato taken out", max(map(abs, c)) < 8, [round(a, 1) for a in c])
        x = voice(const(60, 0.8))
        o = v.heard(x, shift=wave, pitch=60)[0]
        c = [cents(o, 48000, 60 + wave(a / 48000), a) for a in at]
        T.check("and put in, at the right time", max(map(abs, c)) < 8, [round(a, 1) for a in c])


def formants(T):
    with Voice(T) as v:
        x = voice(const(50, 0.4))
        for f, s in ((3, 0), (-3, 0), (2, 4), (-2, -4)):
            o = v.heard(x, shift=s, pitch=50, form=f)[0]
            ideal = voice(const(50 + s, 0.4), move=2 ** (f / 12))
            e = shape(o, 48000, hz(50 + s), 11000, ideal)
            w = shape(o, 48000, hz(50 + s), 11000, voice(const(50 + s, 0.4)))
            c = cents(o, 48000, 50 + s, 11000)
            T.check(
                f"formants by {f}, pitch by {s}: as a voice of that size",
                e < 2.5 and w > e + 2,
                f"{e:.2f} dB, from the old size {w:.2f} dB",
            )
            T.check("  the pitch", abs(c) < 4, c)


def rates(T):
    with Voice(T) as v:
        x = voice(const(57, 0.5))
        for sr in (44100, 96000):
            v.rate(sr)
            o = v.heard(x, shift=2, pitch=57)[0]
            c = [cents(o, sr, 59, round(t * sr)) for t in (0.2, 0.3)]
            T.check(f"{sr} Hz: the pitch", max(map(abs, c)) < 4, c)
            T.check(
                "  the formants",
                shape(o, sr, hz(59), round(0.25 * sr), voice(const(59, 0.5), sr)) < 1.5,
                shape(o, sr, hz(59), round(0.25 * sr), voice(const(59, 0.5), sr)),
            )
        v.rate(48000)
        x, p = three()
        o = v.heard(x, shift=lambda t: -1.5 if 0.4 <= t < 0.7 else 0, pitch=p, rate=0.8)[0]
        c = [
            cents(o, 48000, m, round(t / 0.8 * 48000))
            for t, m in ((0.15, 57), (0.55, 57.5), (0.9, 61))
        ]
        T.check("a region at 0.8 of its speed: the envelopes run with it", max(map(abs, c)) < 8, c)
        # begins and ends inside of notes, the envelopes count from the edge of the region
        o = v.heard(x, off=0.1, length=0.45, shift=2, pitch=lambda t: p(t + 0.1))[0]
        dry = v.heard(x, off=0.1, length=0.45, fx=False)[0]
        T.check(
            "cut into the notes: they are moved",
            max(abs(cents(o, 48000, m, round(t * 48000))) for t, m in ((0.08, 59), (0.4, 61))) < 4,
        )
        T.check(
            "  the edges are neither silent nor loud",
            all(
                0.5 < rms(o[a:b]) / rms(dry[a:b]) < 1.7
                for a, b in ((0, 500), (200, 900), (20600, 21500), (20900, 21550))
            ),
            [
                rms(o[a:b]) / rms(dry[a:b])
                for a, b in ((0, 500), (200, 900), (20600, 21500), (20900, 21550))
            ],
        )
        v.scene(x, shift=2, pitch=p)
        w = v.render()[0]
        o = v.render(0.55, 0.9)[0]
        k = round(0.55 * 48000)
        T.check(
            "a render that begins in a note: sounds from its first sample on, in tune",
            0.5 < rms(o[:480]) / rms(w[k : k + 480]) < 1.7
            and abs(cents(o, 48000, 61, 2600)) < 4
            and abs(cents(o, 48000, 63, 11000)) < 4,
            (rms(o[:480]), rms(w[k : k + 480]), cents(o, 48000, 61, 2600)),
        )


def odd(T):
    with Voice(T) as v:
        x = voice(const(57, 0.4))
        n = noise(0.4, level=0.1)
        r = random.Random(5)
        w = [(i * 0.005, r.choice((0, 20, 36, 57, 90, 120)) + r.random()) for i in range(81)]
        for what, a, k in (
            ("noise said to be a note", n, dict(shift=5, pitch=60)),
            ("silence", [0.0] * 19200, dict(shift=5, pitch=60)),
            ("a pitch an octave too high", x, dict(shift=3, pitch=69)),
            ("too low", x, dict(shift=-3, pitch=45)),
            ("pitches that jump about", x, dict(shift=lambda t: 20 * math.sin(90 * t), pitch=w)),
            (
                "a steady tone on one side",
                [0.3 if i % 200 < 100 else -0.3 for i in range(19200)],
                dict(shift=-24, pitch=54.7, right=[0.2] * 19200),
            ),
            ("24 up at the top", voice(const(84, 0.4)), dict(shift=24, pitch=84)),
            ("24 down at the bottom", voice(const(34, 0.4)), dict(shift=-24, pitch=34)),
            (
                "all at once",
                x,
                dict(
                    shift=[(0, 0), (0.1, 24), (0.2, -24), (0.4, 24)],
                    pitch=57,
                    form=[(0, -12), (0.4, 12)],
                    gain=6,
                ),
            ),
        ):
            t = time.time()
            o = v.heard(a, **k)
            p = max(map(abs, o[0] + o[1]))
            T.check(
                what + ": no more than four times as loud, no gaps in the numbers",
                all(q == q for q in o[0])
                and p <= 4 * max(0.01, max(map(abs, a))) * (2 if "gain" in k else 1),
                p,
            )
            T.check("  and done soon", time.time() - t < 20, time.time() - t)
        # sides against each other, and one side silent: each side keeps its own sound
        o = v.heard(x, right=[-a for a in x], shift=2, pitch=57)
        T.check(
            "sides against each other: in tune, and still against each other",
            abs(cents(o[0], 48000, 59, 10000)) < 4 and max(abs(a + b) for a, b in zip(*o)) < 1e-6,
            (cents(o[0], 48000, 59, 10000), max(abs(a + b) for a, b in zip(*o))),
        )
        o = v.heard(x, right=[0.0] * len(x), shift=2, pitch=57)
        T.check(
            "one side silent: stays silent",
            max(map(abs, o[1])) < 1e-7 and abs(cents(o[0], 48000, 59, 10000)) < 4,
            max(map(abs, o[1])),
        )
        o = v.heard(x, right=[0.0] * 48 + [0.5 * a for a in x[:-48]], shift=2, pitch=57)
        q = voice(const(59, 0.4))
        a = lines(o[0], 48000, hz(59), 10000)[0]
        b = lines(o[1], 48000, hz(59), 10000)[0]
        T.check(
            "the right side a millisecond later: still that much later",
            all(
                abs(
                    math.remainder(math.atan2(z.imag, z.real) + PI2 * (k + 1) * hz(59) * 0.001, PI2)
                )
                < 0.35
                for k, z in enumerate(b[k] / a[k] for k in range(4))
            ),
            [math.atan2((b[k] / a[k]).imag, (b[k] / a[k]).real) for k in range(4)],
        )


def play(T):
    with Voice(T) as v:
        x, p = three()
        x = x + x
        v.scene(x, shift=2, pitch=lambda t: p(t % 1))
        whole = v.render()[0]

        def recorded(a, b, loop=False):
            v.L(f"""while r.CountTracks(0)>1 do r.DeleteTrack(r.GetTrack(0,1)) end r.InsertTrackAtIndex(1,false) local s,d=r.GetTrack(0,0),r.GetTrack(0,1) r.CreateTrackSend(s,d) for k,q in pairs{{I_RECARM=1,I_RECMODE=1,I_RECMON=0}} do r.SetMediaTrackInfo_Value(d,k,q) end
              r.GetSetProjectInfo_String(0,"RECORD_PATH",[[{v.r.dir}/rec]],true) r.GetSet_LoopTimeRange(true,true,{a},{b},false) r.GetSetRepeat({int(loop)}) r.SetEditCurPos({a},false,false) r.Main_OnCommand(1013,0)""")
            time.sleep((b - a) * (2.6 if loop else 1) + 0.8)
            f = v.L(
                """r.Main_OnCommand(40667,0) r.GetSetRepeat(0) local it=r.GetTrackMediaItem(r.GetTrack(0,1),0) if not it then return "" end return r.GetMediaSourceFileName(r.GetMediaItemTake_Source(r.GetTake(it,0)),"")"""
            )
            return load(f)[0] if f else []

        o = recorded(0, 1.5)
        n = min(len(o), 60000)
        T.check(
            f"played: the same as rendered, {n / 48000:.2f} s",
            n > 48000 and apart(o[:n], whole[:n], 1e-6) == None,
            (len(o), apart(o[:n], whole[:n], 1e-6)),
        )
        o = recorded(0.45, 0.95, True)
        T.check(
            "in a loop: goes on without a gap",
            len(o) > 40000
            and min(rms(o[i : i + 960]) for i in range(0, min(len(o), 52000) - 960, 960)) > 0.03,
            (
                len(o),
                [round(rms(o[i : i + 960]), 3) for i in range(0, min(len(o), 52000) - 960, 960)],
            ),
        )


def main():
    T = Report("pitch voice " + PART)
    {
        "pass": pass_,
        "pitch": pitch,
        "notes": notes,
        "clear": clear,
        "vibrato": vibrato,
        "formants": formants,
        "rates": rates,
        "odd": odd,
        "play": play,
    }[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
