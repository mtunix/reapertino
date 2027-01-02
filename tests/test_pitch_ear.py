#!/usr/bin/env python3
"""The ear of Flex Pitch (scripts/reapertino_pitch_ear.lua). The voices and instruments are made here, so the pitch is known at every moment.
python3 tests/test_pitch_ear.py voices    sung phrases from bass to soprano: every note, its pitch, no pitch in s, f, t; fast runs, scoops, glides
python3 tests/test_pitch_ear.py notes     vibrato, drift, the same note again, short gaps, how a note is measured
python3 tests/test_pitch_ear.py hard      noise, breath, a room, a weak first partial, weak odd partials, very quiet
python3 tests/test_pitch_ear.py players   bass, guitar, flute, saxophone, synthesizer; to the cent from 41 Hz to 1.5 kHz
python3 tests/test_pitch_ear.py several   chords, choirs and mixes give no notes
python3 tests/test_pitch_ear.py drums     drums, noise, wind and whispering have none either
python3 tests/test_pitch_ear.py files     sample rates, channels, broken samples, tiny, silent and missing files, sections
python3 tests/test_pitch_ear.py steps     small steps, speed, parts of a file, the memory"""

import math, os, random, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from test_flex_ear import kick, snare, hat, crash, string, mix, write, floats, wide
from test_flex_ear import BROKEN_OFF, CHUNK

PART = (sys.argv[1:] + ["voices"])[0]
SR = 48000
PI2 = 2 * math.pi


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


# a singer ----------------------------------------------------------------------------------------------------------------
VOWEL = dict(
    a=((730, 90), (1150, 110), (2600, 160), (3500, 220)),
    e=((480, 80), (1900, 120), (2550, 160), (3500, 220)),
    i=((300, 70), (2250, 120), (3000, 180), (3600, 220)),
    o=((480, 80), (850, 100), (2450, 160), (3300, 220)),
    u=((330, 70), (780, 100), (2300, 160), (3250, 220)),
)
FLUTE = (1, 0.35, 0.18, 0.05, 0.03, 0.01)
SAX = (0.5, 0.8, 1, 0.7, 0.5, 0.4, 0.3, 0.2, 0.15, 0.1)
PARTIAL = dict(
    voice=lambda k: k**-1.1,
    thin=lambda k: k**-0.7 * (0.03 if k == 1 else 1),
    even=lambda k: 1 / k * (1 if k % 2 == 0 else 0.16),
    saw=lambda k: 1 / k,
    square=lambda k: k % 2 / k,
    flute=lambda k: FLUTE[k - 1] if k < 7 else 0,
    sine=lambda k: k == 1,
    sax=lambda k: SAX[k - 1] if k < 11 else 0.5 / k,
)
TABLES = {}


def table(kind, K):
    """one wave of a source with K partials, 1024 values and the first once more"""
    if (kind, K) not in TABLES:
        s = [0.0] * 1025
        sine = [math.sin(PI2 * i / 1024) for i in range(1024)]
        for k in range(1, K + 1):
            a = PARTIAL[kind](k)
            if a:
                p = round(0.09 * k * k * 1024 / PI2)
                for i in range(1025):
                    s[i] += a * sine[(k * i + p) % 1024]
        m = (sum(v * v for v in s) / 1025) ** 0.5
        TABLES[kind, K] = [v / m for v in s]
    return TABLES[kind, K]


def mouth(x, vowel, sr):
    """formants side by side"""
    o = [0.044 * v for v in x]
    for q, (f, b) in enumerate(VOWEL[vowel]):
        if f > sr * 0.45:
            continue
        r = math.exp(-math.pi * b / sr)
        a, c = 2 * r * math.cos(PI2 * f / sr), -r * r
        g = 2.2 * (1 - r * r) * 0.5 * (1, -1.05, 0.675, -0.45)[q]
        y = z = p = w = 0.0
        for i, v in enumerate(x):
            t = v - w + a * y + c * z
            w = p
            p = v
            z = y
            y = t
            o[i] += g * t
    return o


LONG = dict(s=0.11, f=0.09, t=0.075, n=0.07, l=0.06, h=0.06)


def N(m, d, c=None, **k):
    return dict(m=m, d=d, c=c, **k)


def sing(
    notes, sr=SR, seed=1, kind="voice", vowel="a", jitter=4, breath=0.02, hiss=1e-4, portamento=0.06
):
    """notes: N(pitch, seconds, what stands before it: s f t n l h, a pause in seconds, or None: legato). vib: (semitones up and down, Hz), scoop: (semitones, seconds), drift: (semitones at the beginning, at the end), glide: seconds.
    Gives the samples, the notes [(from, to, pitch)], and the pitch of every 5 ms: MIDI, None where nothing is sung, -1 where it dies away or a voiced consonant stands"""
    R = random.Random(seed)
    n0 = int(0.3 * sr)
    f = [0.0] * n0
    amp = [0.0] * n0
    truth = []
    spans = []
    last = None
    for q in notes:
        c = q["c"]
        m = q["m"]
        n = int((c if isinstance(c, float) else LONG.get(c, 0)) * sr)
        a = len(f)
        if c in (
            "n",
            "l",
        ):  # voiced: the pitch goes on, the sound gets darker and quieter, with an l hardly quieter
            p = m if last is None else last
            f += [p + (m - p) * (0.5 - 0.5 * math.cos(math.pi * i / n)) for i in range(n)]
            amp += [0.28 if c == "n" else 0.8] * n
            spans.append((c, a, a + n))
        elif c:
            f += [0.0] * n
            amp += [0.0] * n
            last = None
            spans += [(c, a, a + n)] * isinstance(c, str)
        a = len(f)
        n = int(q["d"] * sr)
        depth, rate = q.get("vib", (0, 5))
        far, sec = q.get("scoop", (0, 0.1))
        d0, d1 = q.get("drift", (0, 0))
        glide = q.get("glide", portamento) if last is not None and c is None else 0
        ph = R.uniform(0, 6)
        for i in range(n):
            t = i / sr
            u = t / q["d"]
            p = (
                m
                + (d0 * (1 - 2 * u) if u < 0.5 else d1 * (2 * u - 1))
                + depth * math.sin(PI2 * rate * t + ph) * min(1, max(0, (t - 0.08) / 0.12))
            )
            if t < sec:
                p += far * (0.5 + 0.5 * math.cos(math.pi * t / sec))
            if t < glide:
                p = last + (p - last) * (0.5 - 0.5 * math.cos(math.pi * t / glide))
            f.append(p)
        last = f[-1]
        amp += [1.0] * n
        truth.append((a / sr, len(f) / sr, m))
    f += [0.0] * n0
    amp += [0.0] * n0
    n = len(f)
    x = [0.0] * n
    y = hold = ph = j = 0.0
    up, down = 1 - math.exp(-1 / (0.006 * sr)), 1 - math.exp(-1 / (0.01 * sr))
    kj = math.exp(-PI2 * 12 / sr)
    js = jitter / 100 * math.sqrt(1 - kj * kj)
    sh = 1
    w = 0
    for i in range(n):
        y += (amp[i] - y) * (up if amp[i] > y else down)
        p = f[i]
        if p:
            hold = p
        elif hold and y > 0.01:
            p = f[i] = -hold  # the voice dies away
        if p:
            if i % 16 == 0 or not f[i - 1] or not w:
                h = hz(abs(p) + j)
                w = h / sr
                T = table(
                    kind,
                    max(
                        c
                        for c in (1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96)
                        if c <= max(1, 0.42 * sr / h)
                    ),
                )
            j = j * kj + js * R.gauss(0, 1)
            ph += w
            if ph >= 1:
                ph -= 1
                sh = 1 + R.gauss(0, 0.005 * jitter)
            q = ph * 1024
            b = int(q)
            x[i] = (
                (T[b] + (T[b + 1] - T[b]) * (q - b)) * sh
                + (R.gauss(0, breath) * (0.4 + 1.2 * (ph < 0.4)) if breath else 0)
            ) * y
    for c, a, b in spans:
        if c == "h":
            for i in range(a, b):
                x[i] += R.gauss(0, 0.12) * min(1, (i - a) / (0.01 * sr), (b - i) / (0.01 * sr))
    if kind in ("voice", "thin", "even"):
        x = mouth(x, vowel, sr)
    for c, a, b in spans:
        if c in "nl":
            y = x[a]
            g = 0.12 if c == "n" else 0.07
            for i in range(a, b):
                y += (x[i] - y) * g
                x[i] = y
        elif c in "sft":
            l = l2 = 0.0
            for i in range(a, b):
                v = R.gauss(0, 1)
                u = (i - a) / (b - a)
                h = v - l
                hh = h - l2
                l = v
                l2 = h
                x[i] += (0.175 * hh if c == "s" else 0.09 * v if c == "f" else 0.16 * hh) * (
                    min(1, u * 8, (1 - u) * 8)
                    if c != "t"
                    else 0
                    if u < 0.6
                    else math.exp((0.6 - u) * 9)
                )
    for c, a, b in spans:
        if c in "nl":
            f[a:b] = [-1] * (b - a)
    return (
        [0.2 * v + R.gauss(0, hiss) for v in x],
        truth,
        [
            (lambda p: p if p > 0 else None if p == 0 else -1)(f[int(i * 0.005 * sr)])
            for i in range(int(n / sr / 0.005))
        ],
    )


def room(x, sr, wet, rt):
    o = [0.0] * len(x)
    for d in (0.0297, 0.0371, 0.0411, 0.0437):
        n = int(d * sr)
        b = [0.0] * n
        g = 10 ** (-3 * d / rt)
        for i, v in enumerate(x):
            k = i % n
            y = b[k]
            o[i] += y
            b[k] = v + g * y
    for d in (0.005, 0.0017):
        n = int(d * sr)
        b = [0.0] * n
        for i, v in enumerate(o):
            k = i % n
            y = b[k]
            z = v + 0.7 * y
            o[i] = y - 0.7 * z
            b[k] = z
    return [a + wet * 0.35 * b for a, b in zip(x, o)]


def noisy(x, db, seed=5):
    R = random.Random(seed)
    l = [v * v for v in x if abs(v) > 1e-3]
    g = (sum(l) / len(l)) ** 0.5 * 10 ** (-db / 20)
    return [v + R.gauss(0, g) for v in x]


def plucked(ms, ds, sr=SR, seed=4):
    """strings one after the other, each damped by the next"""
    R = random.Random(seed)
    t = 0.3
    ev = []
    truth = []
    for i, m in enumerate(ms):
        d = ds[i % len(ds)]
        s = string(hz(m), d - 0.005, 1.2, 0.8, R)
        n = int(0.03 * SR)
        for k in range(n):
            s[-1 - k] *= k / n
        ev.append((t, s, 1))
        truth.append((t, t + d, m))
        t += d
    c = [None] * int((t + 0.3) / 0.005)
    for a, b, m in truth:
        for i in range(int(a / 0.005) + 1, int(b / 0.005)):
            c[i] = m if i * 0.005 < b - 0.035 else -1
    return mix(t + 0.3, ev), truth, c


# asking the ear ------------------------------------------------------------------------------------------------------------
class Ear:
    def __init__(s, r, T):
        s.r = r
        s.T = T
        s.k = 0
        s.sum = [0] * 8
        s.L(
            "ear=dofile([["
            + ROOT
            + "/scripts/reapertino_pitch_ear.lua]]) function hear(src,step,from,to,alone,picked) local j=ear.job(src,from,to,alone,picked) while not j:step(step or .05) do end return j end return 1"
        )

    def L(s, c):
        return s.r.lua("local r=reaper " + c, 170)

    def hear(s, path, args=""):
        t = s.L(
            f'local src=r.PCM_Source_CreateFromFile([[{path}]]) local j=hear(src{args}) if j.fault then return "!"..j.fault end local t,o=j.track,{{}} for i=1,t.n do o[i]=("%.3f %.2f %.1f"):format(t.p[i] or -1,t.c[i],t.e[i]) end o[#o+1]="notes" '
            'for _,n in ipairs(j.notes) do local m=ear.measure(t,n.s0,n.s1) o[#o+1]=("%.4f %.4f %.4f %.3f %.3f %.3f %.2f"):format(n.s0,n.s1,n.p,m.d0,m.d1,m.vib,m.rate) end r.PCM_Source_Destroy(src) return tostring(j.poly).." "..t.t0.." "..t.dt.."\\n"..table.concat(o,"\\n")'
        )
        if t[0] == "!":
            return t[1:]
        a, _, b = t.partition("notes")
        a = a.split("\n")
        poly, t0, dt = a[0].split()
        v = [tuple(map(float, l.split())) for l in a[1:] if l]
        n = [tuple(map(float, l.split())) for l in b.split("\n") if l]
        s.T.check(
            "notes in order, not over each other, none shorter than 60 ms: "
            + os.path.basename(path),
            all(p[1] <= q[0] + 1e-6 for p, q in zip(n, n[1:]))
            and all(q[1] - q[0] >= 0.0599 for q in n),
            n,
        )
        return dict(
            poly=poly == "true",
            t0=float(t0),
            dt=float(dt),
            p=[q[0] for q in v],
            c=[q[1] for q in v],
            e=[q[2] for q in v],
            notes=n,
        )

    def sound(s, x, sr=SR, **k):
        s.k += 1
        return s.hear(write(s.r.dir + f"/{s.k}.wav", [x], sr, **k))

    def judge(
        s,
        name,
        sung,
        sr=SR,
        gross=0.5,
        miss=1.5,
        false=1.5,
        fine=4,
        missed=0,
        extra=0,
        near=0.05,
        voicing=True,
        **k,
    ):
        """hears it and compares everything: gross: % of the frames more than half a semitone off, miss and false: % without a pitch where one is, and the other way round, fine: cents, the median of the errors"""
        x, truth, curve = sung
        h = s.sound(x, sr, **k)
        p = h["p"]
        n = min(len(p), len(curve))
        on = [c is not None and c >= 0 for c in curve]
        change = set()
        for i in range(1, n):
            if (curve[i] is None) != (curve[i - 1] is None) or on[i] != on[i - 1]:
                change.update(range(i - 4, i + 4))
        g = o = hit = 0
        a = b = c = d = 0
        e = []
        for i in range(n):
            if i in change:
                continue
            if on[i]:
                a += 1
                if p[i] < 0:
                    b += 1
                else:
                    v = 100 * (p[i] - curve[i])
                    hit += 1
                    if abs(v) > 50:
                        g += 1
                        o += abs(abs(v) - 1200) < 100
                    else:
                        e.append(abs(v))
            elif curve[i] is None:
                c += 1
                d += p[i] >= 0
        left = list(h["notes"])
        lost = []
        for t0, t1, m in truth:
            q = [
                z for z in left if t0 - 0.12 <= z[0] <= t0 + near and abs(z[2] - m) <= 0.5
            ]  # a voiced consonant may belong to its note
            if q:
                left.remove(min(q, key=lambda z: abs(z[0] - t0)))
            else:
                lost.append((round(t0, 2), round(t1 - t0, 2), m))
        e.sort()
        mid = e[len(e) // 2] if e else 99
        s.sum = [u + v for u, v in zip(s.sum, (hit, g, o, a, b, c, d, 0))]
        s.found = getattr(s, "found", 0) + len(truth) - len(lost)
        s.true = getattr(s, "true", 0) + len(truth)
        s.heard = getattr(s, "heard", 0) + len(h["notes"])
        T = s.T
        pc = lambda u, v: 100 * u / max(1, v)
        T.check(name + ": one voice", not h["poly"])
        T.check(
            f"{name}: at most {gross}% of the frames off by more than half a semitone",
            pc(g, hit) <= gross,
            f"{pc(g, hit):.2f}%, by an octave {pc(o, hit):.2f}%",
        )
        T.check(
            f"{name}: at most {miss}% of what is sung without a pitch",
            pc(b, a) <= miss,
            f"{pc(b, a):.2f}%",
        )
        T.check(
            f"{name}: at most {false}% of the rest with one",
            not voicing or pc(d, c) <= false,
            f"{pc(d, c):.2f}%",
        )
        T.check(f"{name}: {fine} cents", mid <= fine, f"{mid:.2f}")
        T.check(
            f"{name}: {len(truth)} notes, none else",
            len(lost) <= missed and len(left) <= extra,
            f"missed {lost}, not there {[tuple(round(v, 2) for v in q[:3]) for q in left]}",
        )
        return h

    def tell(s):
        q = s.sum
        pc = lambda u, v: 100 * u / max(1, v)
        print(
            f"  off by more than 50 cents {pc(q[1], q[0]):.2f}%, by an octave {pc(q[2], q[0]):.2f}%, voicing missed {pc(q[4], q[3]):.2f}%, false {pc(q[6], q[5]):.2f}%, notes {s.found} of {s.true} found, {s.heard} heard"
        )


def scale(ms, cs, d=0.4, **k):
    return [N(m, d, c, **k) for m, c in zip(ms, cs)]


MAN = [
    N(48, 0.5, "s"),
    N(50, 0.4),
    N(52, 0.35, "t"),
    N(52, 0.35, "t"),
    N(55, 0.8, vib=(0.5, 5.5)),
    N(53, 0.3, "n"),
    N(52, 0.3, "s"),
    N(48, 0.9, 0.3, scoop=(-2, 0.12), vib=(0.3, 5.0)),
    N(45, 0.5, "f"),
    N(43, 0.6),
]
WOMAN = [
    N(64, 0.4, "h"),
    N(66, 0.3),
    N(68, 0.25, "s"),
    N(69, 0.9, vib=(0.8, 6)),
    N(69, 0.4, "s"),
    N(69, 0.4, "t"),
    N(71, 0.3, "n"),
    N(73, 1.2, "t", vib=(1.2, 5.5), scoop=(-3, 0.12)),
    N(68, 0.4, 0.25),
    N(64, 0.8, "f", vib=(0.4, 6)),
]


def voices(T):
    with lab() as r:
        E = Ear(r, T)
        E.judge("a man", sing(MAN, seed=2, vowel="o"))
        E.judge("a woman, 44.1 kHz", sing(WOMAN, 44100, seed=3, vowel="e"), 44100)
        E.judge(
            "a soprano up to 1.3 kHz",
            sing(
                [
                    N(76, 0.5, "h"),
                    N(79, 0.4),
                    N(81, 0.9, vib=(1, 6)),
                    N(84, 1.0, vib=(1.3, 6.2)),
                    N(88, 0.6, "s"),
                    N(86, 0.4),
                    N(81, 0.5),
                    N(77, 0.7, "t", vib=(0.9, 6)),
                ],
                seed=4,
            ),
        )
        E.judge(
            "a bass down to 65 Hz",
            sing(
                [
                    N(40, 0.6, "h"),
                    N(43, 0.4, "t"),
                    N(45, 0.5),
                    N(38, 0.8, "s", vib=(0.3, 5)),
                    N(36, 0.7, "n"),
                    N(41, 0.5, "f"),
                ],
                seed=5,
                vowel="u",
                jitter=8,
            ),
            fine=6,
        )
        E.judge(
            "a low voice with a wide, fast vibrato",
            sing(
                [
                    N(41, 1.0, "h", vib=(1.3, 6.8)),
                    N(38, 1.0, "t", vib=(1.4, 7)),
                    N(43, 0.8, "s", vib=(1.0, 6)),
                ],
                seed=15,
                vowel="e",
            ),
            gross=2,
            fine=9,
        )
        run = (
            [N(60, 0.4, "h")]
            + [
                N(m, 0.12)
                for m in (
                    62,
                    64,
                    65,
                    67,
                    65,
                    64,
                    62,
                    60,
                    62,
                    63,
                    65,
                    67,
                    68,
                    67,
                    65,
                    63,
                    62,
                    60,
                    59,
                )
            ]
            + [N(60, 0.7)]
        )
        E.judge("a run of 19 notes of 120 ms", sing(run, seed=6, portamento=0.035), gross=1)
        run = [dict(q, m=q["m"] - 12) for q in run]
        E.judge("and an octave lower", sing(run, seed=7, portamento=0.035), gross=1, fine=5)
        E.judge(
            "scoops and glides belong to the note they lead to",
            sing(
                [
                    N(60, 0.6, 0.1, scoop=(-3, 0.15)),
                    N(64, 0.6, 0.2, scoop=(-1.5, 0.1)),
                    N(62, 0.6, glide=0.15),
                    N(67, 0.7, glide=0.18),
                    N(65, 0.6, "t", scoop=(2, 0.12)),
                    N(60, 0.8, glide=0.2),
                ],
                seed=8,
                vowel="o",
            ),
        )
        E.tell()


def notes(T):
    with lab() as r:
        E = Ear(r, T)
        deep = ((60, 1.5, 5.0), (62, 1.5, 6.5), (64, 1.0, 4.3), (65, 0.6, 7.5), (60, 1.5, 7.8))
        h = E.judge(
            "vibrato up to a semitone and a half up and down does not part a note",
            sing(
                [
                    N(m, 1.4, "h" if i == 0 else "s" if i == 2 else None, vib=(a, f))
                    for i, (m, a, f) in enumerate(deep)
                ],
                seed=9,
            ),
            gross=1,
            fine=7,
            near=0.08,
        )
        T.check(
            "how deep and how fast it is",
            len(h["notes"]) == 5
            and all(
                0.75 * a <= n[5] <= 1.08 * a and abs(n[6] - f) < 0.05 * f + 0.2
                for n, (m, a, f) in zip(h["notes"], deep)
            ),
            [(n[5], n[6]) for n in h["notes"]],
        )
        T.check(
            "the pitch of a note is the middle of its vibrato, within 8 cents",
            all(abs(n[2] - m) < 0.08 for n, (m, a, f) in zip(h["notes"], deep)),
            [n[2] for n in h["notes"]],
        )
        h = E.judge(
            "drift",
            sing(
                [
                    N(60, 1.2, "h", drift=(-0.4, 0.3)),
                    N(62.3, 1.0, "s", drift=(0.3, -0.5)),
                    N(63.8, 1.0, "t", drift=(0, -0.6)),
                ],
                seed=10,
            ),
        )
        want = ((-0.4, 0.3), (0.3, -0.5), (0, -0.6))
        T.check(
            "drift at the beginning and the end within 0.2 semitones",
            len(h["notes"]) == 3
            and all(
                abs(n[3] - a) < 0.2 and abs(n[4] - b) < 0.2 for n, (a, b) in zip(h["notes"], want)
            ),
            [n[3:5] for n in h["notes"]],
        )
        T.check(
            "no vibrato where there is none",
            all(n[5] < 0.1 for n in h["notes"]),
            [n[5] for n in h["notes"]],
        )
        E.judge(
            "the same note again after each kind of consonant or a short pause",
            sing(
                [N(60, 0.3, c) for c in ("h", "t", "s", "n", "f", "n", "t", "h", 0.08, 0.1, "n")]
                + [N(62, 0.25, c) for c in ("t", "n", "n", "s")],
                seed=14,
            ),
        )
        E.judge(
            "the same note again after an l, which is hardly quieter",
            sing(
                [N(60, 0.3, c) for c in ("h", "l", "l", "n", "l")]
                + [N(55, 0.25, "l") for _ in range(5)],
                seed=21,
            ),
        )
        E.judge(
            "a scoop of little more than a semitone is no note of its own",
            sing(
                [
                    N(m, 0.8, "h" if i == 0 else "t", scoop=(-a, 0.15))
                    for i, (m, a) in enumerate(
                        ((60, 1.2), (64, 1.4), (59, 1.0), (62, 1.3), (67, 1.5))
                    )
                ],
                seed=22,
            ),
        )
        E.judge(
            "two notes with a vibrato of two semitones up and down",
            sing([N(62, 1.6, "h", vib=(2, 5.6)), N(58, 1.5, vib=(1.95, 5.2))], seed=26),
            gross=2,
            fine=9,
            near=0.1,
        )
        E.judge(
            "a note of 75 ms at the edge of a phrase, legato, is one",
            sing(
                [
                    q
                    for m in (57, 62, 55)
                    for q in (N(m, 0.075, 0.3), N(m + 3, 0.4), N(m + 1, 0.075))
                ],
                seed=23,
                portamento=0.03,
            ),
        )
        # a voice that breaks for a moment, without getting quieter: noise in place of 30 ms of the tone
        x, t, c = sing([N(57, 1.5, "h")], seed=16)
        R = random.Random(1)
        a = int(1.0 * SR)
        for i in range(a, a + int(0.03 * SR)):
            x[i] = R.gauss(0, 0.06)
        h = E.sound(x)
        T.check(
            "30 ms without a pitch inside a note do not part it", len(h["notes"]) == 1, h["notes"]
        )
        h = E.sound(sing([N(57, 0.04, "t"), N(57, 0.6, 0.3), N(64, 0.03), N(57, 0.6)], seed=17)[0])
        T.check(
            "sounds of 30 and 40 ms are no notes",
            1 <= len(h["notes"]) <= 2 and all(abs(n[2] - 57) < 0.1 for n in h["notes"]),
            h["notes"],
        )
        h = E.judge("two notes, legato", sing([N(60, 0.5, "t"), N(64, 0.5)], seed=18))
        T.check(
            "legato notes touch",
            len(h["notes"]) == 2 and h["notes"][0][1] == h["notes"][1][0],
            h["notes"],
        )
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{r.dir}/{E.k}.wav]]) local t=hear(s).track return tostring(ear.measure(t,0,.2)).." "..tostring(ear.measure(t,-5,-4)).." "..tostring(ear.measure(t,50,60))'
        )
        T.check("nothing to measure where nothing is sung", v == "nil nil nil", v)
        E.tell()


def hard(T):
    with lab() as r:
        E = Ear(r, T)
        man = sing(MAN, seed=2, vowel="o")
        woman = sing(WOMAN, seed=3, vowel="e")
        again = lambda s, x: (x, s[1], s[2])
        E.judge("noise 20 dB below", again(man, noisy(man[0], 20)))
        E.judge("noise 10 dB below", again(woman, noisy(woman[0], 10)))
        E.judge("noise 5 dB below", again(man, noisy(man[0], 5)), miss=3)
        E.judge(
            "a room that rings for a second",
            again(woman, room(woman[0], SR, 0.2, 1.1)),
            gross=2,
            fine=5,
            voicing=False,
            missed=1,
            extra=1,
        )
        E.judge(
            "a man in a room",
            again(man, room(man[0], SR, 0.25, 1.0)),
            gross=2,
            fine=5,
            voicing=False,
            missed=1,
            extra=1,
        )
        for seed, vowel, wet, rt in ((26, "a", 0.3, 2.0), (27, "e", 0.4, 1.5)):
            x = sing(
                [
                    N(m, 0.5, c)
                    for m, c in (
                        (52, "h"),
                        (48, None),
                        (55, "t"),
                        (50, None),
                        (47, "n"),
                        (52, None),
                    )
                ],
                seed=seed,
                vowel=vowel,
            )[0]
            h = E.sound(room(x, SR, wet, rt))
            T.check(
                "the last note in the echo and the new one do not make a third, much lower one",
                [round(n[2]) for n in h["notes"]] == [52, 48, 55, 50, 47, 52],
                h["notes"],
            )
        x = list(man[0])
        x = [0.0] * SR + x + [0.0] * SR
        for i in range(len(x)):
            x[i] += 0.004 * sum(
                a * math.sin(PI2 * 50 * k * i / SR + k)
                for k, a in ((1, 1), (2, 0.5), (3, 0.6), (5, 0.3))
            )
        h = E.sound(x)
        T.check(
            "mains hum in the pauses is no note",
            len(h["notes"]) == len(MAN) and all(abs(n[2] - 31.35) > 1 for n in h["notes"]),
            h["notes"],
        )
        ms, cs = (57, 59, 60, 64, 62, 57, 52, 50), ("h", None, "t", "s", None, "n", None, "s")
        E.judge("hardly any first partial", sing(scale(ms, cs), seed=11, kind="thin", vowel="e"))
        E.judge(
            "odd partials 16 dB weaker: no octave too high",
            sing(scale(ms, cs), seed=12, kind="even"),
            gross=1,
        )
        E.judge(
            "much breath, a rough voice",
            sing(
                scale(
                    (62, 64, 65, 69, 67, 62, 57, 55),
                    ("h", None, "t", "s", None, "h", None, "s"),
                    0.5,
                ),
                seed=13,
                breath=0.35,
                jitter=8,
            ),
            fine=9,
        )
        E.judge("60 dB quieter", again(man, [0.004 * v for v in man[0]]), scale=1, miss=3)
        E.tell()


def players(T):
    with lab() as r:
        E = Ear(r, T)
        E.judge(
            "a bass guitar from 41 Hz on",
            plucked(
                (28, 28, 40, 31, 33, 45, 35, 28, 38, 43, 29, 28, 41, 36, 33, 28),
                (0.3, 0.45, 0.25, 0.6),
            ),
            gross=1,
            miss=2,
            false=4,
        )
        E.judge(
            "a guitar",
            plucked(
                (64, 67, 69, 72, 71, 67, 64, 62, 60, 62, 64, 64, 52, 55, 57, 60),
                (0.3, 0.2, 0.25, 0.5),
            ),
            gross=1,
            false=4,
        )
        E.judge(
            "a flute",
            sing(
                [
                    N(m, d, c, vib=(0.25, 5))
                    for m, d, c in (
                        (72, 0.5, 0.1),
                        (74, 0.25, None),
                        (76, 0.25, None),
                        (77, 0.6, None),
                        (79, 0.3, 0.08),
                        (84, 0.8, None),
                        (88, 0.5, 0.08),
                        (90, 0.5, None),
                        (74, 0.7, 0.1),
                    )
                ],
                seed=17,
                kind="flute",
                breath=0.06,
                jitter=3,
            ),
        )
        E.judge(
            "a saxophone",
            sing(
                [
                    N(m, d, c, vib=(0.3, 5.2))
                    for m, d, c in (
                        (58, 0.5, 0.1),
                        (61, 0.2, None),
                        (63, 0.2, None),
                        (65, 0.8, None),
                        (65, 0.2, 0.08),
                        (68, 0.3, 0.08),
                        (70, 0.9, None),
                        (53, 0.4, 0.08),
                        (51, 0.4, None),
                        (46, 0.7, 0.1),
                    )
                ],
                seed=18,
                kind="sax",
                breath=0.05,
                portamento=0.02,
            ),
        )
        E.judge(
            "a synthesizer with quick leaps, 44.1 kHz",
            sing(
                [
                    N(m, 0.2, c)
                    for m, c in (
                        (36, 0.1),
                        (48, 0.08),
                        (43, 0.08),
                        (36, None),
                        (39, None),
                        (51, 0.08),
                        (48, None),
                        (46, None),
                        (60, 0.1),
                        (72, 0.08),
                        (84, 0.08),
                        (72, 0.08),
                    )
                ],
                44100,
                seed=15,
                kind="saw",
                jitter=0,
                breath=0,
                portamento=0.005,
            ),
            44100,
            gross=2,
            miss=4,
            fine=1,
        )
        E.judge(
            "a square wave, legato over two octaves",
            sing(
                [N(m, 0.3) for m in (33, 45, 40, 52, 57, 69, 64, 81)],
                seed=16,
                kind="square",
                jitter=0,
                breath=0,
                portamento=0.005,
            ),
            gross=2,
            miss=4,
            fine=1,
        )
        ms = (28.4, 33.41, 40.13, 47.77, 55.31, 61.62, 68.05, 74.49, 81.23, 88.87, 90.4)
        for kind in ("voice", "sine", "saw"):
            h = E.judge(
                f"to the cent: {kind}",
                sing(
                    [N(m, 0.4, 0.1) for m in ms], seed=20, kind=kind, jitter=0, breath=0, hiss=1e-5
                ),
                fine=1,
                miss=3,
                false=3,
            )
            T.check(
                f"{kind}: the pitch of each note within 2 cents",
                len(h["notes"]) == len(ms)
                and all(abs(n[2] - m) < 0.02 for n, m in zip(h["notes"], ms)),
                [round(100 * (n[2] - m), 2) for n, m in zip(h["notes"], ms)],
            )
        E.tell()


def none(E, name, x, poly=True):
    h = E.sound(x)
    E.T.check(
        f"{name}: " + ("several notes at once, so none is told" if poly else "no notes"),
        poly in (None, h["poly"]) and h["notes"] == [],
        (h["poly"], [tuple(round(v, 2) for v in n[:3]) for n in h["notes"][:6]]),
    )


def beat(R, n, s=0.15):
    K, S, H = kick(R), snare(R), hat(R)
    return (
        [(0.2 + i * s, H, 0.7) for i in range(n)]
        + [(0.2 + i * s, K, 1) for i in range(n) if i % 8 in (0, 3)]
        + [(0.2 + i * s, S, 0.9) for i in range(n) if i % 8 == 4]
    )


def several(T):
    R = random.Random(5)
    kept = {}

    def note(m, d, b):
        if (m, d, b) not in kept:
            kept[m, d, b] = string(hz(m), d, 1.2, b, R)
        return kept[m, d, b]

    def chords(ps, d=0.95, strum=0, bright=0.8, g=0.3):
        return [
            (0.2 + i * (d + 0.05) + k * strum, note(m, d, bright), g)
            for i, p in enumerate(ps)
            for k, m in enumerate(p)
        ]

    voice = lambda line, q, seed, v: sing(
        [
            N(m + q, 0.6, c, vib=(0.3, 5 + seed % 3 * 0.5))
            for m, c in zip(line, ("h", None, "s", None, "t", None))
        ],
        seed=seed,
        vowel=v,
    )[0]
    add = lambda *a: [sum(v) for v in zip(*a)]
    four = chords(((48, 52, 55, 60), (45, 48, 52, 57), (41, 45, 48, 53), (43, 47, 50, 55)))
    with lab() as r:
        E = Ear(r, T)
        none(E, "chords of four notes", mix(4.3, four))
        none(
            E, "triads", mix(4.3, chords(((60, 64, 67), (65, 69, 72), (57, 60, 64), (62, 65, 69))))
        )
        none(
            E,
            "fifths and octaves of a guitar",
            mix(4.3, chords(((40, 47, 52), (43, 50, 55), (45, 52, 57), (40, 47)), bright=0.9)),
        )
        none(
            E,
            "a strummed guitar",
            mix(
                4.3,
                chords(
                    (
                        (40, 47, 52, 56, 59, 64),
                        (45, 52, 57, 60, 64),
                        (43, 47, 50, 55, 59, 67),
                        (38, 45, 50, 54),
                    ),
                    strum=0.012,
                ),
            ),
        )
        line = (60, 62, 64, 65, 64, 60)
        one = voice(line, 0, 40, "a")
        none(E, "two voices in thirds", add(one, voice((64, 65, 67, 69, 67, 64), 0, 41, "o")))
        none(
            E,
            "a choir of three",
            add(
                one,
                voice((64, 65, 67, 69, 67, 64), 0, 43, "o"),
                voice((67, 69, 71, 72, 71, 67), 0, 44, "e"),
            ),
        )
        band = mix(
            4.3,
            beat(R, 26)
            + [
                (0.2 + i * 0.5, note(m, 0.5, 0.7), 0.5)
                for i, m in enumerate((28, 28, 31, 33, 35, 28, 33, 31))
            ]
            + four,
        )
        top = max(map(abs, one))
        none(E, "a band", band)
        none(E, "a band with a singer", add(band, [0.9 * v / top for v in one]))
        alone(E, add(band, [0.9 * v / top for v in one]), mix(4.3, four))


def alone(E, mixed, chord):
    """somebody says that this is one voice: E.job(source,from,to,true)"""
    T = E.T
    d = E.r.dir
    R = random.Random(3)
    notes = [
        N(
            56 + R.uniform(-2, 2),
            R.choice((0.12, 0.16, 0.2)),
            R.choice((None, "t", "s", "n")),
            drift=(R.uniform(-1, 2), R.uniform(-3, 0)),
            glide=0.08,
        )
        for _ in range(24)
    ]
    dry, truth, _ = sing(notes, seed=4, jitter=15, breath=0.2)
    wet = room(dry, SR, 0.8, 0.8)
    for n, x in (("dry", dry), ("wet", wet), ("band", mixed), ("chord", chord)):
        write(d + f"/alone-{n}.wav", [x])
    E.L(
        "function said(path,alone,step) local s=r.PCM_Source_CreateFromFile(path) local long,j=0,ear.job(s,nil,nil,alone) local known=j.done and 1 or 0 while not j.done do local a=os.clock() j:step(step or .05) long=math.max(long,os.clock()-a) end r.PCM_Source_Destroy(s) if j.fault then error(j.fault) end "
        'local o={} for i=1,j.track.n do o[i]=("%.17g %.17g %.17g"):format(j.track.p[i] or -1,j.track.c[i],j.track.e[i]) end for _,n in ipairs(j.notes) do o[#o+1]=("%.17g %.17g %.17g"):format(n.s0,n.s1,n.p) end '
        'return {j.poly,j.forced and true or false,#j.notes,table.concat(o,"|"),known,long,j} end return 1'
    )

    def say(n, *args):
        """for each of the arguments: poly, forced, how many notes, equal to the first one, known at once, blocks heard"""
        v = E.L(
            f'ear.forget() local o,first={{}} for _,x in ipairs{{{",".join(args)}}} do local v=said([[{d}/alone-{n}.wav]],x==1) first=first or v[4] local k=0 for _,m in pairs(ear.heard) do k=k+m.count end o[#o+1]=("%s %s %d %s %d %d"):format(v[1],v[2],v[3],v[4]==first,v[5],k) end return table.concat(o,"|")'
        )
        return [q.split() for q in v.split("|")]

    a, b, c = say("dry", "0", "1", "0")
    T.check(
        "a normal voice: with and without the word of the user the same track and notes, bit for bit",
        a[:3] == b[:3] == c[:3]
        and a[0] == "false"
        and a[1] == "false"
        and int(a[2]) > 10
        and b[3] == c[3] == "true",
        (a, b, c),
    )
    T.check("and it is known at once", b[4] == c[4] == "1", (b, c))
    v = E.L(
        f"ear.forget() local a=said([[{d}/alone-dry.wav]],true) ear.forget() local b=said([[{d}/alone-dry.wav]]) return tostring(a[4]==b[4] and not a[2] and b[5]==0)"
    )
    T.check("the same when each is heard anew", v == "true", v)
    a, b, c, e = say("wet", "0", "1", "0", "1")
    T.check("speech in a loud room is refused", a[:3] == ["true", "false", "0"], a)
    T.check(
        "until somebody says that it is one voice", b[:2] == ["false", "true"] and int(b[2]) > 8, b
    )
    T.check("both answers are told apart", c[:4] == a[:4] and e[:4] == b[:4], (a, b, c, e))
    T.check("the sound is heard only once for both", a[5] == b[5] == c[5] == e[5], (a, b, c, e))
    h = E.hear(d + "/alone-wet.wav", ",.05,nil,nil,true")
    m = [
        any(min(y, q[1]) - max(x, q[0]) > 0.3 * (y - x) and abs(q[2] - p) < 1 for q in h["notes"])
        for x, y, p in truth
    ]
    off = [abs(q[2] - p) for q in h["notes"] for x, y, p in truth if x < (q[0] + q[1]) / 2 < y]
    T.check(
        "most of what is said gets a note at its pitch", sum(m) > 0.6 * len(m), (sum(m), len(m))
    )
    T.check(
        "and hardly a note there is more than two semitones off",
        sum(v > 2 for v in off) <= 0.1 * len(off),
        off,
    )
    v = E.L(
        f"ear.forget() local a=said([[{d}/alone-wet.wav]],true,.0005) ear.forget() local b=said([[{d}/alone-wet.wav]],true,5) return tostring(a[4]==b[4])"
    )
    T.check("small steps and large ones hear the same with it", v == "true", v)
    for n in ("band", "chord"):
        v = E.L(
            f'ear.forget() local a=os.clock() local x=said([[{d}/alone-{n}.wav]],false,.008) local b=os.clock() local y=said([[{d}/alone-{n}.wav]],true,.008) return ("%s %s %s %.3f %.3f %.3f"):format(x[1],y[1],y[2],b-a,os.clock()-b,y[6])'
        ).split()
        T.check(
            f"{n}: somebody insists, and it comes to an end soon, in small steps",
            v[:3] == ["true", "false", "true"]
            and float(v[4]) < 0.25 * float(v[3]) + 0.05
            and float(v[5]) < 0.06,
            v,
        )


def drums(T):
    R = random.Random(5)
    ev = beat(R, 36)
    K, C = kick(R), crash(R)

    def tom(f):
        n = int(0.45 * SR)
        return [
            math.sin(PI2 * f * (i / SR + 0.012 * (1 - math.exp(-i / (0.03 * SR)))))
            * math.exp(-i / (0.12 * SR))
            + 0.2 * R.uniform(-1, 1) * math.exp(-i / (0.004 * SR))
            for i in range(n)
        ]

    with lab() as r:
        E = Ear(r, T)
        none(E, "drums", mix(6, ev), False)
        none(E, "a bass drum alone", mix(6, [(0.2 + i * 0.5, K, 1) for i in range(11)]), False)
        none(
            E,
            "drums and toms",
            mix(
                6,
                ev
                + [
                    (0.2 + i * 0.15, tom(95 if i % 4 else 150), 0.8)
                    for i in range(36)
                    if i % 16 > 11
                ],
            ),
            False,
        )
        none(
            E,
            "cymbals: a metal sound has many pitches at once, so it may be called several notes",
            mix(5, [(0.3, C, 1), (2.6, C, 1)]),
            None,
        )
        none(E, "hiss", mix(4, [], 0.1), False)
        l = 0
        o = []
        for i in range(4 * SR):
            l = 0.98 * l + R.gauss(0, 0.05)
            o.append(l)
        none(E, "wind", o, False)
        none(
            E,
            "whispering",
            [
                a * (0.5 - 0.5 * math.cos(PI2 * 3 * i / SR))
                for i, a in enumerate(mouth(mix(4, [], 0.1), "a", SR))
            ],
            False,
        )


def files_(T):
    song = [N(57, 0.4, "s"), N(60, 0.4), N(62, 0.4, "t"), N(55, 0.5, "h")]
    x, truth, curve = sing(song, seed=30)
    want = [t[2] for t in truth]
    zero = [0.0] * len(x)
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        base = E.hear(write(d + "/a.wav", [x]))
        T.check("mono", [round(n[2]) for n in base["notes"]] == want, base["notes"])

        def same(name, h, near=0.02, cents=0.03):
            T.check(
                name + ": the same notes as mono",
                isinstance(h, dict)
                and not h["poly"]
                and len(h["notes"]) == len(base["notes"])
                and all(
                    abs(a[0] - b[0]) < near
                    and abs(a[1] - b[1]) < near * 2
                    and abs(a[2] - b[2]) < cents
                    for a, b in zip(h["notes"], base["notes"])
                ),
                h if isinstance(h, str) else (h["poly"], h["notes"]),
            )

        h = E.hear(write(d + "/st.wav", [x, x]))
        same("stereo", h)
        T.check(
            "stereo is as loud as mono",
            max(abs(a - b) for a, b in zip(h["e"], base["e"]) if b > -60) < 0.3,
        )
        i = max(range(len(base["e"])), key=lambda i: base["e"][i])
        k = 0.8 / max(map(abs, x))
        p = sum((k * v) ** 2 for v in x[i * 240 - 480 : i * 240 + 480]) / 960
        T.check(
            "how loud it is, in dB",
            abs(base["e"][i] - 10 * math.log10(p)) < 1.5,
            (base["e"][i], 10 * math.log10(p)),
        )
        same("left only", E.hear(write(d + "/left.wav", [x, zero])))
        same("right only", E.hear(write(d + "/right.wav", [zero, x])))
        same(
            "sides that cancel each other out", E.hear(write(d + "/anti.wav", [x, [-v for v in x]]))
        )
        same("six channels, sound in the last", E.hear(write(d + "/six.wav", [zero] * 5 + [x])))
        # so many that REAPER cannot give all samples of a stretch at once
        for sr in (SR, 96000):
            sides = [sing(song, sr, seed=30)[0]] * 2
            pair = E.hear(wide(d + f"/pair{sr}.wav", sides, 2, sr))
            for channels in (64, 128):
                many = E.hear(wide(d + f"/{channels} at {sr}.wav", sides, channels, sr))
                T.check(
                    f"{channels} channels at {sr} Hz, sound in the last two: the same as in stereo",
                    many == pair and len(pair["notes"]) == len(want),
                    many["notes"],
                )
        v = E.L(BROKEN_OFF % (d + "/a.wav"))
        T.check(
            "an error while it listens is no file without notes",
            v == "false true Listening to the audio failed",
            v,
        )
        # another singer beside this one, each region plays one of them
        other = sing([N(48, 0.5), N(50, 0.6, "t"), N(45, 0.6)], seed=31)[0][: len(x)]
        other += zero[len(other) :]
        two = write(d + "/two.wav", [x, other])
        same("only the left side", E.hear(two, ",nil,nil,nil,nil,{1}"))
        v = E.hear(two, ",nil,nil,nil,nil,{2}")["notes"]
        T.check(
            "only the right side: the other singer", [round(n[2]) for n in v] == [48, 50, 45], v
        )
        four = write(d + "/four.wav", [other, zero, x, x])
        same("only the last two of four channels", E.hear(four, ",nil,nil,nil,nil,{3,4}"))
        v = E.hear(four, ",nil,nil,nil,nil,{}")
        T.check("only a channel that is not there: silence", v["notes"] == [] and not v["poly"], v)
        same("24 bit, 50 dB quieter", E.hear(write(d + "/24.wav", [x], bits=24, scale=0.0025)))
        same("beside zero", E.hear(write(d + "/dc.wav", [[v * 0.5 + 0.3 for v in x]], scale=1)))
        for sr in (16000, 22050, 44100, 96000, 192000):
            y = sing(song, sr, seed=30)[0]
            same(f"{sr} Hz", E.hear(write(d + f"/{sr}.wav", [y], sr=sr)), 0.03, 0.06)
        # broken samples
        k = 0.8 / max(map(abs, x))
        x = [k * v for v in x]
        nan, inf = float("nan"), float("inf")
        for name, v in (("no number", nan), ("infinite", inf), ("1e30", 1e30), ("-5000", -5000.0)):
            y = list(x)
            y[:200] = [v] * 200
            y[30000] = v
            y[int(1.75 * SR)] = v
            h = E.hear(floats(d + f"/f{name}.wav", [y]))
            same(f"samples that are {name}", h, 0.03, 0.05)
            T.check(
                f"{name}: loudness and pitch are numbers",
                isinstance(h, dict)
                and all(-250 < e < 60 for e in h["e"])
                and all(-1 <= p < 128 for p in h["p"]),
            )
        same("broken on one side", E.hear(floats(d + "/fs.wav", [x, y])), 0.03, 0.05)
        T.check(
            "nothing but broken samples: no notes, no error",
            E.hear(floats(d + "/none.wav", [[nan] * SR]))["notes"] == [],
        )
        h = E.hear(write(d + "/silent.wav", [[0] * SR], scale=1))
        T.check("digital silence", h["notes"] == [] and not h["poly"] and max(h["p"]) < 0)
        for n in (1, 2, 40, 480, 3000):
            h = E.hear(write(d + f"/tiny{n}.wav", [x[24000 : 24000 + n]]))
            T.check(
                f"{n} samples: no error, no notes or one",
                isinstance(h, str) or len(h["notes"]) <= 1,
                h,
            )
        T.check(
            "a file that is not there",
            E.hear(d + "/nothing.wav") == "The file is missing or offline",
        )
        open(d + "/broken.wav", "wb").write(b"RIFF1234WAVEfmt broken")
        T.check("a broken file has a fault", isinstance(E.hear(d + "/broken.wav"), str))
        v = E.L(
            "r.InsertTrackAtIndex(0,true) local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),0,2) return tostring(ear.job(r.GetMediaItemTake_Source(r.GetActiveTake(it))).fault)"
        )
        T.check("MIDI is not audio", v == "This is not audio", v)
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{d}/a.wav]]) ear.forget() local j=ear.job(s) j:step(0) r.PCM_Source_Destroy(s) local a=j:step(.01) return tostring(a).." "..tostring(j.fault).." "..#j.notes.." "..j.track.n.." "..tostring(ear.job(nil).fault)'
        )
        T.check(
            "a source that goes away while it is heard",
            v == "true The audio is not there any more 0 0 The audio is not there any more",
            v,
        )
        # a part of the file as a source of its own, forwards and backwards
        for name, start, length, mode in (
            ("a section", 0.7, 1.4, 0),
            ("all of it, reversed", 0, len(x) / SR, 2),
        ):
            v = E.L(
                f'local it=r.AddMediaItemToTrack(r.GetTrack(0,0)) r.SetItemStateChunk(it,[[{CHUNK % (length, length, start, mode, d + "/a.wav")}]],false) local j=hear(r.GetMediaItemTake_Source(r.GetActiveTake(it))) if j.fault then return j.fault end local o={{}} for i,n in ipairs(j.notes) do o[i]=("%.3f %.3f %.3f"):format(n.s0,n.s1,n.p) end return table.concat(o,"|")'
            )
            got = [tuple(map(float, q.split())) for q in v.split("|")] if v[:1].isdigit() else v
            w = [
                (max(0, n[0] - start), min(length, n[1] - start), n[2])
                if mode == 0
                else (length - n[1], length - n[0], n[2])
                for n in base["notes"][:: 1 if mode == 0 else -1]
            ]
            w = [q for q in w if q[1] - q[0] > 0.12]
            T.check(
                name,
                not isinstance(got, str)
                and all(
                    any(
                        abs((a[0] + a[1]) / 2 - (b[0] + b[1]) / 2) < 0.06
                        and abs(a[2] - b[2]) < 0.08
                        for b in got
                    )
                    for a in w
                )
                and len(got) <= len(w) + 1,
                (got, w),
            )


# A step does one piece after the other until its time is over, so with no time at all it does one. How
# long the pieces take is compared with a plain loop that runs in between: a busy computer, or a slow
# core of it, holds both up. A piece that was only held up once is quicker in another run.
# Gives the number of pieces, the longest in rounds of the loop, the whole work in 150 rounds (three
# million turns, as much as 40 ms on a fast computer), and whether the progress was right
PIECES = """
local source = r.PCM_Source_CreateFromFile([[%s]])
local values = {}
local function time_a_round()
  local start = os.clock()
  for i = 1, 20000 do
    local k = i %% 2000 + 1
    values[k] = (values[k] or 0) * .5 + i
  end
  return os.clock() - start
end
local WORK_BETWEEN_ROUNDS = .004
local pieces, quickest_round, least, is_fine = {}, math.huge, math.huge, true
for _ = 1, 3 do
  ear.forget()
  collectgarbage()
  local job = ear.job(source)
  local work, since_round, rounds, time_of_rounds, count, progress = 0, 0, 0, 0, 0, 0
  repeat
    local start = os.clock()
    local is_done = job:step(0)
    local time = os.clock() - start
    count = count + 1
    pieces[count] = math.min(pieces[count] or math.huge, time)
    work, since_round = work + time, since_round + time
    if since_round > WORK_BETWEEN_ROUNDS or is_done then
      local round = time_a_round()
      quickest_round = math.min(quickest_round, round)
      since_round, rounds, time_of_rounds = 0, rounds + 1, time_of_rounds + round
    end
    is_fine = is_fine and job.progress >= progress and job.progress <= 1
    progress = job.progress
  until is_done
  is_fine = is_fine and progress == 1
  least = math.min(least, work / (time_of_rounds / rounds) / 150)
end
return table.concat({ #pieces, math.max(table.unpack(pieces)) / quickest_round, least, tostring(is_fine) }, " ")
"""
# how often a step of 8 ms looks at a clock that goes on by 1 ms each time
LOOKS = """
local source = r.PCM_Source_CreateFromFile([[%s]])
ear.forget()
local job = ear.job(source)
local real_clock, now, most = r.time_precise, 0, 0
r.time_precise = function()
  now = now + .001
  return now
end
local is_fine, fault = pcall(function()
  repeat
    local start = now
    local is_done = job:step(.008)
    most = math.max(most, (now - start) * 1000)
  until is_done
end)
r.time_precise = real_clock
assert(is_fine, fault)
return math.floor(most + .5)
"""


def steps(T):
    a = sing(MAN, seed=2, vowel="o")[0]
    b = sing(WOMAN, seed=3, vowel="e")[0]
    one = a + b
    song = (one * 6)[: 60 * SR]
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        f = write(d + "/minute.wav", [song, [0.7 * v for v in song]])
        # five minutes, written as five times the same one, so that it costs no memory here
        import wave

        w = wave.open(f)
        raw = w.readframes(60 * SR)
        w.close()
        g = d + "/five.wav"
        with wave.open(g, "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            for _ in range(5):
                w.writeframesraw(raw)
        del raw
        pieces, longest, loops, is_fine = E.L(PIECES % f).split()
        print(
            f"  a minute of stereo: {pieces} pieces, {float(loops):.1f} loops, the longest piece {float(longest):.1f} rounds"
        )
        T.check("progress only grows, to 1", is_fine == "true")
        T.check("a minute is heard in the time of 25 loops", float(loops) < 25, loops)
        # the plain loop needs 0.26 ms for a round on a fast computer
        T.check("no piece takes as long as 10 rounds", float(longest) < 10, longest)
        looks = float(E.L(LOOKS % f))
        T.check("a step of 8 ms ends with the piece at whose end 8 ms are over", looks <= 10, looks)
        x = E.hear(f, ",.0005")
        E.L("ear.forget()")
        y = E.hear(f, ",5")
        T.check(
            "small steps and large ones hear the same",
            x == y and len(x["notes"]) > 60,
            (len(x["notes"]), len(y["notes"])),
        )
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{f}]]) local j=ear.job(s) return tostring(j.done).." "..#j.notes'
        )
        T.check(
            "the second time it is known at once, also for another source of the same file",
            v == f"true {len(x['notes'])}",
            v,
        )
        E.L("ear.forget()")
        h = E.hear(g, ",.05,130,142")
        v = E.L(
            "local n=0 for _,m in pairs(ear.heard) do for _ in pairs(m.blocks) do n=n+1 end end return n"
        )
        T.check("for twelve seconds of five minutes only a few blocks are heard", float(v) <= 5, v)
        T.check(
            "the track of a part covers it",
            h["t0"] <= 129 and h["t0"] + len(h["p"]) * h["dt"] >= 143,
            (h["t0"], len(h["p"])),
        )
        T.check(
            "and its notes touch it",
            len(h["notes"]) > 10 and all(n[1] > 130 and n[0] < 142 for n in h["notes"]),
        )
        w = E.hear(g)
        i0 = round(h["t0"] / h["dt"])
        T.check(
            "a part has the same pitch as the whole there",
            w["p"][i0 + 100 : i0 + len(h["p"]) - 100] == h["p"][100:-100],
        )
        k = [n[:3] for n in w["notes"] if n[1] > 131 and n[0] < 141]
        T.check(
            "and the same notes",
            k == [n[:3] for n in h["notes"] if n[1] > 131 and n[0] < 141],
            (k[:3], h["notes"][:3]),
        )
        T.check(
            "five times the same minute gives five times the same notes, but for the seams",
            abs(len(w["notes"]) - 5 * len(x["notes"])) <= 5,
            (len(w["notes"]), len(x["notes"])),
        )
        q = [a[24000:33000], b[24000:33000]]
        for i in range(64):
            write(d + f"/m{i}.wav", [q[i % 2]])
        v = E.L(
            f"for i=0,63 do local s=r.PCM_Source_CreateFromFile(([[{d}/m%d.wav]]):format(i)) hear(s) r.PCM_Source_Destroy(s) end local n=0 for _ in pairs(ear.heard) do n=n+1 end return n"
        )
        T.check("it remembers sixty sounds, not more", float(v) == 60, v)
        v = E.L(
            f"local s=r.PCM_Source_CreateFromFile([[{d}/m1.wav]]) local j=hear(s) if #j.notes>0 then j.notes[1].p=1 end return tostring(#j.notes==0 or hear(s).notes[1].p~=1)"
        )
        T.check("who changes his notes does not change those of the next one", v == "true", v)
        # a file that is rendered again. REAPER reads it anew when it was offline
        g = write(d + "/again.wav", [sing([N(57, 0.6)], seed=30)[0]])
        E.L(
            f"r.InsertTrackAtIndex(0,true) local k=r.AddTakeToMediaItem(r.AddMediaItemToTrack(r.GetTrack(0,0))) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{g}]])) return 1"
        )
        take = "local j=hear(r.GetMediaItemTake_Source(r.GetActiveTake(r.GetMediaItem(0,0)))) return j.fault or #j.notes..' '..math.floor(j.notes[1].p+.5)"
        first = E.L(take)
        E.L("r.Main_OnCommand(40100,0) return 1")
        off = E.L(take)
        write(g, [sing([N(64, 0.6)], seed=30)[0]])
        E.L("r.Main_OnCommand(40101,0) return 1")
        again = E.L(take)
        T.check(
            "a file written again with the same length is heard again",
            (first, again) == ("1 57", "1 64"),
            (first, again),
        )
        T.check(
            "offline: a fault, no notes",
            off in ("The file is missing or offline", "The file cannot be read"),
            off,
        )


def main():
    T = Report("pitch ear " + PART)
    dict(
        voices=voices,
        notes=notes,
        hard=hard,
        players=players,
        several=several,
        drums=drums,
        files=files_,
        steps=steps,
    )[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
