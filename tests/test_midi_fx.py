#!/usr/bin/env python3
"""The MIDI effects (effects/reapertino_arpeggiator.jsfx and the others) in a real REAPER. A small effect behind them writes down each event with its sample; what counts is that list.
python3 tests/test_midi_fx.py arp        each control of the Arpeggiator, compared with a list of notes written by hand
python3 tests/test_midi_fx.py model      the Arpeggiator with controls and notes by chance, compared event by event with a second one written in Python after docs/development/midi-fx.md
python3 tests/test_midi_fx.py blocks     the same events at other block sizes and sample rates, and with tempo markers
python3 tests/test_midi_fx.py live       playing: the same as a render; stop, pause, seek, cycle, speed, switching off, moving controls: nothing hangs
python3 tests/test_midi_fx.py files      names and numbers, without REAPER
python3 tests/test_midi_fx.py window [classic]   an installation: names, menus, Smart Controls, the windows with the mouse
python3 tests/test_midi_fx.py small      Chord Trigger, Transposer and Velocity Processor
python3 tests/test_midi_fx.py held       held notes over a pause, a key that begins twice, regions that overlap: nothing hangs, nothing is cut"""

import math, random
from common import *

PART = (sys.argv + ["arp"])[1]
SEED = int(sys.argv[2]) if sys.argv[2:] and sys.argv[2].isdigit() else 1
FOLDER = "Effects/ReaPertino/"
ARP, CHORD, TRANSPOSER, VELOCITY = (
    f"reapertino_{n}.jsfx" for n in ("arpeggiator", "chord_trigger", "transposer", "velocity")
)
ON, OFF, CC = 0x90, 0x80, 0xB0

# Writes down what comes in: place of the block in seconds, sample in it, the event, whether the project plays. Each track has its own part of the shared memory
WRITER = """desc:Test Writer
options:gmem=rp_midi_test
in_pin:none
out_pin:none
slider1:0<0,100,1>Place
@init
ext_noinit=1; WIDTH=60000;
@block
b=1000+slider1*WIDTH;
while(midirecv(at,kind,one,two)) (
  n=gmem[b];
  n<9900 ? (e=b+1+n*6; gmem[e]=play_position; gmem[e+1]=at; gmem[e+2]=kind; gmem[e+3]=one; gmem[e+4]=two; gmem[e+5]=play_state; gmem[b]=n+1);
  midisend(at,kind,one,two);
);
gmem[slider1]+=1;
"""
WIDTH = 60000

# ---------------- The Arpeggiator in Python ----------------

RATES = {  # length of a step in quarters, the grid on which the first one stands
    "1/2": (2, 2), "1/4 Dotted": (1.5, 1), "1/4": (1, 1), "1/4 Triplet": (2 / 3, 1), "1/8 Dotted": (0.75, 0.5), "1/8": (0.5, 0.5), "1/8 Triplet": (1 / 3, 0.5),
    "1/16 Dotted": (0.375, 0.25), "1/16": (0.25, 0.25), "1/16 Triplet": (1 / 6, 0.25), "1/32": (0.125, 0.125), "1/32 Triplet": (1 / 12, 0.125),
}  # fmt: skip
RATE = {name: i for i, name in enumerate(RATES)}
ORDERS = ["Up", "Down", "Up/Down", "Up/Down Once", "Outside In", "Inside Out", "Random", "Random Once", "As Played"]  # fmt: skip
ORDER = {name: i for i, name in enumerate(ORDERS)}
LATCH = {name: i for i, name in enumerate(["Off", "Reset", "Transpose", "Add", "Through"])}
NOTE, TIE, REST, CHORDS = range(4)
# name -> (number of the slider, normal value)
SLIDERS = {
    "on": (1, 1), "rate": (2, 8), "order": (3, 0), "range": (4, 1), "inversions": (5, 0), "length": (6, 80), "swing": (7, 0), "key_velocity": (8, 100),
    "fixed": (9, 100), "random": (10, 0), "latch": (11, 0), "project": (12, 0), "steps": (13, 16), "dice": (14, 1), "stopped": (15, 0),
}  # fmt: skip


def chance(place, purpose, dice):
    x = place * 7919 + purpose * 104729 + dice * 1299709 + 15485863
    for _ in range(4):
        x %= 67108859
        x = x * x + 31337 * x + 1013
    return x % 67108859 / 67108859


def order_of(name, n, place, count, dice, start):
    """the places of the n sorted keys in one round of the arpeggio. place, count: for chance"""
    up = list(range(n))
    if n == 1 and name in ("Up/Down", "Up/Down Once"):
        return up
    outside = [n - 1 - i // 2 if i % 2 == 0 else i // 2 for i in range(n)]
    if name == "Random":
        return [int(chance(place, 1, dice) * n)] * n
    if name == "Random Once":
        for k in range(n - 1, 0, -1):
            j = int(chance(count + start, 100 + k, dice) * (k + 1))
            up[k], up[j] = up[j], up[k]
        return up
    return {
        "Up": up,
        "Down": up[::-1],
        "Up/Down": up + up[::-1],
        "Up/Down Once": up + up[-2:0:-1],
        "Outside In": outside,
        "Inside Out": [n - 1 - i for i in outside[::-1]],
        "As Played": up,
    }[name]


class Model:
    """what the Arpeggiator plays in a render from the start of the project, as a list of (sample, kind, key, velocity)"""

    def __init__(s, bpm, sr, **controls):
        s.c = {name: normal for name, (_, normal) in SLIDERS.items()} | controls
        s.kinds = s.c.pop("kinds", [NOTE] * 16)[: s.c["steps"]]
        s.levels = s.c.pop("levels", [100] * 16)
        s.per_beat = 60 / bpm * sr
        s.bpm = bpm
        s.name = list(RATES)[s.c["rate"]]
        s.length, s.grid = RATES[s.name]
        s.out = []
        s.sounding = {}  # key -> [end, how far behind its step]
        s.keys = []  # [key, velocity], as played
        s.down = {}
        s.passed = set()
        s.count = {}  # key -> how often it was begun: by the arpeggio, and by a key that goes through
        s.shift = 0
        s.moving = s.collecting = False
        s.last = -1e9
        s.next = None

    def sample(s, beat):
        return math.floor(beat * s.per_beat + 0.501)

    def place(s, k):
        odd = (k + s.odd) % 2
        return s.origin + k * s.length + odd * s.c["swing"] / 200 * s.length

    def begin(s, beat):
        late = min(s.length / 3, 0.06 * s.bpm / 60)
        s.odd = 0
        if s.c["project"]:
            s.origin = 0
            s.next = -5
            while s.place(s.next) < beat - late - 1e-6 or s.next * s.length <= s.last + 1e-6:
                s.next += 1
            return
        late = min(late, s.grid / 3)
        n = math.ceil((beat - late - 1e-6) / s.grid)
        while n * s.grid <= s.last + 1e-6:
            n += 1
        s.origin = n * s.grid
        if s.length == s.grid:
            s.odd = n % 2
        s.next = 0

    def begin_note(s, at, key, velocity):
        if s.count.get(key):
            s.out.append((at, OFF, key, 0))
        s.out.append((at, ON, key, velocity))
        s.count[key] = s.count.get(key, 0) + 1

    def end_note(s, at, key):
        s.count[key] -= 1
        if not s.count[key]:
            s.out.append((at, OFF, key, 0))

    def end_until(s, at, also):
        """the notes that end before this sample, or at it"""
        while s.sounding:
            key = min(s.sounding, key=lambda k: s.sounding[k][0])
            t = s.sample(s.sounding[key][0])
            if t > at or t == at and not also:
                return
            del s.sounding[key]
            s.end_note(max(t, s.now), key)

    def play(s, at, i, turn, level, place, until, behind):
        n = len(s.keys)
        by_height = sorted(range(n), key=lambda j: (s.keys[j][0], j))
        as_played = ORDERS[s.c["order"]] == "As Played"
        if s.c["inversions"]:
            up = 12 * ((i + turn) // n) if not as_played else 12 * (i < turn)
            j = by_height[(i + turn) % n] if not as_played else i
        else:
            up, j = 12 * turn, i if as_played else by_height[i]
        key = s.keys[j][0] + up + s.shift
        while key > 127:
            key -= 12
        while key < 0:
            key += 12
        v = s.c["fixed"] + (s.keys[j][1] - s.c["fixed"]) * s.c["key_velocity"] / 100
        v = v * level / 100 + (2 * chance(place, 2, s.c["dice"]) - 1) * s.c["random"] / 100 * 64
        if key in s.sounding:
            s.end_note(at, key)
        s.begin_note(at, key, max(1, min(127, math.floor(v + 0.501))))
        s.sounding[key] = [until, behind]

    def step(s, at):
        k = s.next
        s.next += 1
        size = len(s.kinds)
        turn, i = divmod(k, size)
        s.last = s.origin + k * s.length
        kind = s.kinds[i]
        if kind in (TIE, REST):
            return
        ties = 0
        while ties < size - 1 and s.kinds[(i + ties + 1) % size] == TIE:
            ties += 1
        a, b = s.place(k + ties), s.place(k + ties + 1)
        until = a + (b - a) * s.c["length"] / 100
        behind = max(0, until - b)
        late = at / s.per_beat - s.place(k)
        if late * s.per_beat > 1:
            until = max(until, at / s.per_beat + (until - s.place(k)) / 2)
        count = turn * s.kinds.count(NOTE) + s.kinds[:i].count(NOTE)
        place = math.floor(s.last * 96 + 0.5)
        n = len(s.keys)
        one_round = order_of(ORDERS[s.c["order"]], n, 0, 0, 1, 0)
        rounds, j = divmod(count, len(one_round))
        if kind == CHORDS:
            for i2 in range(n):
                s.play(at, i2, rounds % s.c["range"], s.levels[i], place, until, behind)
            return
        start = math.floor(s.origin * 96 + 0.5)
        order = order_of(ORDERS[s.c["order"]], n, place, rounds, s.c["dice"], start)
        s.play(at, order[j], rounds % s.c["range"], s.levels[i], place, until, behind)

    def release(s, beat):
        if s.next is not None:
            k = s.next
            while s.place(k) < beat - 0.5 / s.per_beat:
                k += 1
            for note in s.sounding.values():
                note[0] = min(note[0], s.place(k) + note[1])
        s.keys, s.shift, s.next = [], 0, None

    def key_down(s, at, key, velocity):
        beat, latch = at / s.per_beat, list(LATCH)[s.c["latch"]]
        first = not s.down
        if latch == "Through" and s.keys and not s.collecting:
            s.begin_note(at, key, velocity)
            s.passed.add(key)
            return
        s.down[key] = velocity
        if first:
            s.collecting = True
        if latch == "Transpose" and first and s.keys:
            s.shift = key - min(k for k, _ in s.keys)
            s.moving = True
            return
        if latch == "Transpose" and s.moving:
            s.keys = [[k, s.down[k]] for k in sorted(s.down)]
            s.shift, s.moving = 0, False
            s.begin(beat)
            return
        s.moving = False
        if first and latch == "Reset":
            s.keys = []
        if latch != "Add":
            s.keys = [k for k in s.keys if k[0] != key]
        if len(s.keys) < 128:
            s.keys.append([key, velocity])
        if first and latch != "Add" or len(s.keys) == 1:
            s.begin(beat)

    def key_up(s, at, key):
        if key in s.passed:
            s.passed.remove(key)
            s.end_note(at, key)
            return
        if key not in s.down:
            return
        del s.down[key]
        if s.c["latch"] == LATCH["Off"]:
            s.keys = [k for k in s.keys if k[0] != key]
        if not s.down:
            s.moving = s.collecting = False
            if s.c["latch"] == LATCH["Off"]:
                s.release(at / s.per_beat)

    def run(s, notes, end):
        """notes: (beat, beat, key, velocity). end: of the render, in beats"""
        events = []
        for a, b, key, velocity in notes:
            events += [(s.sample(a), 1, key, velocity), (s.sample(b), 0, key, 0)]
        events.sort(key=lambda e: e[:2])  # ends first, else as in the region
        last = s.sample(end)
        s.now = 0
        while True:
            input_at = events[0][0] if events else last
            step_at = last
            if s.next is not None and s.keys:
                step_at = max(s.sample(s.place(s.next)), s.now)
            t = min(input_at, step_at)
            s.end_until(min(t, last - 1), True)
            if t >= last:
                return s.out
            s.now = t
            if events and input_at <= step_at:
                at, down, key, velocity = events.pop(0)
                s.key_down(at, key, velocity) if down else s.key_up(at, key)
            else:
                s.step(t)


# ---------------- REAPER ----------------


class Midi:
    """a REAPER with several tracks, on each a region with notes, one of our effects and the writer: many cases in one render"""

    def __init__(s, T, offset=0, **ini):
        s.T = T
        s.r = lab(offset, ini=ini)

    def __enter__(s):
        r = s.r.start()
        r.close_about()
        for name in os.listdir(ROOT + "/effects"):
            r.put(FOLDER + name, os.path.join(os.environ.get("MIDI_FX") or ROOT + "/effects", name))
        name = "reapertino_midi_colours.jsfx-inc"
        r.put(FOLDER + name, f"{ROOT}/dist/panels-dark13/{name}")
        r.put("Effects/test/writer.jsfx", WRITER.encode())
        return s

    def __exit__(s, *a):
        s.r.stop()

    def L(s, code, timeout=60):
        return s.r.lua("local r=reaper " + code, timeout)

    def project(s, bpm=120, sr=48000, markers=()):
        """an empty one. markers: (beat, tempo, time signature or nothing)"""
        s.sr, s.tracks = sr, 0
        s.L(
            f"""r.Main_OnCommand(1016,0) while r.CountTracks(0)>0 do r.DeleteTrack(r.GetTrack(0,0)) end for i=r.CountTempoTimeSigMarkers(0)-1,0,-1 do r.DeleteTempoTimeSigMarker(0,i) end
          r.GetSetProjectInfo(0,"PROJECT_SRATE",{sr},true) r.GetSetProjectInfo(0,"PROJECT_SRATE_USE",1,true) r.SetCurrentBPM(0,{bpm},false) """
            + " ".join(
                f"r.SetTempoTimeSigMarker(0,-1,r.TimeMap2_QNToTime(0,{q}),-1,-1,{t},{(sig or (0, 0))[0]},{(sig or (0, 0))[1]},false)"
                for q, t, sig in markers
            )
            + " r.UpdateTimeline()"
        )

    def track(s, notes=(), effect=ARP, size=32, more="", **controls):
        """one more track. controls: names in SLIDERS, kinds and levels of the steps, or s5=... for a slider by its number"""
        sliders = {}
        for name, value in controls.items():
            if name in ("kinds", "levels"):
                first = 17 if name == "kinds" else 33
                sliders |= {first + i: v for i, v in enumerate(value)}
            else:
                sliders[SLIDERS[name][0] if name in SLIDERS else int(name[1:])] = value
        i = s.tracks
        s.tracks += 1
        names = effect if isinstance(effect, (list, tuple)) else [effect]
        s.L(
            f"""r.InsertTrackAtIndex({i},false) local t=r.GetTrack(0,{i})
          local it=r.CreateNewMIDIItemInProj(t,0,{size},true) local k=r.GetActiveTake(it) """
            + " ".join(
                f"r.MIDI_InsertNote(k,false,false,r.MIDI_GetPPQPosFromProjQN(k,{a!r}),r.MIDI_GetPPQPosFromProjQN(k,{b!r}),0,{p},{v},true)"
                for a, b, p, v in notes
            )
            + f""" r.MIDI_Sort(k) {more} for i,n in ipairs{{{",".join('"JS:ReaPertino/' + n + '"' for n in names)},"JS:test/writer.jsfx"}} do if r.TrackFX_AddByName(t,n,false,-1000-i)<0 then error(n.." is missing") end end
          r.TrackFX_SetParam(t,{len(names)},0,{i}) """
            + " ".join(f"r.TrackFX_SetParam(t,0,{n - 1},{v})" for n, v in sorted(sliders.items()))
        )
        return i

    def clear(s):
        s.L(
            f'r.gmem_attach("rp_midi_test") for i=0,{max(1, s.tracks)} do r.gmem_write(1000+i*{WIDTH},0) end'
        )

    def events(s, i, raw=False):
        """what reached the instrument of track i: [(sample in the project, kind, key, velocity)]. raw: with the state of playing"""
        text = s.L(
            f"""r.gmem_attach("rp_midi_test") local b=1000+{i * WIDTH} local o={{}} for n=0,r.gmem_read(b)-1 do local q={{}} for k=0,5 do q[k+1]=string.format("%.12g",r.gmem_read(b+1+n*6+k)) end o[#o+1]=table.concat(q," ") end return table.concat(o,"\\n")"""
        )
        out = []
        for line in text.split("\n"):
            if line:
                q = [float(v) for v in line.split()]
                e = (round(q[0] * s.sr) + int(q[1]), int(q[2]), int(q[3]), int(q[4]))
                out.append(e + (int(q[5]),) if raw else e)
        return out

    def render(s, end, start=0):
        """beats"""
        s.clear()
        if os.path.exists(s.r.dir + "/out.wav"):
            os.remove(s.r.dir + "/out.wav")
        s.L(
            f"""for k,v in pairs{{RENDER_SETTINGS=0,RENDER_BOUNDSFLAG=0,RENDER_STARTPOS=r.TimeMap2_QNToTime(0,{start}),RENDER_ENDPOS=r.TimeMap2_QNToTime(0,{end}),RENDER_SRATE={s.sr},RENDER_CHANNELS=2,RENDER_TAILFLAG=0,RENDER_ADDTOPROJ=0}} do r.GetSetProjectInfo(0,k,v,true) end
          r.GetSetProjectInfo_String(0,"RENDER_FILE",[[{s.r.dir}]],true) r.GetSetProjectInfo_String(0,"RENDER_PATTERN","out",true) r.Main_OnCommand(42230,0)""",
            120,
        )
        # REAPER goes on for some blocks behind the end, how many depends on the computer
        last = round(float(s.L(f"return r.TimeMap2_QNToTime(0,{end})")) * s.sr)
        return [
            in_order(e[:4] for e in s.events(i, True) if e[0] < last and e[4] & 1)
            for i in range(s.tracks)
        ]


def in_order(events):
    """notes that end at the same sample have no order"""
    out, ends = [], []
    for e in [*events, None]:
        if ends and (e is None or e[1] != OFF or e[0] != ends[0][0]):
            out += sorted(ends)
            ends = []
        if e and e[1] == OFF:
            ends.append(e)
        elif e:
            out.append(e)
    return out


def hanging(events, strict=True):
    """the notes that were begun and not ended, or begun twice. strict: also those that were ended and not begun, which nobody hears"""
    count = {}
    wrong = []
    for e in events:
        if e[1] == ON and e[3] > 0:
            count[e[2]] = count.get(e[2], 0) + 1
            if count[e[2]] > 1:
                wrong.append(("twice", e))
        elif e[1] in (ON, OFF):
            count[e[2]] = count.get(e[2], 0) - 1
            if count[e[2]] < 0:
                count[e[2]] = 0
                if strict:
                    wrong.append(("ended before", e))
    return wrong + [("hangs", key) for key, n in count.items() if n > 0]


def apart(a, b):
    """the first difference of two lists"""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i, x, y, a[max(0, i - 2) : i + 3], b[max(0, i - 2) : i + 3]
    return None if len(a) == len(b) else (len(a), len(b), a[len(b) :][:3], b[len(a) :][:3])


# ---------------- By hand ----------------

C = [(0, 4, 60, 100), (0, 4, 64, 90), (0, 4, 67, 80)]  # C major for a bar


def by_hand(T):
    # Name, controls, notes, then the expected notes: "step:key" or with velocity and length in steps "step:key/velocity*length". The steps are those of the rate, from the start of the project
    cases = [
        ("Up", {}, C, "0:60/100*.8 1:64/90*.8 2:67/80*.8 3:60 4:64 5:67 6:60 7:64 8:67 9:60 10:64 11:67 12:60 13:64 14:67 15:60"),
        ("Down", dict(rate=5, order=1), C, "0:67 1:64 2:60 3:67 4:64 5:60 6:67 7:64"),
        ("Up/Down plays the ends twice", dict(rate=5, order=2), C, "0:60 1:64 2:67 3:67 4:64 5:60 6:60 7:64"),
        ("Up/Down Once", dict(rate=5, order=3), C, "0:60 1:64 2:67 3:64 4:60 5:64 6:67 7:64"),
        ("Outside In: highest, lowest, second highest", dict(rate=5, order=4), [*C, (0, 4, 72, 70)], "0:72 1:60 2:67 3:64 4:72 5:60 6:67 7:64"),
        ("Inside Out", dict(rate=5, order=5), [(0, 4, k, 100) for k in (60, 62, 64, 65, 67, 69)], "0:65 1:64 2:67 3:62 4:69 5:60 6:65 7:64"),
        ("As Played", dict(rate=5, order=8), [(0, 4, 67, 80), (0.1, 4, 60, 100), (0.2, 4, 64, 90)], "0:67/80 1:60/100 2:64/90 3:67 4:60 5:64 6:67 7:60"),
        ("one key repeats", dict(rate=2, order=2, range=2), [(0, 4, 60, 100)], "0:60 1:72 2:60 3:72"),
        ("three octaves", dict(rate=5, range=3), C[:2] , "0:60 1:64 2:72 3:76 4:84 5:88 6:60 7:64"),
        ("above the highest note: an octave lower", dict(rate=5, range=3), [(0, 4, 110, 100)], "0:110 1:122 2:122 3:110 4:122 5:122 6:110 7:122"),
        ("inversions", dict(rate=6, range=3, inversions=1), C, "0:60 1:64 2:67 3:64 4:67 5:72 6:67 7:72 8:76 9:60 10:64 11:67"),
        ("1/8 dotted is counted from the first key", dict(rate=4), [(0, 1.9, 60, 100), (2, 4, 64, 100)], "0:60 1:60 2:60*.8 2.6667:64 3.6667:64 4.6667:64"),
        ("1/8 triplet", dict(rate=6, length=100), C, "0:60*1 1:64*1 2:67*1 3:60 4:64 5:67 6:60 7:64 8:67 9:60 10:64 11:67"),
        ("1/32", dict(rate=10), [(0, 0.5, 60, 100)], "0:60 1:60 2:60 3:60"),
        ("length 150 %: over the next one, the same note is ended first", dict(rate=2, length=150), C[:1] , "0:60*1 1:60*1 2:60*1 3:60"),
        ("length 150 % with two notes", dict(rate=2, length=150), C[:2], "0:60*1.5 1:64*1.5 2:60*1.5 3:64"),
        ("swing 100 %: half a step", dict(rate=5, swing=100), C, "0:60*1.2 1.5:64*.4 2:67*1.2 3.5:60*.4 4:64 5.5:67 6:60 7.5:64"),
        ("swing also when the first key is on an odd step", dict(rate=5, swing=100), [(0.5, 2, 60, 100)], "1.5:60*.4 2:60*1.2 3.5:60*.4"),
        ("fixed velocity", dict(rate=2, key_velocity=0, fixed=33), C, "0:60/33 1:64/33 2:67/33 3:60/33"),
        ("half of it", dict(rate=2, key_velocity=50, fixed=40), C, "0:60/70 1:64/65 2:67/60 3:60/70"),
        ("pattern: rest, tie and chord use up no note", dict(rate=5, steps=5, kinds=[NOTE, TIE, REST, CHORDS, NOTE]), C, "0:60*1.8 3:60 3:64 3:67 4:64 5:67*1.8"),
        ("velocity of the steps", dict(rate=5, steps=2, levels=[50, 127]), C, "0:60/50 1:64/114 2:67/40 3:60/127 4:64/45 5:67/102 6:60/50 7:64/114"),
        ("a tie over the end of the pattern", dict(rate=5, steps=3, kinds=[TIE, NOTE, NOTE]), C, "1:60 2:64*1.8 4:67 5:60*1.8 7:64*.8"),
        ("nothing but ties and rests is silent", dict(steps=2, kinds=[TIE, REST]), C, ""),
        ("a tie ends with the step when the keys are up", dict(rate=5, steps=8, kinds=[NOTE] + [TIE] * 7), [(0, 1.2, 60, 100)], "0:60*3"),
        ("the pattern begins with the chord", dict(rate=5, steps=3, levels=[100, 50, 50]), [(0, 1, 60, 100), (1, 2, 62, 100)], "0:60/100 1:60/50 2:62/100 3:62/50"),
        ("with the project: the pattern goes on", dict(rate=5, steps=3, levels=[100, 50, 50], project=1), [(0, 1, 60, 100), (1, 2, 62, 100)], "0:60/100 1:60/50 2:62/50 3:62/100"),
        ("a key added in between is in its place", dict(rate=5), [(0, 4, 60, 100), (0, 4, 67, 100), (0.9, 4, 64, 100)], "0:60 1:67 2:67 3:60 4:64 5:67 6:60 7:64"),
        ("a chord a little late gets its step, but is not moved forward", dict(rate=5), [(0.05, 2, 60, 100)], ".1:60*.7 1:60 2:60 3:60"),
        ("too late: the next step", dict(rate=5), [(0.3, 2, 60, 100)], "1:60 2:60 3:60"),
        ("too early waits for the step", dict(rate=5), [(0.45, 2, 60, 100)], "1:60 2:60 3:60"),
        ("latch: goes on without keys", dict(rate=5, latch=1), [(0, 0.4, 60, 100), (0, 0.4, 64, 100)], "0:60 1:64 2:60 3:64 4:60 5:64 6:60 7:64"),
        ("latch reset: a new chord takes away the old one", dict(rate=5, latch=1), [(0, 0.4, 60, 100), (0, 0.4, 64, 100), (1, 1.1, 50, 100), (1, 1.1, 53, 100)], "0:60 1:64 2:50 3:53 4:50 5:53 6:50 7:53"),
        ("latch transpose: one key moves the chord", dict(rate=5, latch=2), [(0, 0.4, 60, 100), (0, 0.4, 64, 100), (1, 1.1, 55, 100)], "0:60 1:64 2:55 3:59 4:55 5:59 6:55 7:59"),
        ("latch transpose: two keys are a new chord", dict(rate=5, latch=2), [(0, 0.4, 60, 100), (0, 0.4, 64, 100), (1, 1.2, 55, 100), (1, 1.2, 57, 100)], "0:60 1:64 2:55 3:57 4:55 5:57 6:55 7:57"),
        ("latch add", dict(rate=5, latch=3), [(0, 0.4, 60, 100), (1, 1.1, 55, 100), (2, 2.1, 55, 100)], "0:60 1:60 2:55 3:60 4:55 5:60 6:55 7:55"),
        ("latch through: later keys go to the instrument", dict(rate=5, latch=4), [(0, 0.4, 60, 100), (0.6, 0.7, 40, 33)], "0:60 1:60 1.2:40/33*.2 2:60 3:60 4:60 5:60 6:60 7:60"),
        ("off: the notes go through", dict(on=0), C[:1], "0:60/100*16"),
    ]  # fmt: skip
    with Midi(T) as m:
        m.project()
        for name, controls, notes, _ in cases:
            m.track(notes, **controls)
        found = m.render(4)
        for i, (name, controls, notes, expected) in enumerate(cases):
            step = RATES[list(RATES)[controls.get("rate", 8)]][0] * 24000
            begun = [e for e in found[i] if e[1] == ON]
            want = expected.split()
            good = len(want) == len(begun)
            for w, e in zip(want, begun):
                place, rest = w.split(":")
                rest, _, long = rest.partition("*")
                key, _, velocity = rest.partition("/")
                good = good and abs(e[0] - float(place) * step) < 2 and e[2] == int(key)
                good = good and (not velocity or e[3] == int(velocity))
                if long and good:
                    end = next(
                        (f[0] for f in found[i] if f[1] == OFF and f[2] == e[2] and f[0] > e[0]),
                        96000,
                    )
                    good = abs(end - e[0] - float(long) * step) < 40
            T.check(
                name,
                good,
                " ".join(f"{round((e[0]) / step, 3)}:{e[2]}/{e[3]}" for e in begun)
                + " ends "
                + str([(round(e[0] / step, 3), e[2]) for e in found[i] if e[1] == OFF][:6]),
            )
            # a render ends in the middle of a note
            wrong = [w for w in hanging(found[i]) if w[0] != "hangs"]
            T.check(name + ": each end has a beginning", not wrong, wrong[:3])
        # chance: other numbers other notes, the same numbers the same
        m.project()
        for controls in (dict(), dict(), dict(dice=2), dict(order=7), dict(order=7, dice=3)):
            m.track([(0, 16, k, 100) for k in (60, 62, 64, 65, 67)], **{"order": 6, **controls})
        m.track([(0, 16, 60, 100)], random=100)
        m.track([(0, 16, 60, 100)], random=10)
        a, b, c, once, once3, loud, less = ([e for e in x if e[1] == ON] for x in m.render(16))
        T.check("Random: the same dice give the same", a == b and len(a) == 64, apart(a, b))
        T.check("Random: other dice give another order", [e[2] for e in a] != [e[2] for e in c])
        T.check("Random: every key comes", {e[2] for e in a} == {60, 62, 64, 65, 67})
        for x in (once, once3):
            rounds = [sorted(e[2] for e in x[i : i + 5]) for i in range(0, 60, 5)]
            T.check(
                "Random Once: each round has each key once",
                all(q == [60, 62, 64, 65, 67] for q in rounds),
                rounds,
            )
            T.check(
                "Random Once: the rounds differ",
                len({tuple(e[2] for e in x[i : i + 5]) for i in range(0, 60, 5)}) > 6,
            )
        v = [e[3] for e in loud]
        T.check("random velocity: wide", min(v) < 50 and max(v) > 120 and len(set(v)) > 25, v)
        v = [e[3] for e in less]
        T.check(
            "random velocity: 10 % are 6 up or down", 93 <= min(v) < 97 and 103 < max(v) <= 107, v
        )


# ---------------- By chance ----------------


def by_chance(rand, beats):
    """controls and notes"""
    c = {
        "rate": rand.randrange(12),
        "order": rand.randrange(9),
        "range": rand.randint(1, 4),
        "inversions": rand.randrange(2),
        "length": rand.choice((1, 20, 50, 80, 99, 100, 101, 150, rand.randint(1, 150))),
        "swing": rand.choice((0, 0, 67, 100, rand.randrange(101))),
        "key_velocity": rand.choice((0, 50, 100)),
        "fixed": rand.randint(1, 127),
        "random": rand.choice((0, 30, 100)),
        "latch": rand.choice((0, 0, 1, 2, 3, 4)),
        "project": rand.randrange(2),
        "steps": rand.randint(1, 16),
        "dice": rand.randint(1, 99),
        "kinds": [rand.choice((NOTE, NOTE, NOTE, TIE, REST, CHORDS)) for _ in range(16)],
        "levels": [rand.randint(1, 127) for _ in range(16)],
    }
    notes = []
    free = {}  # when a key is up again
    t = 0
    while t < beats:
        exact = rand.random() < 0.6
        long = rand.choice((0.25, 0.5, 1, 2, 3)) * (1 if exact else rand.uniform(0.5, 1.2))
        for _ in range(rand.randint(1, 5)):
            key = rand.randint(30, 110)
            a = t if exact else max(0, t + rand.uniform(-0.05, 0.1))
            # a tick is the smallest step of a region
            a, b = round(a * 960) / 960, round((a + max(0.05, long)) * 960) / 960
            if free.get(key, -1) < a and b < beats:
                notes.append((a, b, key, rand.randint(1, 127)))
                free[key] = b
        t += rand.choice((0.25, 0.5, 1, 1, 2))
    # in the order in which a region has them
    return c, sorted(notes, key=lambda n: (n[0], n[2]))


def model(T, cases=60):
    rand = random.Random(SEED)
    with Midi(T, renderbsnew=512) as m:
        for bpm, sr in ((120, 48000), (133.7, 44100), (71.3, 96000)):
            m.project(bpm, sr)
            wanted = []
            for _ in range(cases // 3):
                c, notes = by_chance(rand, 16)
                m.track(notes, **c)
                wanted.append((c, notes))
            for (c, notes), found in zip(wanted, m.render(18)):
                want = in_order(Model(bpm, sr, **c).run(notes, 18))
                T.check(
                    f"{bpm} bpm, {sr} Hz: as in Python {c}",
                    near(want, found) is None,
                    (near(want, found), notes[:12]),
                )
                T.check(
                    f"  nothing sounds twice at once ({len(found)} events)",
                    not [w for w in hanging(found) if w[0] != "hangs"],
                    hanging(found)[:3],
                )
                if c["latch"] == 0:
                    T.check(
                        "  nothing hangs after the last key", not hanging(found), hanging(found)
                    )


# ---------------- Blocks and rates ----------------


def near(a, b, tolerance=1):
    """as apart(), but a place exactly between two samples may be rounded up or down"""
    if len(a) == len(b) and all(
        x[1:] == y[1:] and abs(x[0] - y[0]) <= tolerance for x, y in zip(a, b)
    ):
        return None
    return apart(a, b)


def blocks(T):
    rand = random.Random(SEED + 100)
    cases = [by_chance(rand, 8) for _ in range(24)]
    # a jump of the tempo, a ramp is not possible in a block anyway. 3/4 and 6/8: REAPER counts eighths there
    markers = ((4, 150, (4, 4)), (8, 90, (3, 4)), (11, 140, (6, 8)))
    results = {}
    for size in (512, 64, 333, 1024, 4096):
        with Midi(T, renderbsnew=size) as m:
            for name, bpm, sr, marks in (
                ("steady", 120, 48000, ()),
                ("steady", 97.3, 44100, ()),
                ("tempo", 120, 48000, markers[:2]),
            ):
                m.project(bpm, sr, marks)
                for c, notes in cases:
                    # with markers only what must not depend on the block: see "Facts" in midi-fx.md
                    m.track(notes, **c)
                found = m.render(10 if not marks else 14)
                first = results.setdefault((name, bpm), found)
                if name == "steady":
                    wrong = [near(a, b) for a, b in zip(first, found) if near(a, b)]
                    T.check(f"{sr} Hz, blocks of {size}: all as with 512", not wrong, wrong[:1])
                    continue
                # the same notes in the same order, late or early by at most a part of a block
                shape = lambda x: [e[2:] for e in x if e[1] == ON]
                same = sum(shape(a) == shape(b) for a, b in zip(first, found))
                T.check(
                    f"{name} markers, blocks of {size}: the same notes",
                    same >= (24 if size <= 512 else 20),
                    same,
                )
                for x in found:
                    T.check(
                        "  none twice, none without a beginning",
                        not [w for w in hanging(x) if w[0] != "hangs"],
                        hanging(x)[:3],
                    )
            # other time signatures change nothing for an arpeggio that began with a key. Chance does change: it counts from the place that REAPER gives
            plain = [
                (c | {"project": 0, "random": 0, "order": c["order"] % 6}, notes)
                for c, notes in cases
            ]
            both = []
            for marks in ((), [(q, 120, sig) for q, _, sig in markers]):
                m.project(120, 48000, marks)
                for c, notes in plain:
                    m.track(notes, **c)
                both.append(m.render(14))
            wrong = [near(a, b) for a, b in zip(*both) if near(a, b)]
            T.check(f"4/4, 3/4, 6/8, blocks of {size}: as without them", not wrong, wrong[:1])
    # a chord on a tempo marker or a change of the time signature begins there
    with Midi(T, renderbsnew=512) as m:
        m.project(120, 48000, markers)
        m.track([(a, a + 1, 60 + a, 100) for a in range(14)], rate=5)
        at = (
            float(m.L("return r.TimeMap2_QNToTime(0,4)..''")),
            float(m.L("return r.TimeMap2_QNToTime(0,8)..''")),
            float(m.L("return r.TimeMap2_QNToTime(0,11)..''")),
        )
        found = [e for e in m.render(14)[0] if e[1] == ON]
        for t, key in zip(at, (64, 68, 71)):
            first = next((e for e in found if e[2] == key), None)
            T.check(
                f"key {key} begins on its marker",
                first and abs(first[0] - t * 48000) < 2,
                (first, t * 48000),
            )
        T.check(
            "two steps for each quarter, also in 6/8",
            [e[2] for e in found] == [60 + i // 2 for i in range(28)],
            [e[2] for e in found],
        )


# ---------------- Playing ----------------


def live(T):
    chord = [(0, 7.9, k, 100) for k in (60, 64, 67)]
    with Midi(T, renderbsnew=512) as m:

        def play(seconds, at=0):
            m.L(f"r.SetEditCurPos({at},false,false) r.Main_OnCommand(1007,0)")
            time.sleep(seconds)

        def stop():
            m.L("r.Main_OnCommand(1016,0)")
            time.sleep(0.25)

        def on(events):
            return [e for e in events if e[1] == ON]

        m.project(120, 44100)
        cases = (
            {}, dict(order=6, random=50), dict(latch=1), dict(rate=9, swing=60, length=130, range=3), dict(project=1, kinds=[0, 1, 3, 2] * 4), dict(rate=0, length=150),
        )  # fmt: skip
        for c in cases:
            m.track(chord, **c)
        rendered = m.render(6)
        m.clear()
        play(2.5)
        stop()
        played = [m.events(i, True) for i in range(m.tracks)]
        for c, a, b in zip(cases, rendered, played):
            b = in_order(e[:4] for e in b if e[4] & 1)
            n = min(len(a), len(b)) - 4
            T.check(
                f"played as rendered {c}", n > 0 and near(a[:n], b[:n]) is None, near(a[:n], b[:n])
            )
        for c, b in zip(cases, played):
            T.check(
                "  stop: nothing hangs",
                not hanging(b, False) and not on([e for e in b if not e[4] & 1]),
                (hanging(b, False), b[-4:]),
            )
        T.check(
            "  a render after that is the same: nothing is left of the latched keys",
            m.render(6) == rendered,
        )

        m.clear()
        play(0.7)
        m.L("r.Main_OnCommand(1008,0)")
        time.sleep(0.3)
        # REAPER gives no blocks while it is paused, so the notes end when it goes on: nothing is heard until then
        before = [len(m.events(i)) for i in range(m.tracks)]
        m.L("r.Main_OnCommand(1008,0)")
        time.sleep(0.6)
        stop()
        for c, b in zip(cases, [m.events(i) for i in range(m.tracks)]):
            T.check(
                f"pause: goes on after it, nothing hangs {c}",
                len(on(b)) > 1 and not hanging(b, False),
                (len(b), hanging(b, False)),
            )
        T.check(
            "  some more notes", all(len(m.events(i)) > n + 1 for i, n in enumerate(before)), before
        )

        m.clear()
        play(0.6)
        for at in (3, 0.33, 1.5):
            m.L(f"r.SetEditCurPos({at},false,true)")
            time.sleep(0.4)
        stop()
        for c, b in zip(cases, [m.events(i) for i in range(m.tracks)]):
            T.check(
                f"three seeks: nothing hangs {c}",
                len(on(b)) > 2 and not hanging(b, False),
                hanging(b, False),
            )

        m.clear()
        m.L("r.GetSet_LoopTimeRange(true,true,0.5,1.5,false) r.GetSetRepeat(1)")
        play(3.8, 0.5)
        stop()
        m.L("r.GetSetRepeat(0) r.GetSet_LoopTimeRange(true,true,0,0,false)")
        for c, b in zip(cases, [m.events(i) for i in range(m.tracks)]):
            passes, last = [[]], 0
            for e in on(b):
                if e[0] < last or passes[-1] and e[:4] == passes[-1][0]:
                    passes.append([])
                passes[-1].append(e[:4])
                last = e[0]
            good = len(passes) >= 3 and (
                passes[0] == passes[1] or near(passes[0], passes[1]) is None
            )
            # a latched chord goes on over the end of the cycle: its first pass began with the first key
            T.check(
                f"cycle: each pass is the same {c}",
                good,
                (len(passes), passes[0][:3], passes[1][:3] if len(passes) > 1 else 0),
            )
            T.check("  nothing hangs", not hanging(b, False), hanging(b, False))

        m.clear()
        m.L("r.CSurf_OnPlayRateChange(1.7)")
        play(1.2)
        stop()
        m.L("r.CSurf_OnPlayRateChange(1)")
        b = m.events(0)
        T.check(
            "another speed: no step is missing",
            [e[2] for e in on(b)][:12] == [60, 64, 67] * 4 and not hanging(b, False),
            on(b)[:12],
        )

        # everything at once: controls, transport, tracks
        rand = random.Random(SEED + 7)
        m.project(120, 44100)
        for _ in range(6):
            c, notes = by_chance(rand, 16)
            m.track(notes, **c)
        m.clear()
        play(0.2)
        for _ in range(60):
            t = rand.randrange(6)
            m.L(
                rand.choice(
                    (
                        f"r.TrackFX_SetParamNormalized(r.GetTrack(0,{t}),0,{rand.randrange(48)},{rand.random()})",
                        f"r.TrackFX_SetParamNormalized(r.GetTrack(0,{t}),0,{rand.randrange(16)},{rand.random()})",
                        f"r.TrackFX_SetParam(r.GetTrack(0,{t}),0,0,{rand.randrange(2)})",
                        f"r.SetEditCurPos({rand.uniform(0, 7)},false,true)",
                        "r.Main_OnCommand(1008,0)",
                        "r.Main_OnCommand(1007,0)",
                        f"r.SetCurrentBPM(0,{rand.uniform(50, 220)},false)",
                    )
                )
            )
            time.sleep(rand.uniform(0.02, 0.15))
        stop()
        m.L("for i=0,5 do r.TrackFX_SetParam(r.GetTrack(0,i),0,0,0) end")
        time.sleep(0.2)
        for i in range(6):
            b = m.events(i)
            T.check(
                f"60 turns of everything, track {i + 1}: nothing hangs ({len(b)} events)",
                not hanging(b, False),
                hanging(b, False)[:4],
            )

        by_keys(T, m)


def by_keys(T, m):
    """a keyboard, while the project stands still"""
    m.project(120, 44100)
    m.track()
    m.L(
        "local t=r.GetTrack(0,0) for k,v in pairs{I_RECINPUT=4096+(62<<5),I_RECARM=1,I_RECMON=1} do r.SetMediaTrackInfo_Value(t,k,v) end"
    )
    time.sleep(0.2)

    def key(*notes, down=True):
        m.L(
            " ".join(
                f"r.StuffMIDIMessage(0,{ON if down else OFF},{k},{90 if down else 0})"
                for k in notes
            )
        )

    def param(n, v):
        m.L(f"r.TrackFX_SetParam(r.GetTrack(0,0),0,{n - 1},{v})")

    def heard(seconds=0.55):
        m.clear()
        time.sleep(seconds)
        return m.events(0)

    m.clear()
    key(60, 64)
    time.sleep(0.6)
    key(60, 64, down=False)
    time.sleep(0.2)
    b = m.events(0)
    keys = [e[2] for e in b if e[1] == ON]
    T.check(
        "standing still: plays held keys",
        4 <= len(keys) <= 6 and keys[:4] == [60, 64, 60, 64] and not hanging(b, False),
        b,
    )
    T.check("  and is silent after them", not heard(0.3))
    m.clear()
    m.L("r.StuffMIDIMessage(0,0xB0,1,77) r.StuffMIDIMessage(0,0xE0,3,70)")
    time.sleep(0.15)
    T.check(
        "controllers and pitch bend go through",
        [e[1:] for e in m.events(0)] == [(CC, 1, 77), (0xE0, 3, 70)],
        m.events(0),
    )
    param(SLIDERS["stopped"][0], 1)
    m.clear()
    key(60, 64)
    time.sleep(0.4)
    key(60, 64, down=False)
    time.sleep(0.15)
    b = m.events(0)
    T.check(
        "While Stopped, Pass Through: the keys themselves",
        [e[1:3] for e in b] == [(ON, 60), (ON, 64), (OFF, 60), (OFF, 64)],
        b,
    )
    param(SLIDERS["stopped"][0], 0)
    param(SLIDERS["latch"][0], 1)
    key(60)
    key(60, down=False)
    T.check("latched: goes on", len(heard()) >= 6)
    m.clear()
    param(16, 1)
    time.sleep(0.3)
    b = m.events(0)
    T.check(
        "Clear ends it and jumps back",
        not heard(0.3)
        and m.L("return r.TrackFX_GetParam(r.GetTrack(0,0),0,15)..''") == "0.0"
        and sum(1 if e[1] == ON else -1 for e in b) in (0, -1),
        b,
    )
    param(1, 0)
    time.sleep(0.1)
    m.clear()
    key(60)
    time.sleep(0.1)
    param(1, 1)
    time.sleep(0.2)
    key(60, down=False)
    time.sleep(0.2)
    b = m.events(0)
    T.check("switched on while a key goes through: it is ended", not hanging([e for e in b][:2]), b)

    # bypassed by REAPER: the script of the helper ends the note
    param(SLIDERS["latch"][0], 1)
    m.L(
        f"""quiet=dofile("{ROOT}/scripts/reapertino_midi_quiet.lua") local function go() if quiet then quiet(r.time_precise()) r.defer(go) end end go()"""
    )
    param(SLIDERS["length"][0], 150)
    param(SLIDERS["rate"][0], 0)
    for enable in (
        "r.TrackFX_SetEnabled(r.GetTrack(0,0),0,false)",
        "r.Undo_BeginBlock() r.TrackFX_SetEnabled(r.GetTrack(0,0),0,false) r.Undo_EndBlock('off',-1)",
    ):
        m.clear()
        key(60)
        key(60, down=False)
        time.sleep(0.4)
        T.check(
            "bypass: a note sounds", hanging(m.events(0), False) == [("hangs", 60)], m.events(0)
        )
        before = m.L("return r.Undo_CanUndo2(0) or ''")
        m.L(enable)
        T.until(
            "bypass: it is ended", lambda: not hanging(m.events(0), False), lambda: m.events(0), 2
        )
        time.sleep(0.6)
        T.check(
            "  the effect is still bypassed, and silent",
            m.L("return tostring(r.TrackFX_GetEnabled(r.GetTrack(0,0),0))") == "false"
            and not heard(0.3),
        )
        T.check(
            "  no undo step of its own", m.L("return r.Undo_CanUndo2(0) or ''") in (before, "off")
        )
        m.clear()
        key(50)
        key(50, down=False)
        time.sleep(0.15)
        T.check(
            "  keys go through it",
            [e[1:3] for e in m.events(0)] == [(ON, 50), (OFF, 50)],
            m.events(0),
        )
        m.L("r.TrackFX_SetEnabled(r.GetTrack(0,0),0,true)")
        time.sleep(0.3)
        T.check("  switched on again: silent until the next key", not heard(0.3))
    m.L("quiet=nil")


# ---------------- The small ones ----------------

SCALES = {  # as in effects/reapertino_transposer.jsfx, in the order of its menu
    "Chromatic": range(12), "Major": (0, 2, 4, 5, 7, 9, 11), "Minor": (0, 2, 3, 5, 7, 8, 10), "Harmonic Minor": (0, 2, 3, 5, 7, 8, 11), "Melodic Minor": (0, 2, 3, 5, 7, 9, 11),
    "Dorian": (0, 2, 3, 5, 7, 9, 10), "Phrygian": (0, 1, 3, 5, 7, 8, 10), "Lydian": (0, 2, 4, 6, 7, 9, 11), "Mixolydian": (0, 2, 4, 5, 7, 9, 10), "Locrian": (0, 1, 3, 5, 6, 8, 10),
    "Major Pentatonic": (0, 2, 4, 7, 9), "Minor Pentatonic": (0, 3, 5, 7, 10), "Major Blues": (0, 2, 3, 4, 7, 9), "Minor Blues": (0, 3, 5, 6, 7, 10), "Klezmer": (0, 1, 4, 5, 7, 8, 10),
    "Japanese": (0, 1, 5, 7, 8), "South-East Asian": (0, 1, 3, 7, 8),
}  # fmt: skip
CHORDS_OF_LIST = [
    None, (0, 12), (0, 7), (0, 4, 7), (0, 3, 7), (0, 2, 7), (0, 5, 7), (0, 3, 6), (0, 4, 8), (0, 4, 7, 9), (0, 3, 7, 9), (0, 4, 7, 10), (0, 4, 7, 11), (0, 3, 7, 10), (0, 3, 6, 10),
    (0, 3, 6, 9), (0, 4, 7, 14), (0, 4, 7, 11, 14), (0, 3, 7, 10, 14),
]  # fmt: skip


def inside(key):
    while key > 127:
        key -= 12
    return key + 12 * max(0, -(key // 12)) if key < 0 else key


def into_scale(key, steps, root):
    fits = [k for k in range(128) if (k - root) % 12 in steps]
    return min(fits, key=lambda k: (abs(k - key), k)) if fits else key


def begun(events):
    return [(e[0], e[2], e[3]) for e in events if e[1] == ON]


def small(T):
    every = [(k / 4, k / 4 + 0.2, k, 1 + k * 7 % 127) for k in range(128)]
    at = lambda k: k * 6000
    rand = random.Random(SEED)
    with Midi(T) as m:
        # ---- Transposer
        m.project()
        cases = [dict(s4=i, s3=(5 * i) % 12, s2=(i * 7) % 25 - 12, s5=i % 2) for i in range(17)]
        cases += [
            dict(s2=24),
            dict(s2=-24),
            dict(s4=17, **{f"s{i}": 0 for i in range(6, 18)}),
            dict(s4=17, s3=4, **{f"s{i}": int(i in (6, 10)) for i in range(6, 18)}),
            dict(s1=0, s2=5),
        ]
        for c in cases:
            m.track(every, TRANSPOSER, **c)
        for c, found in zip(cases, m.render(32)):
            number, root, by = c.get("s4", 0), c.get("s3", 0), c.get("s2", 0) * c.get("s1", 1)
            name = "User" if number == 17 else list(SCALES)[number]
            steps, base = (
                (SCALES[name], root)
                if number < 17
                else ([n for n in range(12) if c[f"s{n + 6}"]], 0)
            )
            to = (
                (lambda k: inside(into_scale(k, steps, base) + by))
                if c.get("s5")
                else (lambda k: into_scale(inside(k + by), steps, base))
            )
            want = [(at(k), to(k), v) for _, _, k, v in every]
            T.check(
                f"Transposer: {name}, root {root}, {by:+d}",
                begun(found) == want,
                apart(begun(found), want),
            )
            T.check("  all end", not hanging(found), hanging(found)[:3])

        # ---- Velocity Processor
        m.project()
        limit = lambda v: max(1, min(127, math.floor(v + 0.501)))
        cases = [
            ("Compress", dict(), lambda k, v: limit(v if v < 64 else 64 + (v - 64) / 2)),
            ("Expand, with Make-Up", dict(s4=50, s5=0.5, s6=-10), lambda k, v: limit((v if v < 50 else 50 + (v - 50) * 2) - 10)),
            ("Value/Range", dict(s2=1, s7=40, s8=90), lambda k, v: max(40, min(90, v))),
            ("Value/Range turned round is the same", dict(s2=1, s7=90, s8=40), lambda k, v: max(40, min(90, v))),
            ("a fixed value", dict(s2=1, s7=77, s8=77), lambda k, v: 77),
            ("Add/Scale", dict(s2=2, s9=-20, s10=150), lambda k, v: limit(v * 1.5 - 20)),
            ("Note Off leaves the beginnings", dict(s2=1, s7=77, s8=77, s3=1), lambda k, v: v),
            ("only some keys", dict(s2=1, s7=77, s8=77, s12=40, s13=50), lambda k, v: 77 if 40 <= k <= 50 else v),
            ("all but some keys", dict(s2=1, s7=77, s8=77, s12=50, s13=40), lambda k, v: v if 40 <= k <= 50 else 77),
            ("off", dict(s1=0, s2=1, s7=77, s8=77), lambda k, v: v),
        ]  # fmt: skip
        for _, c, _ in cases:
            m.track(every, VELOCITY, **c)
        for _ in range(2):
            m.track(every, VELOCITY, s2=1, s7=64, s8=64, s11=50)
        found = m.render(32)
        for (name, _, by), x in zip(cases, found):
            want = [(at(k), k, by(k, v)) for _, _, k, v in every]
            T.check("Velocity: " + name, begun(x) == want and not hanging(x), apart(begun(x), want))
        x, y = found[-2:]
        v = [e[2] for e in begun(x)]
        T.check(
            "Velocity: chance is the same each time, and 32 up or down at 50 %",
            x == y and 32 <= min(v) < 40 and 88 < max(v) <= 96,
            (min(v), max(v)),
        )

        # ---- Chord Trigger
        m.project()
        apart_keys = [(i, i + 0.5, 20 + 3 * i, 50 + i) for i in range(30)]
        cases = [dict(s3=i) for i in range(1, 19)] + [
            dict(s3=0),
            dict(s3=3, s4=30, s5=60),
            dict(s3=3, s6=-7),
            dict(s1=0),
            dict(s2=1),
            dict(s3=3, s6=48),
        ]
        for c in cases:
            m.track(apart_keys, CHORD, **c)
        # held keys whose chords share notes
        m.track([(0, 2, 60, 100), (1, 3, 64, 90)], CHORD, s3=3)
        found = m.render(32)
        for c, x in zip(cases, found):
            want = []
            for a, _, k, v in apart_keys:
                chord = CHORDS_OF_LIST[c.get("s3", 3)] or (0,)
                if c.get("s2"):
                    chord = ()  # nothing learned: silent
                elif c.get("s1") == 0 or not c.get("s4", 0) <= k <= c.get("s5", 127):
                    want.append((a * 24000, k, v))
                    continue
                keys = []
                for step in chord:
                    key = inside(k + step + c.get("s6", 0))
                    if key not in keys:
                        keys.append(key)
                want += [(a * 24000, key, v) for key in keys]
            T.check(
                f"Chord Trigger {c}",
                begun(x) == want and not hanging(x),
                (apart(begun(x), want), hanging(x)[:3]),
            )
        want = [
            (0, ON, 60),
            (0, ON, 64),
            (0, ON, 67),
            (1, OFF, 64),
            (1, ON, 64),
            (1, ON, 68),
            (1, ON, 71),
            (2, OFF, 60),
            (2, OFF, 67),
            (3, OFF, 64),
            (3, OFF, 68),
            (3, OFF, 71),
        ]
        x = [(e[0] / 24000, e[1], e[2]) for e in found[-1]]
        T.check(
            "two chords share a note: it is begun anew and ends with the second",
            sorted(x[:3]) == sorted(want[:3]) and sorted(x[3:]) == sorted(want[3:]),
            x,
        )

        # ---- by chance: nothing hangs, one after the other in one chain too
        m.project()
        for i in range(12):
            _, notes = by_chance(rand, 16)
            if i < 9:
                fx = (CHORD, TRANSPOSER, VELOCITY)[i % 3]
                m.track(
                    notes,
                    fx,
                    **{
                        f"s{n}": rand.randint(a, b)
                        for n, a, b in {
                            CHORD: ((3, 1, 18), (6, -48, 48)),
                            TRANSPOSER: ((2, -24, 24), (3, 0, 11), (4, 0, 17)),
                            VELOCITY: ((2, 0, 2), (3, 0, 2), (11, 0, 100)),
                        }[fx]
                    },
                )
            else:
                m.track(
                    notes,
                    (CHORD, ARP, TRANSPOSER, VELOCITY),
                    s3=rand.randint(1, 18),
                    s6=rand.randint(-12, 12),
                )
        for i, x in enumerate(m.render(20)):
            T.check(
                f"by chance {i}: {len(x)} events, none hangs",
                len(begun(x)) > 5 and not hanging(x, False),
                hanging(x, False)[:3],
            )
        learning(T, m)


PLAY, PAUSE, STOP = 1007, 1008, 1016  # REAPER's actions


def held(T):
    """the same key can begin twice and end once: after a pause REAPER sends the beginnings of held notes again"""
    # as it plays, and with the ways in which a key goes through
    cases = (
        ("Velocity Processor", VELOCITY, {}),
        ("Chord Trigger", CHORD, {}),
        ("Chord Trigger, off", CHORD, dict(s1=0)),
        ("Chord Trigger, a key outside of the range", CHORD, dict(s4=80)),
        ("Chord Trigger, while it learns", CHORD, dict(s7=1)),
        ("Transposer", TRANSPOSER, dict(s2=5)),
        ("Transposer, off", TRANSPOSER, dict(s1=0)),
        ("Arpeggiator, off", ARP, dict(on=0)),
        ("Arpeggiator, Latch: Through", ARP, dict(latch=4)),
    )
    with Midi(T) as m:
        m.project()
        for _, effect, controls in cases:
            m.track([(0, 3, 60, 100)], effect, **controls)
        for what, commands in (("a pause", (PAUSE, PAUSE)), ("Play while it plays", (PLAY,))):
            m.clear()
            m.L(f"r.SetEditCurPos(0,false,false) r.Main_OnCommand({PLAY},0)")
            time.sleep(0.4)
            for command in commands:
                m.L(f"r.Main_OnCommand({command},0)")
                time.sleep(0.3)
            time.sleep(1.5)
            m.L(f"r.Main_OnCommand({STOP},0)")
            time.sleep(0.3)
            for i, (name, _, _) in enumerate(cases):
                found = m.events(i)
                T.check(
                    f"{name}: a note that is held over {what} ends",
                    len(begun(found)) > 1 and not hanging(found, False),
                    found[-6:],
                )

        # two keyboards, or one that loses an end
        for name, effect, controls in cases:
            m.project(120, 44100)
            m.track((), effect, **controls)
            m.L(
                "local t=r.GetTrack(0,0) for k,v in pairs{I_RECINPUT=4096+(62<<5),I_RECARM=1,I_RECMON=1} do r.SetMediaTrackInfo_Value(t,k,v) end"
            )
            time.sleep(0.2)
            if controls.get("latch"):
                m.L("r.StuffMIDIMessage(0,0x90,40,90) r.StuffMIDIMessage(0,0x80,40,0)")
                time.sleep(0.1)
            m.clear()
            m.L("r.StuffMIDIMessage(0,0x90,60,90) r.StuffMIDIMessage(0,0x90,60,80)")
            time.sleep(0.15)
            m.L("r.StuffMIDIMessage(0,0x80,60,0)")
            time.sleep(0.15)
            # the latched key of the Arpeggiator goes on
            found = [e for e in m.events(0) if e[2] != 40]
            T.check(
                f"{name}: a key that begins twice ends once",
                begun(found) and not hanging(found, False),
                found,
            )

        # one region over the other: both begin and both end
        m.project()
        over = [(0, 2, 60, 100), (1, 3, 60, 90)]
        for effect, controls in ((TRANSPOSER, dict(s2=12)), (CHORD, dict(s3=1))):
            m.track([*over, (2.5, 5, 48, 70)], effect, **controls)
        for name, found in zip(("Transposer", "Chord Trigger"), m.render(6)):
            # the end that is left over belongs to a key whose note another key plays now
            end = [e[0] / 24000 for e in found if e[1] == OFF and e[2] == 60]
            T.check(
                f"{name}: a second end of a key does not cut the note of another key",
                end[-1:] == [5] and not [e for e in end if 2.5 < e < 5],
                (end, found),
            )


def learning(T, m):
    """Learn, with a keyboard; and the chords come back with the project"""
    m.project(120, 44100)
    m.track((), CHORD)
    m.L(
        "local t=r.GetTrack(0,0) for k,v in pairs{I_RECINPUT=4096+(62<<5),I_RECARM=1,I_RECMON=1} do r.SetMediaTrackInfo_Value(t,k,v) end"
    )
    time.sleep(0.2)

    def press(*keys):
        for state in (ON, OFF):
            m.L(
                " ".join(
                    f"r.StuffMIDIMessage(0,{state},{k},{90 if state == ON else 0})" for k in keys
                )
            )
            time.sleep(0.12)

    def param(n, v):
        m.L(f"r.TrackFX_SetParam(r.GetTrack(0,0),0,{n - 1},{v})")
        time.sleep(0.1)

    def heard(*keys):
        m.clear()
        press(*keys)
        x = m.events(0)
        return [e[2] for e in x if e[1] == ON], hanging(x)

    param(7, 1)
    press(48)
    press(50, 53, 57)
    param(7, 0)
    T.check(
        "Single, learned: the chord follows the key", heard(60) == ([62, 65, 69], []), heard(60)
    )
    T.check(
        "  the menu shows Learned",
        m.L("return r.TrackFX_GetParam(r.GetTrack(0,0),0,2)..''") == "0.0",
    )
    param(7, 1)
    press(48)
    down = lambda state: m.L(
        " ".join(f"r.StuffMIDIMessage(0,{state},{k},90)" for k in (52, 55)) + " return 1"
    )
    down(ON)
    time.sleep(0.12)
    param(7, 0)
    down(OFF)
    time.sleep(0.12)
    T.check(
        "Learn is switched off while the chord is still held: it is kept",
        heard(60) == ([64, 67], []),
        heard(60),
    )
    param(2, 1)
    param(7, 1)
    press(36)
    press(60, 64)
    press(67)  # the next key is a trigger already
    press(71, 74)
    param(7, 0)
    T.check(
        "Multi: each key has its own",
        (heard(36), heard(67)) == (([60, 64], []), ([71, 74], [])),
        (heard(36), heard(67)),
    )
    T.check("  a key without a chord is silent", heard(40) == ([], []), heard(40))
    m.L(
        "local t=r.GetTrack(0,0) local _,c=r.GetTrackStateChunk(t,'',false) r.TrackFX_Delete(t,0) r.SetTrackStateChunk(t,c,false)"
    )
    time.sleep(0.4)
    T.check(
        "saved and loaded: the chords are there",
        (heard(36), heard(67)) == (([60, 64], []), ([71, 74], [])),
        (heard(36), heard(67)),
    )


def files(T):
    """a JSFX takes capital and small letters for the same: a local "held" once hid the memory HELD, and nothing complained"""
    import re

    for name in (ARP, CHORD, TRANSPOSER, VELOCITY):
        text = open(f"{ROOT}/effects/{name}").read()
        T.check(
            f"{name}: REAPER and the menus know it by its name, which begins with what it is: a slot shows only a few letters",
            re.match(r"desc:(?!ReaPertino).+ \(ReaPertino\)\n", text),
        )
        numbers = [int(n) for n in re.findall(r"^slider(\d+):", text, re.M)]
        T.check(
            f"{name}: the sliders are numbered without gaps",
            numbers == list(range(1, len(numbers) + 1)),
            numbers,
        )
        for file in re.findall(r"^import (\S+)", text, re.M):
            path = f"{ROOT}/effects/{file}"
            text += open(path if os.path.exists(path) else f"{ROOT}/dist/panels/{file}").read()
        text = re.sub(
            r"^(slider\d+:|desc:|//|in_pin|out_pin|options|import).*", "", text, flags=re.M
        )
        text = re.sub(r"//.*|\"[^\"]*\"|'.'|#\w+", "", text)
        names = {}
        for word in re.findall(r"(?<![\w$])[A-Za-z_]\w*", text):
            names.setdefault(word.lower(), set()).add(word)
        twice = [sorted(n) for n in names.values() if len(n) > 1]
        T.check(f"{name}: no name in capital and in small letters", not twice, twice)


# ---------------- In a real installation: names, menus, Smart Controls, windows ----------------

OURS = {  # name on the slot -> (file, size of the window)
    "Arpeggiator": (ARP, (660, 372)),
    "Chord Trigger": (CHORD, (660, 262)),
    "Transposer": (TRANSPOSER, (620, 236)),
    "Velocity Processor": (VELOCITY, (620, 290)),
}
BACK = {
    "Arpeggiator": 49,
    "Chord Trigger": 8,
    "Transposer": 18,
    "Velocity Processor": 14,
}  # the slider that brings the drawing back
KEYBOARD_AT = {
    "Chord Trigger": (24, 157),
    "Transposer": (24, 193),
}  # its left end, below the black keys
PICTURES = os.environ.get("MIDI_FX_PICTURES")  # a folder for pictures to look at
BAR = 29  # height of what REAPER draws above the picture of a JSFX


def white_keys(path, x, y, width):
    """how many pixels wide each white key is in this row of a picture"""
    from PIL import Image

    row = Image.open(path).convert("L").crop((x, y, x + width, y + 1)).tobytes()
    return [len(key) for key in "".join("#" if v > 150 else " " for v in row).split()]


def window(T, look="dark13"):
    r = installed(variant=look)
    r.start()
    try:
        r.close_about()
        r.lua("reaper.InsertTrackAtIndex(0,true)")
        k = Keys(r.d, r)
        L = lambda code: r.lua("local r=reaper local t=r.GetTrack(0,0) " + code)
        value = lambda slider: float(L(f"return r.TrackFX_GetParam(t,0,{slider - 1})"))
        names_and_menus(T, L)
        for name, (file, (width, height)) in OURS.items():
            L(
                f'while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end r.TrackFX_AddByName(t,"JS:ReaPertino/{file}",false,-1) r.TrackFX_Show(t,0,3)'
            )
            time.sleep(0.8)
            left, top, right, bottom = (
                int(float(v))
                for v in L(
                    "local _,a,b,c,d=r.BR_Win32_GetWindowRect(r.TrackFX_GetFloatingWindow(t,0)) return a..' '..b..' '..c..' '..d"
                ).split()
            )
            T.check(
                f"{name}: the window has the size it is drawn for",
                (right - left, abs(bottom - top) - BAR) == (width, height),
                (left, top, right, bottom),
            )
            at = lambda x, y: (left + x, top + BAR + y)
            click = lambda x, y: (k.click(*at(x, y)), time.sleep(0.15))
            if PICTURES:
                r.shot(
                    f"{PICTURES}/{file[11:-5]}-{look}.png",
                    crop=f"{width}x{height + BAR}+{left}+{top}",
                )
            if name in KEYBOARD_AT:
                path = r.shot(r.dir + "/keyboard.png")
                x, y = at(*KEYBOARD_AT[name])
                keys = white_keys(path, x, y, width - 48)
                T.check(
                    f"{name}: there is a line between all white keys of the keyboard, C-2 to G8",
                    len(keys) == 75 and max(keys) - min(keys) <= 1,
                    keys,
                )
            click(23, 20)
            T.until(f"{name}: the button at the top switches it off", lambda: value(1) == 0)
            click(23, 20)
            T.until("  and on", lambda: value(1) == 1)
            if look == "dark13":
                BY_MOUSE[name](T, L, k, value, at, click)
            # the sliders, and back
            click(width - 108 + 42, height - 17)
            time.sleep(0.4)
            if PICTURES:
                r.shot(
                    f"{PICTURES}/{file[11:-5]}-{look}-sliders.png",
                    crop=f"{width}x{height + BAR}+{left}+{top}",
                )
            back = BACK[name]
            L(f"r.TrackFX_SetParam(t,0,{back - 1},1)")
            T.until("  the slider Back to the Drawing jumps back", lambda: value(back) == 0)
            time.sleep(0.4)
            was = value(1)
            click(23, 20)
            T.until("  and the drawing is there again", lambda: value(1) != was)
            click(23, 20)
            if name == "Arpeggiator" and look == "dark13":
                helper_ends_notes(T, L)
            if name == "Chord Trigger" and look == "dark13":
                closed_while_clicked(T, L, k, at)
            T.check("  no error", "error" not in str(r.windows()).lower(), r.windows())
    finally:
        r.stop()


def sounding(L):
    """how many notes sound, over all places in the shared memory (effects/reapertino_midi_notes.jsfx-inc)"""
    return float(
        L(
            'r.gmem_attach("ReaPertinoMidi") local n=0 for i=0,r.gmem_read(0) do n=n+r.gmem_read(16+4*i+1) end return n'
        )
    )


def helper_ends_notes(T, L):
    """the helper of the control bar runs in an installation: a bypassed effect gets its order from there"""
    L(
        "for k,v in pairs{I_RECINPUT=4096+(62<<5),I_RECARM=1,I_RECMON=1} do r.SetMediaTrackInfo_Value(t,k,v) end r.TrackFX_SetParam(t,0,1,0) r.TrackFX_SetParam(t,0,5,150) r.TrackFX_SetParam(t,0,10,1)"
    )
    time.sleep(0.3)
    L("r.StuffMIDIMessage(0,0x90,60,90) r.StuffMIDIMessage(0,0x80,60,0)")
    T.until("  latched, a note sounds", lambda: sounding(L) > 0)
    L("r.TrackFX_SetEnabled(t,0,false)")
    T.until(
        "  bypassed: the installed helper ends it", lambda: sounding(L) == 0, lambda: sounding(L)
    )
    T.check("  and it stays bypassed", L("return tostring(r.TrackFX_GetEnabled(t,0))") == "false")
    L(
        "r.TrackFX_SetEnabled(t,0,true) r.TrackFX_SetParam(t,0,15,1) r.SetMediaTrackInfo_Value(t,'I_RECARM',0)"
    )


def bypass(T):
    """an effect is bypassed while it plays: its notes end, and nothing else happens: no undo step more, and the other bypassed effects stay as they are"""
    with Midi(T, undomaxmem=100) as m:
        L = m.L
        m.project()
        # held for eight bars, and played one after the other
        held = [(0, 32, 60, 100)]
        line = [(i / 4, i / 4 + 0.2, 60 + i % 12, 100) for i in range(128)]
        m.track(held, ARP, rate=0, length=150)
        m.track(line, TRANSPOSER, s2=24)
        on = lambda i: L(f"return tostring(r.TrackFX_GetEnabled(r.GetTrack(0,{i}),0))") == "true"
        switch = lambda i, to: L(f"r.TrackFX_SetEnabled(r.GetTrack(0,{i}),0,{to})")
        undo_steps = lambda: L(
            "local n=0 while n<30 and r.Undo_CanUndo2(0) do r.Undo_DoUndo2(0) n=n+1 end return n"
        )
        switch(1, "false")
        L(
            f"""local quiet=dofile("{ROOT}/scripts/reapertino_midi_quiet.lua") local function run() quiet(r.time_precise()) r.defer(run) end run()
          r.Main_SaveProjectEx(0,"{m.r.dir}/bypass.rpp",0) r.Main_openProject("noprompt:{m.r.dir}/bypass.rpp")"""
        )
        time.sleep(1)

        def plays():
            """the project, until the note of the arpeggiator sounds"""
            m.clear()
            L("r.SetEditCurPos(0,false,false) r.Main_OnCommand(1007,0)")
            T.until("  a note sounds", lambda: hanging(m.events(0), False), timeout=8)

        for what, before, after in (
            ("bypassed", "", ""),
            ("bypassed in a pause", "r.Main_OnCommand(1008,0)", "r.Main_OnCommand(1008,0)"),
        ):
            plays()
            L(before)
            time.sleep(0.5)
            switch(0, "false")
            time.sleep(1)
            L(after)
            T.until(
                f"{what}: its note ends",
                # what the region plays itself goes on below: 60 is held from the beginning
                lambda: (128, 60) in [e[1:3] for e in m.events(0)],
                timeout=4,
            )
            time.sleep(0.8)
            T.check("  it stays bypassed", not on(0))
            high = [e for e in m.events(1) if e[1] == ON and e[2] >= 84]
            T.check("  the bypassed Transposer of another track is not woken", not high, high[:4])
            L("r.Main_OnCommand(1016,0)")
            time.sleep(0.3)
            L("r.Undo_DoUndo2(0)")
            time.sleep(0.3)
            T.check(
                "  one Undo switches it on again, and nothing else",
                on(0) and not on(1),
                (on(0), on(1)),
            )
            n = undo_steps()
            T.check("  that was the only undo step", n == "0", n)

        # by an impatient user
        plays()
        for i in range(12):
            switch(0, "false" if i % 2 == 0 else "true")
            time.sleep(0.13)
        time.sleep(1)
        T.check(
            "on and off again and again: as the user left it", on(0) and not on(1), (on(0), on(1))
        )
        L("r.Main_OnCommand(1016,0)")
        time.sleep(0.3)
        T.check("  nothing hangs", not hanging(m.events(0), False), hanging(m.events(0), False))

        # at the input of a track, while somebody plays
        L(
            f"""local t=r.GetTrack(0,0) r.TrackFX_SetOffline(t,0,true) INPUT=0x1000000
          r.TrackFX_AddByName(t,"{ARP}",true,-1) for k,v in pairs{{[1]=0,[5]=150,[10]=1}} do r.TrackFX_SetParam(t,INPUT,k,v) end
          for k,v in pairs{{I_RECINPUT=4096+(62<<5),I_RECARM=1,I_RECMON=1}} do r.SetMediaTrackInfo_Value(t,k,v) end"""
        )
        time.sleep(0.5)
        L("r.StuffMIDIMessage(0,0x90,60,90) r.StuffMIDIMessage(0,0x80,60,0)")
        T.until("at the input: a note sounds", lambda: sounding(L) > 0, lambda: sounding(L))
        L("r.TrackFX_SetEnabled(r.GetTrack(0,0),INPUT,false)")
        T.until("  bypassed: it ends", lambda: sounding(L) == 0, lambda: sounding(L))
        off = L("return tostring(r.TrackFX_GetEnabled(r.GetTrack(0,0),INPUT))")
        T.check("  it stays bypassed", off == "false", off)


def names_and_menus(T, L):
    found = L(
        f"""P=dofile("{ROOT}/scripts/reapertino_plugins.lua") local o={{}} for _,p in ipairs(P.all()) do if p.name:find("ReaPertino") or p.name:lower():find("reapertino_") then o[#o+1]=p.name.."="..p.category end end return table.concat(o,"|")"""
    ).split("|")
    want = sorted(f"JS: {n} (ReaPertino)" for n in OURS)
    T.check(
        "REAPER finds the four, all are MIDI effects, and no shared file is among them",
        sorted(f.split(" [")[0].split("=")[0] for f in found if f.endswith("=MIDI")) == want
        and not any("inc" in f or "notes" in f or "drawing" in f for f in found),
        found,
    )
    # the menu of the MIDI FX field, as the inspector makes it
    menu = L(f"""local shown local none=setmetatable({{}},{{__index=function() return 0 end}})
      local inspector={{plugins=P,eq={{}},U={{c=none,mouse={{}},px=function(x) return x end,menu=function(m) shown=m end,change=function(_,f) f() end}},
        common={{SLOT=17,ROUND=3,can_change_plugins=function() return true end}}}}
      local slots=dofile("{ROOT}/scripts/reapertino_inspector_slots.lua")(inspector) slots=slots or inspector.slots
      slots.open_midi_effect_menu(t,0,0,0) MENU=shown local o={{}} for _,e in ipairs(shown) do o[#o+1]=e[1] end return table.concat(o,"|")""").split(
        "|"
    )
    T.check(
        "the menu of the field MIDI FX: ours first, without our name",
        menu[:5] == [*sorted(OURS), "-"],
        menu,
    )
    for i, (name, (file, _)) in enumerate(sorted(OURS.items())):
        got = L(
            f"while r.TrackFX_GetCount(t)>0 do r.TrackFX_Delete(t,0) end MENU[{i + 1}][2]() local n=P.slot_name(t,0) r.TrackFX_Show(t,0,2) return n..' '..r.TrackFX_GetCount(t)"
        )
        T.check(
            f"  {name}: chosen, it is there, and the slot shows its name", got == f"{name} 1", got
        )
        got = L(f"""local E=dofile("{ROOT}/scripts/reapertino_smart_engine.lua") local b=E.layout(t).blocks[1] local bad,n={{}},0
          for _,g in ipairs(b.groups) do for _,c in ipairs(g) do n=n+1 local p=c.maps[1].p local _,name=r.TrackFX_GetParamName(t,0,p)
            if name~=c.maps[1].name then bad[#bad+1]=c.label.." turns "..name end
            local now=r.TrackFX_GetParamNormalized(t,0,p) if math.abs(now-E.normal(t,c))>.002 then bad[#bad+1]=c.label.." is "..now.." and not "..E.normal(t,c) end
            if c.kind~="knob" then local s=E.steps(t,0,p) if not s or #s<2 then bad[#bad+1]=c.label.." has no steps" end end end end
          return b.source.." "..n.." "..table.concat(bad,"; ")""").split(" ", 2)
        T.check(
            "  Smart Controls: a prepared layout, all controls are there and stand on their normal values",
            got[0] == "prepared" and int(got[1]) >= 3 and got[2] == "",
            got,
        )


def arp_by_mouse(T, L, k, value, at, click):
    click(118, 74)
    T.until("Arpeggiator: a click on the order", lambda: value(3) == 2)
    k.drag(*at(56, 136), *at(56, 176))
    T.until("  a knob, dragged down", lambda: value(6) < 60, lambda: value(6))
    k.click(*at(56, 136))
    k.click(*at(56, 136))
    x = 24 + 612 / 16 * 2.5
    k.drag(*at(x, 230), *at(x, 290))
    T.until("  the bar of a step", lambda: value(35) < 70, lambda: value(35))


def chord_by_mouse(T, L, k, value, at, click):
    white = 612 / 75
    click(520, 73)
    T.until("Chord Trigger: Learn", lambda: value(7) == 1)
    click(24 + white * 35.5, 155)
    # C3 E3 below become its chord: taken out of and put into Major
    click(24 + white * 36.5, 215)
    T.until("  a click below makes the chord from the list a learned one", lambda: value(3) == 0)
    click(520, 73)
    T.until("  Learn off", lambda: value(7) == 0)


def closed_while_clicked(T, L, k, at):
    """a key is held with the mouse in the window of the Chord Trigger, and the window is closed"""
    k.move(*at(330, 155))
    time.sleep(0.2)
    k.button(1, 1)
    T.until("Chord Trigger: a clicked key sounds", lambda: sounding(L) > 0)
    L("r.TrackFX_Show(t,0,2)")
    T.until("  the window is closed: its chord ends", lambda: sounding(L) == 0, lambda: sounding(L))
    k.button(1, 0)


def transposer_by_mouse(T, L, k, value, at, click):
    white = 200 / 7
    click(396 + white * 1.5, 138)
    T.until(
        "Transposer: a click on the scale makes it the user's own",
        lambda: (value(4), value(8), value(6)) == (17, 0, 1),
        lambda: (value(4), value(8), value(6)),
    )
    k.drag(*at(72, 88), *at(72, 58))
    T.until("  the knob", lambda: value(2) > 3, lambda: value(2))


def velocity_by_mouse(T, L, k, value, at, click):
    k.drag(*at(362, 140), *at(362, 110))
    T.until(
        "Velocity Processor: the ratio moves in tenths",
        lambda: value(5) > 2 and abs(value(5) * 10 - round(value(5) * 10)) < 1e-6,
        lambda: value(5),
    )
    k.drag(*at(340, 224), *at(340, 200))
    T.until("  the lowest key", lambda: value(12) > 0, lambda: value(12))


BY_MOUSE = {
    "Arpeggiator": arp_by_mouse,
    "Chord Trigger": chord_by_mouse,
    "Transposer": transposer_by_mouse,
    "Velocity Processor": velocity_by_mouse,
}


PARTS = {
    "window": lambda T: window(T, *sys.argv[2:3]),
    "files": files,
    "arp": by_hand,
    "model": model,
    "blocks": blocks,
    "live": live,
    "small": small,
    "held": held,
    "bypass": bypass,
}


def main():
    T = Report("midi fx " + PART)
    PARTS[PART](T)
    return T.end()


if __name__ == "__main__":
    sys.exit(main())
