#!/usr/bin/env python3
"""The ear of the Flex panel (scripts/reapertino_flex_ear.lua). The sound is made here, so every hit has a known time.
python3 tests/test_flex_ear.py drums     sixteenths in a mix, ghost notes, flams, long cymbals, a quiet room, hits right at the edges
python3 tests/test_flex_ear.py tones     bass, plucked and strummed strings, piano, bowed and sung notes with vibrato, tremolo
python3 tests/test_flex_ear.py files     sample rates, channels, formats, levels, tiny, silent and missing files
python3 tests/test_flex_ear.py sections  parts of a file and reversed ones, compared with what the region plays
python3 tests/test_flex_ear.py steps     small steps, speed, an hour, only a part of a file, the memory
python3 tests/test_flex_ear.py wave      the waveform against the samples at every zoom, without peaks, over the ends
python3 tests/test_flex_ear.py rules     sense and merging, worked out by hand"""

import array, math, os, random, re, struct, sys, wave

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from rendering import render_file

PART = (sys.argv[1:] + ["drums"])[0]
SR = 48000
PI2 = 2 * math.pi


# sounds: lists of numbers around 1
# ---------------------------------------------------------------------------------------
def env(i, d):
    return math.exp(-i / (d * SR))


def noise(R, n, d, sharp=0):
    """decaying noise. sharp: how often the difference is taken (more treble)"""
    x = [R.uniform(-1, 1) for _ in range(n + sharp)]
    for _ in range(sharp):
        x = [(b - a) * 0.6 for a, b in zip(x, x[1:])]
    return [v * env(i, d) for i, v in enumerate(x[:n])]


def kick(R):
    p = 0
    o = []
    for i in range(int(0.3 * SR)):
        p += PI2 * (48 + 110 * env(i, 0.018)) / SR
        o.append(math.sin(p) * env(i, 0.09) + 0.25 * R.uniform(-1, 1) * env(i, 0.002))
    return o


def snare(R):
    return [
        0.6 * a + 0.5 * math.sin(PI2 * 190 * i / SR) * env(i, 0.05)
        for i, a in enumerate(noise(R, int(0.3 * SR), 0.035))
    ]


def hat(R):
    return [0.4 * v for v in noise(R, int(0.12 * SR), 0.02, 2)]


def crash(R):
    f = [R.uniform(400, 9000) for _ in range(14)]
    x = noise(R, int(2.5 * SR), 0.7, 1)
    return [
        0.35 * v + 0.02 * sum(math.sin(PI2 * q * i / SR) for q in f) * env(i, 0.9)
        for i, v in enumerate(x)
    ]


def string(f, sec=0.8, d=0.35, bright=1.0, pick=None):
    """plucked: partials that die the sooner the higher they are"""
    n = int(sec * SR)
    o = [0.0] * n
    for k in range(1, 13):
        if f * k > SR * 0.45:
            break
        w = PI2 * f * k * (1 + 0.0002 * k * k) / SR
        a = bright ** (k - 1) / k
        q = math.exp(-(0.6 + 0.4 * k) / (d * SR))
        s, c, ds, dc = 0.0, a, math.sin(w), math.cos(w)
        for i in range(n):
            o[i] += s
            s, c = (s * dc + c * ds) * q, (c * dc - s * ds) * q
    if pick:
        for i in range(int(0.004 * SR)):
            o[i] += pick.uniform(-0.3, 0.3) * env(i, 0.0008)
    return o


def bowed(f, sec, rise=0.03, vibrato=0.006, trem=0):
    """a tone that swells up in `rise` seconds, with vibrato (part of the pitch) and tremolo (part of the loudness)"""
    n = int(sec * SR)
    o = []
    p = 0
    fall = int(0.05 * SR)
    for i in range(n):
        t = i / SR
        p += PI2 * f * (1 + vibrato * math.sin(PI2 * 5.6 * t)) / SR
        g = (
            min(1, t / rise)
            * min(1, (n - i) / fall)
            * (1 - trem * (0.5 + 0.5 * math.sin(PI2 * 6.3 * t)))
        )
        o.append(
            g
            * 0.3
            * (
                math.sin(p)
                + 0.6 * math.sin(2 * p)
                + 0.45 * math.sin(3 * p)
                + 0.3 * math.sin(4 * p)
                + 0.2 * math.sin(5 * p)
                + 0.15 * math.sin(7 * p)
            )
        )
    return o


def mix(sec, ev, hiss=1e-4, seed=1, sr=SR):
    """ev: (time, sound, loudness). Each sound fades out in its last 25 ms, else its end would be one more click"""
    R = random.Random(seed)
    n = int(sec * sr)
    o = [R.gauss(0, hiss) if hiss else 0.0 for _ in range(n)]
    for t, x, g in ev:
        a = round(t * sr)
        for i in range(min(len(x), n - a)):
            o[a + i] += g * x[i] * min(1, (len(x) - i) / (0.025 * sr))
    return o


def write(path, chans, sr=SR, bits=16, scale=None):
    """chans: one list for each channel"""
    top = max((abs(v) for c in chans for v in c), default=0) or 1
    k = scale if scale is not None else 0.8 / top
    with wave.open(path, "wb") as w:
        w.setnchannels(len(chans))
        w.setsampwidth(bits // 8)
        w.setframerate(sr)
        m = 2 ** (bits - 1) - 1
        v = [max(-m, min(m, round(m * k * x))) for f in zip(*chans) for x in f]
        w.writeframes(
            array.array("h", v).tobytes()
            if bits == 16
            else b"".join(x.to_bytes(3, "little", signed=True) for x in v)
            if bits == 24
            else bytes(x + 128 for x in v)
        )
    return path


def wide(path, sides, channels, sr=SR):
    """a file with very many channels: the two sides are its last two, the others are silent"""
    top = 0.8 / max(abs(v) for side in sides for v in side)
    frames = array.array("h", bytes(2 * channels * len(sides[0])))
    for i, side in enumerate(sides):
        frames[channels - 2 + i :: channels] = array.array(
            "h", [round(32767 * top * v) for v in side]
        )
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(frames.tobytes())
    return path


# the listening comes to an error that nobody has thought of
BROKEN_OFF = """local s=r.PCM_Source_CreateFromFile([[%s]]) ear.forget() local j=ear.job(s) local peaks=r.PCM_Source_GetPeaks
    r.PCM_Source_GetPeaks=function() error("REAPER is tired") end local ok repeat ok=pcall(j.step,j,.05) until not ok or j.done
    r.PCM_Source_GetPeaks=peaks r.PCM_Source_Destroy(s) return tostring(ok).." "..tostring(j:step(.05)).." "..tostring(j.fault)"""


def floats(path, chans):
    v = [x for f in zip(*chans) for x in f]
    c = len(chans)
    d = array.array("f", v).tobytes()
    with open(path, "wb") as w:
        w.write(
            b"RIFF"
            + struct.pack("<I", 36 + len(d))
            + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 3, c, SR, SR * c * 4, c * 4, 32)
            + b"data"
            + struct.pack("<I", len(d))
            + d
        )
    return path


# asking the ear
# ------------------------------------------------------------------------------------------------------------
class Ear:
    def __init__(s, r, T):
        s.r = r
        s.T = T
        r.lua(
            "ear=dofile([["
            + ROOT
            + "/scripts/reapertino_flex_ear.lua]]) function hear(src,step,from,to,picked) local j=ear.job(src,from,to,picked) local n=0 while not j:step(step or .05) do n=n+1 end return j,n end "
            'function text(l) local o={} for i,h in ipairs(l) do o[i]=("%.6f:%.5f"):format(h.s,h.v) end return table.concat(o," ") end return 1'
        )

    def L(s, c):
        return s.r.lua("local r=reaper " + c, 120)

    def hits(s, path, args=""):
        """all candidates of a file, and the ones that count at some senses: {sense: [(time, strength)]}"""
        t = s.L(
            f'local src=r.PCM_Source_CreateFromFile([[{path}]]) local j=hear(src{args}) if j.fault then return "!"..j.fault end local o={{}} for i,q in ipairs{{100,85,70,50,30,10}} do o[i]=text(ear.pick(j.hits,q)) end o[#o+1]=text(j.hits) r.PCM_Source_Destroy(src) return table.concat(o,"|")'
        )
        if t[0:1] == "!":
            return t[1:]
        o = dict(
            zip(
                (100, 85, 70, 50, 30, 10, "all"),
                [[tuple(map(float, h.split(":"))) for h in q.split()] for q in t.split("|")],
            )
        )
        a = [h[0] for h in o["all"]]
        s.T.check(
            "in order, none closer than 12 ms to the next, strengths from 0 to 1: "
            + os.path.basename(path),
            all(q - p >= 0.01199 for p, q in zip(a, a[1:]))
            and all(0 < h[1] <= 1 for h in o["all"]),
            min((q - p for p, q in zip(a, a[1:])), default=1),
        )
        return o


def compare(got, want, near=0.03):
    """missed, false, and the errors in ms of the ones that were found"""
    left = list(got)
    miss = []
    err = []
    for t in want:
        c = [h for h in left if abs(h - t) < near]
        if c:
            h = min(c, key=lambda h: abs(h - t))
            left.remove(h)
            err.append((h - t) * 1000)
        else:
            miss.append(round(t, 3))
    return miss, [round(h, 3) for h in left], err


def exact(T, what, h, want, tol=3, false=0, missed=0):
    m, f, e = compare([x[0] for x in h], want)
    bad = [
        (round(x, 1), round(t, 3))
        for t, x in zip([t for t in want if round(t, 3) not in m], e)
        if abs(x) > tol
    ]
    T.check(
        f"{what}: {len(want)} hits, none else, each within {tol} ms",
        len(m) <= missed and len(f) <= false and not bad,
        f"missed {m[:8]}, not there {f[:8]}, off by ms {bad[:8]}",
    )


def drums(T):
    R = random.Random(4)
    K, S, H, C = kick(R), snare(R), hat(R), crash(R)
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        # kick, snare and hi-hat in one mix, sixteenths at 160, played a little early and late
        s = 60 / 160 / 4
        ev = []
        want = []
        for i in range(96):
            t = 0.4 + i * s + R.uniform(-0.006, 0.006)
            want.append(t)
            ev.append((t, H, 0.8 if i % 4 else 1.2))
            if i % 16 in (0, 6, 10):
                ev.append((t + 0.001, K, 1))
            if i % 8 == 4:
                ev.append((t + 0.001, S, 0.9))
        h = E.hits(write(d + "/mix.wav", [mix(10, ev)] * 2))
        exact(
            T,
            "sixteenths at 160 in a mix (3 of the hi-hats may drown in the snare)",
            h[50],
            want,
            2,
            missed=3,
        )
        v = {round(x[0], 3): x[1] for x in h["all"]}
        at = lambda t: max((b for a, b in v.items() if abs(a - t) < 0.01), default=0)
        T.check(
            "a beat with kick or snare is stronger than the hi-hat alone",
            min(at(want[i]) for i in range(0, 96, 4)) > max(at(want[i]) for i in range(1, 96, 4)),
            (min(at(want[i]) for i in range(0, 96, 4)), max(at(want[i]) for i in range(1, 96, 4))),
        )
        # ghost notes
        loud = [0.5 + i * 0.5 for i in range(20)]
        soft = [t + (0.42 if i % 2 else 0.34) for i, t in enumerate(loud)]
        x = mix(11, [(t, S, 1) for t in loud] + [(t, S, 0.018) for t in soft], 3e-4)
        h = E.hits(write(d + "/ghosts.wav", [x]))
        exact(T, "snare with ghost notes 35 dB below, sense 10: only the loud ones", h[10], loud)
        exact(
            T,
            "sense 100: the ghost notes too",
            [q for q in h[100] if min(abs(q[0] - t) for t in loud + soft) < 0.02],
            sorted(loud + soft),
            4,
        )
        T.check(
            "and they are weaker than every loud one",
            max([b for a, b in h["all"] if min(abs(a - t) for t in soft) < 0.01] or [9])
            < min(b for a, b in h["all"] if min(abs(a - t) for t in loud) < 0.01),
        )
        # flams
        t0 = [0.5 + i * 0.6 for i in range(16)]
        want = sorted(t0 + [t + 0.025 for t in t0])
        h = E.hits(
            write(
                d + "/flams.wav",
                [mix(11, [(t, S, 0.45) for t in t0] + [(t + 0.025, S, 1) for t in t0])],
            )
        )
        exact(T, "flams of 25 ms are two hits", h[50], want, 2)
        # a hi-hat just before the snare or the kick: the loud one gives the place
        t0 = [0.5 + i * 0.5 for i in range(16)]
        gap = [0.005 + 0.0008 * i for i in range(16)]
        h = E.hits(
            write(
                d + "/before.wav",
                [mix(9, [(t - g, H, 0.12) for t, g in zip(t0, gap)] + [(t, S, 1) for t in t0])],
            )
        )
        exact(T, "a soft hi-hat 5 to 17 ms before the snare: one hit, at the snare", h[50], t0, 2)
        # long cymbals
        want = [0.5 + i * 2.4 for i in range(5)]
        h = E.hits(write(d + "/crash.wav", [mix(13, [(t, C, 1) for t in want])]))
        exact(T, "a cymbal that rings for two seconds is one hit", h[50], want, 2)
        exact(T, "also at sense 70", h[70], want, 2)
        ev = [(t, C, 0.7) for t in want]
        w = set(want)
        for i in range(44):
            t = 0.5 + i * 0.27
            q = min(want, key=lambda z: abs(z - t))
            t = q if abs(q - t) < 0.06 else t
            w.add(t)
            ev.append((t, K if i % 2 else S, 0.9))
        h = E.hits(write(d + "/bus.wav", [mix(13, ev)] * 2))
        exact(T, "kick and snare under ringing cymbals", h[50], sorted(w), 3)
        # a room, a hum
        h = E.hits(write(d + "/room.wav", [mix(12, [(t, K, 1) for t in (2, 6, 10)], 1.5e-3)]))
        exact(T, "three kicks in the noise of a room", h[50], [2, 6, 10], 3)
        T.check("at sense 85 at most one hit a second is noise", len(h[85]) <= 3 + 12, len(h[85]))
        hum = [
            0.02 * math.sin(PI2 * 50 * i / SR) + 0.01 * math.sin(PI2 * 150 * i / SR)
            for i in range(12 * SR)
        ]
        h = E.hits(
            write(
                d + "/hum.wav",
                [[a + b for a, b in zip(mix(12, [(t, H, 1) for t in (2, 6, 10)]), hum)]],
            )
        )
        exact(
            T,
            "hi-hats over the hum of the mains, its own beginning aside",
            [q for q in h[70] if q[0] > 0.05],
            [2, 6, 10],
            2,
        )
        # edges of a file
        h = E.hits(write(d + "/cut.wav", [mix(1, [(0, S, 1), (0.5, S, 1)])]))
        exact(T, "a file cut right at the hit begins with one", h[50], [0, 0.5], 1)
        h = E.hits(write(d + "/late.wav", [mix(1.02, [(0.4, S, 1), (1, S, 1)])]))
        exact(T, "a hit 20 ms before the end, no hit where the file stops", h[50], [0.4, 1], 2)
        h = E.hits(write(d + "/noisy.wav", [mix(3, [(1, S, 1)], 4e-3)]))
        exact(T, "noise at the beginning is no hit", h[50], [1], 2)


def tones(T):
    R = random.Random(9)
    N = lambda m: 440 * 2 ** ((m - 69) / 12)
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        want = [0.4 + i * 0.27 + R.uniform(-0.01, 0.01) for i in range(34)]
        ev = [(t, string(N(R.choice((28, 31, 33, 35, 38, 40))), 0.3, 0.5, 0.8, R), 1) for t in want]
        h = E.hits(write(d + "/bass.wav", [mix(10, ev)]))
        exact(T, "a bass, low E is 41 Hz", h[50], want, 3)

        # A string that still rings is struck again: it begins with a low push, the treble comes
        # only with its second wave, 20 to 24 ms later, and dies soon
        def push(f, sec):
            o = [0.0] * int(sec * SR)
            n = int(0.009 * SR)
            for k in range(int(sec * f)):
                a = int(k / f * SR)
                low = math.exp(-k / 7)
                high = 0.1 * math.exp(-k / 4) if k else 0.002
                for i in range(min(n, len(o) - a)):
                    o[a + i] += low * math.sin(math.pi * i / n) ** 2 + high * R.uniform(
                        -1, 1
                    ) * min(1, i / 50) * env(i, 0.003)
            return o

        want = [0.4 + i * 0.375 + R.uniform(-0.01, 0.01) for i in range(24)]
        h = E.hits(
            write(
                d + "/push.wav",
                [
                    mix(
                        10,
                        [(t, push(41.2 if i % 3 else 49, 0.385), 1) for i, t in enumerate(want)],
                        hiss=0.003,
                    )
                ],
            )
        )
        exact(
            T,
            "a bass whose notes begin with a low push: one hit each, at the push, not at the next wave",
            h[50],
            want,
            4,
        )
        # short notes with gaps, and the finger is heard on the string 9 ms before each
        ev = [(t - 0.009, noise(R, int(0.008 * SR), 0.02, 1), 0.02) for t in want] + [
            (t, string(41.2 if i % 2 else 55, 0.31, 0.5, 0.8, R), 1) for i, t in enumerate(want)
        ]
        h = E.hits(write(d + "/finger.wav", [mix(10, ev)]))
        exact(T, "the noise of the finger 9 ms before the string does not count", h[50], want, 3)
        want = [0.4 + i * 2.2 for i in range(4)]
        h = E.hits(
            write(
                d + "/low.wav",
                [
                    mix(
                        10,
                        [
                            (t, string(N(28 + i * 2), 2.1, 1.6, 0.9, R), 1)
                            for i, t in enumerate(want)
                        ],
                    )
                ],
            )
        )
        exact(T, "long low notes: their waves are no hits", h[50], want, 3)
        exact(T, "also at sense 70", h[70], want, 3)
        want = [0.4 + i * 0.16 + R.uniform(-0.008, 0.008) for i in range(56)]
        ev = [
            (t, string(N(R.choice((52, 55, 57, 59, 62, 64, 67))), 1.0, 0.4, 0.75, R), 0.7)
            for t in want
        ]
        h = E.hits(write(d + "/pick.wav", [mix(10.5, ev)]))
        exact(T, "picked guitar, the notes ring into each other", h[50], want, 8)
        exact(
            T,
            "and all but one start",
            [q for q in h[50] if min(abs(q[0] - t) for t in want) <= 0.003],
            want,
            3,
            missed=1,
        )
        want = [0.4 + i * 0.5 for i in range(18)]
        ev = [
            (t + k * 0.003, string(N(m), 0.49, 0.4, 0.75, R), 0.4)
            for t in want
            for k, m in enumerate((40, 47, 52, 56, 59, 64))
        ]
        h = E.hits(write(d + "/strum.wav", [mix(10, ev)]))
        exact(T, "a strummed chord is one hit, at its first string", h[50], want, 3)
        want = [0.4 + i * 0.4 for i in range(22)]
        ev = [
            (t, string(N(m), 1.4, 0.5, 0.55), 0.4)
            for i, t in enumerate(want)
            for m in ((45, 60, 64), (41, 57, 60), (43, 59, 62))[i % 3]
        ]
        h = E.hits(write(d + "/piano.wav", [mix(10.5, ev)] * 2))
        exact(T, "chords with the pedal down", h[50], want, 3)
        notes = (57, 60, 64, 62, 65, 60)
        want = [0.4 + i * 1.5 for i in range(6)]
        x = mix(
            10, [(t, bowed(N(m), 1.45, 0.03, 0.008, 0.1), 1) for t, m in zip(want, notes)], 3e-4
        )
        h = E.hits(write(d + "/bowed.wav", [x]))
        exact(T, "bowed notes with vibrato, one hit each", h[50], want, 15)
        T.check("a sense of 70 adds no more than two a second", len(h[70]) <= 6 + 20, len(h[70]))
        x = mix(
            10, [(t, bowed(N(m), 1.45, 0.02, 0.012, 0.55), 1) for t, m in zip(want, notes)], 3e-4
        )
        h = E.hits(write(d + "/tremolo.wav", [x]))
        exact(T, "tremolo of 5 dB and a strong vibrato make no hits", h[50], want, 15)


def files_(T):
    R = random.Random(5)
    S = snare(R)
    K = kick(R)
    want = [0.5, 0.9, 1.37, 1.8, 2.4]
    x = mix(3, [(t, S if i % 2 else K, 1) for i, t in enumerate(want)])
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        zero = [0.0] * len(x)
        base = E.hits(write(d + "/a.wav", [x]))
        exact(T, "mono", base[50], want, 2)
        same = lambda n, h, tol=0.0006, dv=0.03: T.check(
            f"{n}: the same hits as mono",
            isinstance(h, dict)
            and len(h[50]) == len(want)
            and all(
                abs(a[0] - b[0]) < tol and abs(a[1] - b[1]) < dv for a, b in zip(h[50], base[50])
            ),
            h if isinstance(h, str) else h[50],
        )
        same("stereo", E.hits(write(d + "/st.wav", [x, x])))
        same("24 bit", E.hits(write(d + "/24.wav", [x], bits=24)))
        same("left only", E.hits(write(d + "/left.wav", [x, zero])), dv=0.12)
        same("right only", E.hits(write(d + "/right.wav", [zero, x])), dv=0.12)
        same(
            "two sides that cancel each other out",
            E.hits(write(d + "/anti.wav", [x, [-v for v in x]])),
        )
        same(
            "six channels, sound in the last",
            E.hits(write(d + "/six.wav", [zero] * 5 + [x])),
            dv=0.12,
        )
        same(
            "thirteen channels",
            E.hits(write(d + "/many.wav", [[v * (k + 1) / 13 for v in x] for k in range(13)])),
            dv=0.12,
        )
        # so many that REAPER cannot give all samples of a stretch at once
        sides = [x, mix(3, [(t, S, 0.5) for t in (0.2, 1.1, 2.0)])]
        for sr in (SR, 96000):
            pair = wide(d + f"/pair{sr}.wav", sides, 2, sr)
            for channels in (32, 64, 128):
                many = wide(d + f"/{channels} at {sr}.wav", sides, channels, sr)
                T.check(
                    f"{channels} channels at {sr} Hz, sound in the last two: the same as in stereo",
                    E.hits(many) == E.hits(pair),
                    E.hits(many),
                )
        T.check(
            "only the last one of 128 channels",
            E.hits(many, ",nil,nil,nil,{128}") == E.hits(pair, ",nil,nil,nil,{2}"),
        )
        pictures = [
            waves(E, file, [(0.4, 0.4 + 3800 * 5.5 / 96000)], 3800)[0] for file in (many, pair)
        ]
        apart = [
            abs(a - b)
            for side in ("hi", "lo")
            for a, b in zip(pictures[0][side], pictures[1][side])
        ]
        # only the line from the last sample of a column to the first one of the next may be missing
        T.check(
            "a wide window over 128 channels: the waveform as in stereo",
            0.5 < max(pictures[0]["hi"]) == max(pictures[1]["hi"])
            and sum(v > 0.02 for v in apart) < 0.1 * len(apart),
            sorted(apart)[::-760],
        )
        v = E.L(BROKEN_OFF % (d + "/a.wav"))
        T.check(
            "an error while it listens is no file without hits",
            v == "false true Listening to the audio failed",
            v,
        )
        # microphones of several drums in one file, a region plays one or two of them
        other = mix(3, [(t, S, 0.5) for t in (0.2, 1.1, 2.0)])
        four = write(d + "/four.wav", [other, x, zero, x], scale=1)
        same("only the second of four channels", E.hits(four, ",nil,nil,nil,{2}"))
        same("only the last two of four", E.hits(four, ",nil,nil,nil,{3,4}"), dv=0.12)
        exact(
            T,
            "only the first of four",
            E.hits(four, ",nil,nil,nil,{1}")[50],
            [0.2, 1.1, 2.0],
        )
        T.check(
            "only a channel that is silent, or one that is not there: no hits",
            E.hits(four, ",nil,nil,nil,{3}")["all"] == []
            and E.hits(four, ",nil,nil,nil,{}")["all"] == [],
        )
        # from far away and close up; "all" is what the ear drew before
        for a, b in ((0, 3), (0.5, 0.52)):
            v = E.L(
                f"local function top(p) local s=r.PCM_Source_CreateFromFile([[{four}]]) local h,l,done repeat h,l,done=ear.wave(s,{a},{b},400,p) until done local m=0 for i=1,#h do m=math.max(m,h[i],-l[i]) end r.PCM_Source_Destroy(s) return m end return top({{1}})..' '..top({{2}})..' '..top({{3}})..' '..top({{}})..' '..top()"
            )
            m = [float(q) for q in v.split()]
            first = max(abs(q) for q in other[int(a * SR) : int(b * SR)])
            second = min(1, max(abs(q) for q in x[int(a * SR) : int(b * SR)]))
            T.check(
                f"{a} to {b} s: the waveform of the channels that are played",
                all(
                    abs(p - q) < 0.02 for p, q in zip(m, (first, second, 0, 0, max(first, second)))
                ),
                (m, first, second),
            )
        same("50 dB quieter", E.hits(write(d + "/quiet.wav", [x], bits=24, scale=0.0025)), dv=0.05)
        same(
            "beside zero",
            E.hits(write(d + "/dc.wav", [[v * 0.5 + 0.3 for v in x]], scale=1)),
            dv=0.05,
        )
        c = E.hits(write(d + "/clip.wav", [x], scale=6))
        exact(T, "clipped by 15 dB", c[50], want, 2.5)
        for sr in (8000, 22050, 44100, 96000, 192000):
            k = SR / sr
            if sr < SR:
                y = [
                    sum(x[int(i * k) : int(i * k) + max(1, int(k))]) / max(1, int(k))
                    for i in range(int(len(x) / k))
                ]
            else:
                y = [
                    x[min(len(x) - 1, int(i * k))] * (1 - i * k % 1)
                    + x[min(len(x) - 1, int(i * k) + 1)] * (i * k % 1)
                    for i in range(int(len(x) / k))
                ]
            h = E.hits(write(d + f"/{sr}.wav", [y], sr=sr))
            exact(T, f"{sr} Hz", h[50], want, 2.5)
        T.check(
            "digital silence has no hits",
            E.hits(write(d + "/silent.wav", [[0] * SR * 2], scale=1))["all"] == [],
        )
        h = E.hits(write(d + "/noise.wav", [mix(10, [], 0.05)]))
        T.check(
            "steady noise: nothing but perhaps its beginning",
            len([q for q in h[50] if q[0] > 0.05]) <= 1,
            h[50],
        )
        h = E.hits(write(d + "/tiny.wav", [S[:480]]))
        T.check(
            "10 ms of sound: one hit at its beginning",
            len(h["all"]) == 1 and h["all"][0][0] == 0,
            h["all"],
        )
        for n in (1, 2, 40):
            h = E.hits(write(d + f"/tiny{n}.wav", [S[:n]]))
            T.check(
                f"{n} samples: no error",
                isinstance(h, (dict, str)) and (isinstance(h, str) or len(h["all"]) <= 1),
                h,
            )
        # floating point files with broken samples: at the beginning, one alone between two hits,
        # many of them, one inside a hit
        k = 0.8 / max(map(abs, x))
        x = [k * v for v in x]
        clean = E.hits(floats(d + "/f.wav", [x]))
        T.check(
            "floating point: the same hits as 16 bit",
            len(clean[50]) == len(base[50])
            and all(abs(a[0] - b[0]) < 0.0006 for a, b in zip(clean[50], base[50])),
            clean[50],
        )

        def broken(v):
            y = list(x)
            y[:200] = [v] * 200
            y[57000] = v
            y[102000:102300] = [v] * 300
            y[int(1.8 * SR) + 900] = v
            return y

        nan, inf = float("nan"), float("inf")
        far = lambda h: [
            q
            for q in h
            if q[0] > 0.05 and abs(q[0] - 57000 / SR) > 0.05 and abs(q[0] - 102150 / SR) > 0.05
        ]
        for name, v in (
            ("no number", nan),
            ("infinite", inf),
            ("minus infinite", -inf),
            ("1e30", 1e30),
            ("-1e20", -1e20),
            ("5000", 5000.0),
        ):
            y = broken(v)
            for how, chans in (
                ("mono", [y]),
                ("right side", [x, y]),
                ("sixth channel", [zero] * 4 + [x, y]),
            ):
                if how != "mono" and v not in (1e30,) and v == v:
                    continue
                n = f"{how}, samples that are {name}"
                ref = (
                    clean
                    if how == "mono"
                    else E.hits(
                        floats(
                            d + f"/ref {how}.wav",
                            [x, x] if how == "right side" else [zero] * 4 + [x, x],
                        )
                    )
                )
                g = d + f"/{how[:5].strip()}{name}.wav"
                h = E.hits(floats(g, chans))
                if isinstance(h, str):
                    T.check(n, False, h)
                    continue
                T.check(
                    n + ": the five hits as without them",
                    len(far(h[50])) == 5
                    and all(
                        abs(a[0] - b[0]) < 0.0002 and abs(a[1] - b[1]) < 0.02
                        for a, b in zip(far(h[50]), far(ref[50]))
                    ),
                    (h[50], ref[50]),
                )
                T.check(
                    n + ": not one more or less among all candidates",
                    len(far(h["all"])) == len(far(ref["all"])),
                    (far(h["all"]), far(ref["all"])),
                )
                views = ((0, 3), (1, 1.4), (1.18, 1.2), (2, 2.2))
                a = waves(E, g, views, 500)
                b = waves(E, d + ("/f.wav" if how == "mono" else f"/ref {how}.wav"), views, 500)
                T.check(
                    n + ": the waveform is finite and not higher than the window",
                    all(-1 <= q <= 1 for w in a for q in w["hi"] + w["lo"]),
                )
                bad = [
                    (z, i)
                    for z, (s0, s1) in enumerate(views)
                    for i in range(500)
                    for t in [s0 + i * (s1 - s0) / 500]
                    if t > 0.02
                    and abs(t - 57000 / SR) > 0.02
                    and abs(t - 102150 / SR) > 0.02
                    and abs(t - 1.81875) > 0.02
                    and abs(a[z]["hi"][i] - b[z]["hi"][i]) + abs(a[z]["lo"][i] - b[z]["lo"][i])
                    > 0.001
                ]
                T.check(
                    n + ": and the same as without them everywhere else",
                    not bad,
                    (len(bad), bad[:6]),
                )
        T.check(
            "nothing but broken samples: no hits, no error",
            E.hits(floats(d + "/none.wav", [[nan] * SR]))["all"] == [],
        )
        # files that cannot be read
        T.check(
            "a file that is not there",
            E.hits(d + "/nothing.wav") == "The file is missing or offline",
            E.hits(d + "/nothing.wav"),
        )
        open(d + "/broken.wav", "wb").write(b"RIFF1234WAVEfmt broken")
        T.check("a broken file has a fault", isinstance(E.hits(d + "/broken.wav"), str))
        v = E.L(
            f"r.InsertTrackAtIndex(0,true) local it=r.CreateNewMIDIItemInProj(r.GetTrack(0,0),0,2) return tostring(ear.job(r.GetMediaItemTake_Source(r.GetActiveTake(it))).fault)"
        )
        T.check("MIDI is not audio", v == "This is not audio", v)
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{d}/a.wav]]) ear.forget() local j=ear.job(s) j:step(0) r.PCM_Source_Destroy(s) local a=j:step(.01) return tostring(a).." "..tostring(j.fault).." "..#j.hits.." "..tostring(ear.job(s).fault).." "..tostring(ear.job(nil).fault)'
        )
        T.check(
            "a source that goes away while it is heard",
            v
            == "true The audio is not there any more 0 The audio is not there any more The audio is not there any more",
            v,
        )
        # what REAPER writes itself
        for name in ("flac", "mp3", "ogg"):
            E.L(
                f'r.Main_OnCommand(40859,0) r.InsertTrackAtIndex(0,true) local it=r.AddMediaItemToTrack(r.GetTrack(0,0)) local k=r.AddTakeToMediaItem(it) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{d}/st.wav]])) r.SetMediaItemInfo_Value(it,"D_LENGTH",3) r.SetMediaItemInfo_Value(it,"D_FADEINLEN",0) r.SetMediaItemInfo_Value(it,"D_FADEOUTLEN",0)'
            )
            f = render_file(r, (0, 3), form=name)
            # OGG smears a hit to the front, that is in the file
            same(name, E.hits(f), 0.004 if name == "ogg" else 0.0025, 0.08)


CHUNK = '<ITEM\nPOSITION 0\nLENGTH %s\nFADEIN 0 0 0 0 0 0\nFADEOUT 0 0 0 0 0 0\nLOOP 0\nSOFFS 0\n<SOURCE SECTION\nLENGTH %s\nSTARTPOS %s\nMODE %d\nOVERLAP 0\n<SOURCE WAVE\nFILE "%s"\n>\n>\n>'


def sections(T):
    # bursts of 30 ms, both ends sudden
    R = random.Random(6)
    B = [v * 0.8 for v in noise(R, int(0.03 * SR), 9)]
    n = len(B) / SR
    at = [0.5, 0.8, 1.4, 1.75, 2.6, 3.3, 3.45]
    x = [0.0] * (4 * SR)
    for t in at:
        a = round(t * SR)
        x[a : a + len(B)] = B
    with lab() as r:
        E = Ear(r, T)
        f = write(r.dir + "/bursts.wav", [x, x], scale=1)
        r.lua("reaper.InsertTrackAtIndex(0,true)")
        for name, start, length, mode in (
            ("a part", 0.7, 2.2, 0),
            ("all of it, reversed", 0, 4, 2),
            ("a part, reversed", 0.7, 2.2, 2),
            ("a part that begins before the file", -0.5, 3, 0),
            ("a part longer than the file", 2, 5, 0),
        ):
            want = sorted((start + length - t - n if mode == 2 else t - start) for t in at)
            want = [t for t in want if 0 <= t < length]
            chunk = CHUNK % (length, length, start, mode, f)
            v = E.L(
                f"local it=r.AddMediaItemToTrack(r.GetTrack(0,0)) r.SetItemStateChunk(it,[[{chunk}]],false) local k=r.GetActiveTake(it) local src=r.GetMediaItemTake_Source(k) "
                # what the region plays: the first loud sample after 20 ms of silence
                'local acc=r.CreateTakeAudioAccessor(k) local b=r.new_array(48000) local o,q={},9999 for s=0,%d do b.clear() r.GetAudioAccessorSamples(acc,48000,1,s,48000,b) for i,x in ipairs(b.table()) do if math.abs(x)>.02 then if q>960 then o[#o+1]=("%%.6f"):format(s+(i-1)/48000) end q=0 else q=q+1 end end end r.DestroyAudioAccessor(acc) '
                % math.ceil(length - 1)
                + 'local j=hear(src) if j.fault then return "!"..j.fault end local t=text(ear.pick(j.hits,50)) local h=ear.wave(src,0,%s,4000) local w={} for i=1,4000 do w[i]=("%%.2f"):format(h[i]) end r.DeleteTrackMediaItem(r.GetTrack(0,0),it) return table.concat(o," ").."|"..t.."|"..table.concat(w," ")'
                % length
            )
            if v[0:1] == "!":
                T.check(name, False, v)
                continue
            play, got, w = v.split("|")
            play = [float(t) for t in play.split()]
            got = [tuple(map(float, h.split(":"))) for h in got.split()]
            w = [float(q) for q in w.split()]
            T.check(
                name + ": the region plays the bursts where they were expected",
                len(play) == len(want) and all(abs(a - b) < 0.001 for a, b in zip(play, want)),
                (play, want),
            )
            exact(T, name, got, play, 1)
            up = [
                i * length / 4000
                for i in range(4000)
                if w[i] > 0.1 and max(w[max(0, i - 20) : i] or [0]) < 0.1
            ]
            T.check(
                name + ": the waveform rises there too",
                len(up) == len(play) and all(abs(a - b) < 0.003 for a, b in zip(up, play)),
                (up, play),
            )


def steps(T):
    R = random.Random(8)
    K, S, H = kick(R), snare(R), hat(R)
    tact = mix(
        12,
        [(i * 0.25, H, 0.6) for i in range(48)]
        + [(i, K, 1) for i in range(12)]
        + [(i + 0.5, S, 1) for i in range(12)],
        2e-4,
    )
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        f = write(d + "/loop.wav", [tact * 5, [0.7 * v for v in tact * 5]])
        run = 'local s=r.PCM_Source_CreateFromFile([[%s]]) local best,all,last,loop=9,9,0,9 for i=1,8 do ear.forget() collectgarbage() local j=ear.job(s) local a=os.clock() local long,p,okay=0,0,true repeat local b=r.time_precise() local z=j:step(%s) long=math.max(long,r.time_precise()-b) if j.progress<p or j.progress>1 then okay=false end p=j.progress until z best=math.min(best,long) all=math.min(all,os.clock()-a) last=okay and p or -1 a=os.clock() local t={} for i=1,3000000 do local k=i%%2000+1 t[k]=(t[k] or 0)*.5+i end loop=math.min(loop,os.clock()-a) end return best*1000 .." "..all.." "..last.." "..loop'
        for ms in (2, 8):
            long, sec, p, loop = map(float, E.L(run % (f, ms / 1000)).split())
            T.check(f"steps of {ms} ms take at most {ms + 5} ms", long < ms + 5, long)
            T.check(f"progress only grows, to 1 ({ms} ms)", p == 1, p)
        # other programs slow this computer down, a plain loop of three million rounds just as much.
        # 6 to 7 loops for a minute of stereo were 106 to 129 times real time on a laptop of 2014
        # with nothing else to do
        T.check(
            "a minute is heard in the time of nine loops", sec / loop < 9, f"{sec / loop:.1f} loops"
        )
        print(
            f"  {60 / sec:.0f} times real time now, {sec / loop:.1f} loops, longest step {long:.1f} ms"
        )
        a = E.hits(f, ",.0005")["all"]
        E.L("ear.forget()")
        b = E.hits(f, ",5")["all"]
        T.check(
            "small steps and large ones find the same", a == b and len(a) > 100, (len(a), len(b))
        )
        # the memory
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{f}]]) local j=ear.job(s) return tostring(j.done).." "..#j.hits.." "..j.progress'
        )
        T.check(
            "the second time it is known at once, also for another source of the same file",
            v == f"true {len(b)} 1" or v == f"true {len(b)} 1.0",
            v,
        )
        v = E.L(
            f'local s=r.PCM_Source_CreateFromFile([[{f}]]) ear.forget() local j=ear.job(s) j:step(.001) local k=ear.job(s,0,5) return tostring(j.done).." "..tostring(k.done)'
        )
        T.check("what is only half heard is not taken for all", v == "false false", v)
        # a file that is rendered again. REAPER reads it anew when it was offline
        g = write(d + "/again.wav", [mix(2, [(0.5, K, 1)])])
        take = "local s=r.GetMediaItemTake_Source(r.GetActiveTake(r.GetMediaItem(0,0))) local j=hear(s) return text(ear.pick(j.hits,50))"
        E.L(
            f"r.InsertTrackAtIndex(0,true) local k=r.AddTakeToMediaItem(r.AddMediaItemToTrack(r.GetTrack(0,0))) r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{g}]])) return 1"
        )
        h = E.L(take)
        E.L("r.Main_OnCommand(40100,0) return 1")
        off = E.L(take.replace("return text(ear.pick(j.hits,50))", "return tostring(j.fault)"))
        write(g, [mix(2, [(1.2, K, 1)])])
        E.L("r.Main_OnCommand(40101,0) return 1")
        k = E.L(take)
        T.check(
            "a file written again with the same length is heard again",
            [round(float(q.split(":")[0]), 2) for q in (h + " " + k).split()] == [0.5, 1.2],
            (h, k),
        )
        T.check(
            "offline: a fault, no hits",
            off == "The file is missing or offline" or off == "The file cannot be read",
            off,
        )
        for i in range(70):
            write(d + f"/m{i}.wav", [K[:4000]])
        v = E.L(
            f"for i=0,69 do local s=r.PCM_Source_CreateFromFile(([[{d}/m%d.wav]]):format(i)) hear(s) r.PCM_Source_Destroy(s) end local n=0 for _ in pairs(ear.heard) do n=n+1 end return n"
        )
        T.check("it remembers sixty sounds, not more", float(v) == 60, v)
        # an hour, and only a part of it
        big = d + "/hour.wav"
        one = array.array(
            "h", [max(-32767, min(32767, round(v * 20000))) for v in tact[::2]]
        ).tobytes()
        with wave.open(big, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(24000)
            for i in range(300):
                w.writeframesraw(one)
        rss = lambda: (
            int(re.search(r"RssAnon:\s+(\d+)", open(f"/proc/{r.pid}/status").read())[1]) / 1024
            if os.path.exists("/proc")
            else 0
        )
        E.L(f"ear.forget() big=r.PCM_Source_CreateFromFile([[{big}]]) return 1")
        part = E.L("local j=hear(big,1,1800.3,1811.2) return text(j.hits)")
        v = E.L(
            "local n=0 for _,m in pairs(ear.heard) do for _ in pairs(m.blocks) do n=n+1 end end return n"
        )
        T.check("for eleven seconds of an hour only a few blocks are heard", float(v) <= 3, v)
        E.L("ear.forget()")
        E.L(
            'collectgarbage() job=ear.job(big) t=r.time_precise() most=0 function go() if not job:step(.2) then most=math.max(most,collectgarbage("count")) r.defer(go) else t=r.time_precise()-t end end go() return 1'
        )
        # REAPER itself keeps up to 150 MB for what was read last, that is there by now
        wait(lambda: float(E.L("return job.progress")) > 0.4, 60)
        m0 = rss()
        if T.until(
            "an hour is heard to its end",
            lambda: E.L("return tostring(job.done)") == "true",
            lambda: E.L("return job.progress"),
            110,
        ):
            m1 = rss()
            v = E.L("return most/1024")
            T.check(
                "and the second half takes less than 40 MB more, all results less than 20",
                m1 - m0 < 40 and float(v) < 20,
                (m0, m1, v),
            )
            whole = E.L("return text(job.hits)").split()
            cut = [q for q in whole if 1800.3 <= float(q.split(":")[0]) <= 1811.2]
            T.check(
                "a part has the same hits as the whole there",
                cut == part.split() and len(cut) >= 40,
                (len(cut), len(part.split())),
            )
            count = E.L("return #ear.pick(job.hits,50)")
            T.check("14400 beats in it", 14300 <= float(count) <= 14500, count)


def waves(E, path, views, n):
    """what ear.wave says about a file: for each view (from, to) maxima, minima, whether it was complete, how often it had to be asked, and the time of a call that is not in the memory"""
    o = []
    for a, b in views:
        t = E.L(
            f"src=src and srcname==[[{path}]] and src or r.PCM_Source_CreateFromFile([[{path}]]) srcname=[[{path}]] local n=0 local h,l,done repeat h,l,done=ear.wave(src,{a!r},{b!r},{n}) n=n+1 until done or n>3000 local best=9 for i=1,5 do local z=r.time_precise() ear.wave(src,{a!r}+i*1e-9,{b!r}+i*1e-9,{n}) best=math.min(best,r.time_precise()-z) end "
            'local o={} for i=1,#h do o[i]=("%.5f %.5f"):format(h[i],l[i]) end return tostring(done).." "..n.." "..best*1000 .." "..table.concat(o," ")'
        ).split()
        o.append(
            dict(
                done=t[0] == "true",
                calls=int(float(t[1])),
                ms=float(t[2]),
                hi=[float(x) for x in t[3::2]],
                lo=[float(x) for x in t[4::2]],
            )
        )
    return o


def wave_(T):
    R = random.Random(3)
    sec = 20
    tone = [
        (0.25 + 0.5 * (i / SR / sec)) * math.sin(PI2 * (60 + i / SR * 20) * i / SR)
        for i in range(sec * SR)
    ]
    # single peaks that no view may lose, one up and one down
    for t in (0, 3, 7.5, 11, 19.9):
        a = round(t * SR)
        tone[a + 3] = 0.97
        tone[a + 9] = -0.93
    other = [0.3 * v for v in tone]
    n = 1000
    with lab() as r:
        E = Ear(r, T)
        d = r.dir
        f = write(d + "/w.wav", [other, tone], scale=1)

        def truth(chans, a, b, soft):
            """the largest and smallest sample of each column, by hand. soft: how many samples the border of a column may lie beside"""
            hi, lo = [], []
            L = len(chans[0])
            step = (b - a) * SR / n
            for i in range(n):
                x = a * SR + i * step
                p, q = max(0, math.ceil(x - 1e-6) - soft), min(L, math.ceil(x + step - 1e-6) + soft)
                v = [c[k] for c in chans for k in range(p, q)] + [0] * (
                    x + step > L - 2 or not q > p
                )
                hi.append(max(v))
                lo.append(min(v))
            return hi, lo

        views = ((0, 20), (-2, 22), (2.9, 10.4), (3, 4), (3, 3.4), (2.99, 3.03), (19.5, 20.5))
        got = waves(E, f, views, n)
        for (a, b), w in zip(views, got):
            per = (b - a) * SR / n
            soft = int(per * 1.05) + 2 if per > 96 else 1
            H, L = truth((other, tone), a, b, soft)
            h, l = truth((other, tone), a, b, -1 if per > 3 else 0) if soft == 1 else (None, None)
            T.check(
                f"{a} to {b} s: complete, one value for each column",
                w["done"] and len(w["hi"]) == len(w["lo"]) == n,
                (w["done"], len(w["hi"])),
            )
            T.check(
                f"{a} to {b} s: nothing that is not in the sound",
                all(x <= y + 0.002 for x, y in zip(w["hi"], H))
                and all(x >= y - 0.002 for x, y in zip(w["lo"], L)),
                [(i, x, y) for i, (x, y) in enumerate(zip(w["hi"], H)) if x > y + 0.002][:4],
            )
            near = lambda v, i: v[max(0, i - 1) : i + 3 + int(9 / per)]
            for t in (0, 3, 7.5, 11, 19.9):
                if a <= t and t + 0.001 < b:
                    i = int((t - a) / (b - a) * n)
                    T.check(
                        f"{a} to {b} s: the peaks at {t} s are there",
                        max(near(w["hi"], i)) > 0.96 and min(near(w["lo"], i)) < -0.92,
                        (near(w["hi"], i), near(w["lo"], i)),
                    )
            if h:
                bad = [
                    (i, x, y, u, v)
                    for i, (x, y, u, v) in enumerate(zip(w["hi"], h, w["lo"], l))
                    if x < y - 0.002 or u > v + 0.002
                ]
                T.check(f"{a} to {b} s: no column misses anything", not bad, (len(bad), bad[:3]))
            out = [
                i for i in range(n) if a + (i + 1) * (b - a) / n <= 0 or a + i * (b - a) / n >= sec
            ]
            T.check(
                f"{a} to {b} s: zero beyond the file",
                all(w["hi"][i] == 0 == w["lo"][i] for i in out),
            )
            T.check(f"{a} to {b} s: under 6 ms", w["ms"] < 6, w["ms"])
        print(
            "  ms for 1000 columns, stereo:",
            " ".join(f"{b - a:g}s:{w['ms']:.2f}" for (a, b), w in zip(views, got)),
        )
        # a few samples in the whole width: a line from one to the next
        w = waves(E, f, ((5, 5 + 20 / SR),), n)[0]
        line = [
            tone[5 * SR + k] + (tone[5 * SR + k + 1] - tone[5 * SR + k]) * (i / 50 % 1)
            for i in range(n)
            for k in (i // 50,)
        ]
        o = [
            other[5 * SR + i // 50]
            + (other[5 * SR + i // 50 + 1] - other[5 * SR + i // 50]) * (i / 50 % 1)
            for i in range(n)
        ]
        T.check(
            "twenty samples across: the line between them",
            all(abs(h - max(a, b)) < 0.004 for h, a, b in zip(w["hi"], line, o)),
            max(abs(h - max(a, b)) for h, a, b in zip(w["hi"], line, o)),
        )
        # sides that cancel each other out, six channels
        x = tone[: SR * 2]
        g = write(d + "/anti.wav", [x, [-v for v in x]], scale=1)
        w = waves(E, g, ((0, 2),), n)[0]
        T.check(
            "sides that cancel each other out are not a flat line",
            max(w["hi"]) > 0.9 and min(w["hi"][100:900]) > 0.05,
            min(w["hi"][100:900]),
        )
        z = [0.0] * len(x)
        g = write(d + "/six.wav", [z] * 5 + [x], scale=1)
        w = waves(E, g, ((0, 2), (0.1, 0.2)), n)
        T.check(
            "six channels: the sound of the last is seen",
            max(w[0]["hi"]) > 0.96 and max(w[1]["hi"]) > 0.2,
            (max(w[0]["hi"]), max(w[1]["hi"])),
        )
        # what cannot be drawn
        v = E.L(
            f'local a,b,c=ear.wave(nil,0,1,5) local o=#a.." "..#b.." "..tostring(c) local s=r.PCM_Source_CreateFromFile([[{d}/none.wav]]) a=ear.wave(s,0,1,5) o=o.." "..#a.." "..a[1] s=r.PCM_Source_CreateFromFile([[{f}]]) r.PCM_Source_Destroy(s) a=ear.wave(s,0,1,5) o=o.." "..#a.." "..a[1] a=ear.wave(src,1,1,5) return o.." "..#a.." "..#ear.wave(src,1,2,0)'
        )
        T.check(
            "no source, a missing file, one that is gone, no width: zeros, no error",
            v == "5 5 true 5 0 5 0 5 0",
            v,
        )
        # an hour without peaks: small steps until it is there
        big = d + "/hour.wav"
        k = array.array("h", [round(v * 9000) for v in tone[::4]])
        loud = array.array("h", [round(v * 30000) for v in tone[::4]])
        with wave.open(big, "wb") as q:
            q.setnchannels(1)
            q.setsampwidth(2)
            q.setframerate(12000)
            for i in range(180):
                q.writeframesraw((loud if i == 90 else k).tobytes())
        v = E.L(
            f'big=r.PCM_Source_CreateFromFile([[{big}]]) calls,long=0,0 function go() local a=r.time_precise() hi,lo,done=ear.wave(big,0,3600,1800) long=math.max(long,r.time_precise()-a) calls=calls+1 if not done then r.defer(go) end end go() return tostring(done).." "..#hi'
        )
        T.check("an hour that has no peaks yet: the first answer says so", v == "false 1800", v)
        if T.until(
            "and it is complete soon",
            lambda: E.L("return tostring(done)") == "true",
            lambda: E.L("return calls"),
            40,
        ):
            v = E.L(
                'local a,b=0,0 for i=1,1800 do if i>900 and i<=910 then a=math.max(a,hi[i]) elseif i<899 or i>912 then b=math.max(b,hi[i]) end end return ("%.3f %.3f %.1f %d"):format(a,b,long*1000,calls)'
            ).split()
            T.check(
                "the loud twenty seconds are seen in their place",
                abs(float(v[0]) - 0.75 * 30000 / 32768) < 0.01
                and abs(float(v[1]) - 0.75 * 9000 / 32768) < 0.01,
                v,
            )
            T.check("no call took more than 25 ms", float(v[2]) < 25, v)


def rules(T):
    with lab() as r:
        E = Ear(r, T)
        v = E.L(
            'local h={} for i=1,200 do h[i]={s=i,v=i/200} end local o,last={},nil for q=0,100,5 do local p=ear.pick(h,q) local set={} for _,x in ipairs(p) do set[x.s]=true end if last then for k in pairs(last) do if not set[k] then return "lost at "..q end end end last=set o[#o+1]=#p end return table.concat(o," ")'
        )
        n = [float(x) for x in v.split()] if "lost" not in v else []
        T.check(
            "more sense never loses a hit, each step brings some",
            len(n) == 21 and all(a < b for a, b in zip(n, n[1:])),
            v,
        )
        v = E.L(
            'return table.concat({ear.limit(-5),ear.limit(0),ear.limit(50),ear.limit(),ear.limit(100),ear.limit(400)}," ")'
        ).split()
        T.check(
            "sense below 0 and above 100 counts as 0 and 100, none as 50",
            v[0] == v[1]
            and v[2] == v[3]
            and v[4] == v[5]
            and float(v[1]) > float(v[2]) > float(v[4]),
            v,
        )
        m = lambda c: E.L("return text(ear.merge(" + c + "))")
        T.check(
            "hits closer than 12 ms become one, at the first, with the strongest",
            m("{{{s=1,v=.5},{s=2,v=.3}},{{s=1.008,v=.7},{s=2.013,v=.4}}}")
            == "1.000000:0.70000 2.000000:0.30000 2.013000:0.40000",
            m("{{{s=1,v=.5},{s=2,v=.3}},{{s=1.008,v=.7},{s=2.013,v=.4}}}"),
        )
        T.check(
            "a far weaker one just before does not move the hit",
            m("{{{s=1,v=.2}},{{s=1.006,v=.8}}}") == "1.006000:0.80000",
            m("{{{s=1,v=.2}},{{s=1.006,v=.8}}}"),
        )
        T.check(
            "three members, any order",
            m("{{{s=3.004,v=.6}},{{s=3,v=.5},{s=5,v=.1}},{{s=3.002,v=.9}}}")
            == "3.000000:0.90000 5.000000:0.10000",
            m("{{{s=3.004,v=.6}},{{s=3,v=.5},{s=5,v=.1}},{{s=3.002,v=.9}}}"),
        )
        T.check(
            "loudness (l) decides before strength: a hi-hat that leaks into the other microphone, 30 dB down, does not give the time",
            m("{{{s=1,v=.9,l=-30}},{{s=1.009,v=.6,l=-2}}}") == "1.009000:0.90000",
            m("{{{s=1,v=.9,l=-30}},{{s=1.009,v=.6,l=-2}}}"),
        )
        T.check(
            "up to 18 ms when it is 12 dB louder, before and after",
            m("{{{s=1,v=.6,l=-30}},{{s=1.016,v=.6,l=-2}}}") == "1.016000:0.60000"
            and m("{{{s=1,v=.6,l=-2}},{{s=1.016,v=.6,l=-30}}}") == "1.000000:0.60000",
        )
        T.check(
            "two of the same loudness 16 ms apart stay two, 6 dB make no difference to the first",
            m("{{{s=1,v=.6,l=-3}},{{s=1.016,v=.6,l=-2}}}") == "1.000000:0.60000 1.016000:0.60000"
            and m("{{{s=1,v=.6,l=-8}},{{s=1.006,v=.7,l=-2}}}") == "1.000000:0.70000",
        )
        T.check(
            "none, one, empty ones",
            m("{}") == "" and m("{{},{}}") == "" and m("{{{s=1,v=.5}},{}}") == "1.000000:0.50000",
        )
        v = E.L(
            'local a={{s=1,v=.5}} local b={{s=1.001,v=.9}} ear.merge{a,b} return a[1].v.." "..b[1].s.." "..#a'
        )
        T.check("the lists that were given stay as they are", v == "0.5 1.001 1", v)


def main():
    T = Report("flex ear " + PART)
    dict(
        drums=drums,
        tones=tones,
        files=files_,
        sections=sections,
        steps=steps,
        wave=wave_,
        rules=rules,
    )[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
