#!/usr/bin/env python3
"""Pictures and film for the website, taken from a real REAPER with a real project (lab/song.lua):  python3 lab/pictures.py OUT [names]
Double resolution (screen 3840x2160, REAPER at 200 %). Needs a finished build (build.py) and, for the synths in the project, the free plug-ins in ~/.vst3 (without them ReaSynth takes their place)."""

import array, math, os, random, re, shutil, subprocess, sys, time, wave

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT + "/tests", HERE]
from common import *

SR = 16000
BAR = 60 / 118 * 4
SYNTHS = ["Surge XT", "Dexed", "Vital", "Odin2", "Six Sines"]


def save(p, a):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    m = max(1e-9, max(map(abs, a)))
    k = 26000 / m
    with wave.open(p, "wb") as w:
        w.setparams((1, 2, SR, 0, "NONE", ""))
        w.writeframes(array.array("h", (int(x * k) for x in a)).tobytes())


def drums(d):
    R = random.Random(1)
    n = lambda s: range(int(s * SR))
    noise = lambda: R.uniform(-1, 1)
    f = 0
    o = []
    for i in n(0.45):
        t = i / SR
        f += (48 + 150 * math.exp(-t * 38)) / SR
        o.append(math.sin(math.tau * f) * math.exp(-t * 9))
    save(d + "/Kick.wav", o)
    save(
        d + "/Snare.wav",
        [
            (
                math.sin(math.tau * 190 * i / SR) * math.exp(-i / SR * 28) * 0.7
                + noise() * math.exp(-i / SR * 17)
            )
            for i in n(0.35)
        ],
    )
    for name, q, l in (("Hi-Hat", 60, 0.12), ("Shaker", 34, 0.14)):
        a = [noise() for _ in n(l)]
        save(
            f"{d}/{name}.wav",
            [
                (a[i] - a[i - 1])
                * math.exp(-i / SR * q)
                * (1 if name == "Hi-Hat" else min(1, i / SR * 60))
                for i in range(1, len(a))
            ],
        )


def voice(p, bars, seed, busy, notes, rough=0.12, gap=0.34):
    """something that sounds and looks like a sung or played take: phrases of syllables with an attack, a body and breath between them"""
    R = random.Random(seed)
    a = [0.0] * int(bars * BAR * SR)
    t = 0.12
    while t < bars * BAR - 0.6:
        for _ in range(R.randint(3, busy)):
            l = R.uniform(0.16, 0.62)
            h = R.uniform(0.35, 1.0)
            f0 = R.choice(notes)
            ph = 0
            st = int(t * SR)
            n = int(l * SR)
            top = R.uniform(0.03, 0.09)
            for i in range(min(n, len(a) - st)):
                u = i / n
                e = min(1, u / top) * (1 - u) ** 0.55 * (1 - 0.25 * math.sin(u * 9 + f0))
                ph += f0 * (1 + 0.012 * math.sin(i / SR * 36)) / SR
                x = math.tau * ph
                a[st + i] += (
                    h
                    * e
                    * (
                        math.sin(x)
                        + 0.55 * math.sin(2 * x + 0.4)
                        + 0.4 * math.sin(3 * x)
                        + 0.22 * math.sin(5 * x)
                        + rough * R.uniform(-1, 1)
                    )
                )
            t += l * R.uniform(0.82, 1.04)
            if t > bars * BAR - 0.7:
                break
        t += R.uniform(gap * 0.6, gap * 1.8)
    save(p, a)


def takes(d):
    m = lambda *p: [440 * 2 ** ((x - 69) / 12) for x in p]
    drums(d)
    voice(d + "/vocal1.wav", 8, 3, 7, m(60, 63, 65, 67, 68), gap=0.45)
    voice(d + "/vocal2.wav", 8, 11, 9, m(65, 67, 68, 72, 75), gap=0.3)
    voice(d + "/vocal3.wav", 4, 5, 5, m(60, 63, 67), gap=0.7)
    voice(d + "/back.wav", 8, 21, 6, m(60, 63, 65, 68), gap=0.8)
    for n, s, k in (("guitar1", 31, (41, 48, 51, 53, 56)), ("guitar2", 32, (41, 48, 53, 56, 60))):
        voice(f"{d}/{n}.wav", 8, s, 12, m(*k), rough=0.3, gap=0.08)


class Studio:
    """REAPER with the song, 1920x1080 points at double resolution. theme: dark13, classic or None for REAPER as it comes"""

    def __init__(s, theme="dark13", song=None, dock=398, offset=0, prepare=None):
        ini = {
            "dockheight": dock * 2,
            "diskcheck": 0,
            "undomaxmem": 100,
            "mixwnd_vis": 1,
            "mixwnd_dock": 1,
        }
        k = dict(size=(3840, 2160), scale=2.0)
        s.r = r = (
            installed(offset, variant=theme, ini=ini, **k)
            if theme
            else lab(offset, ini={**ini, "dockheight": 640}, **k)
        )
        h = r.dir + "/home"
        os.makedirs(h + "/.vst3")
        for p in SYNTHS:
            q = os.path.expanduser(f"~/.vst3/{p}.vst3")
            if os.path.isdir(q):
                os.symlink(q, f"{h}/.vst3/{p}.vst3")
        t = open(r.dir + "/reaper.ini").read()
        open(r.dir + "/reaper.ini", "w").write(
            re.sub(r"(?m)^vstpath64=.*", f"vstpath64={h}/.vst3", t)
        )
        takes(r.dir + "/audio") if not song else shutil.copytree(song + "/audio", r.dir + "/audio")
        prepare and prepare(r)
        r.start()
        r.close_about()
        s.k = Keys(r.d, r)
        s.L = lambda c, t=60: r.lua("local r=reaper " + c, timeout=t)
        print(
            r.lua(open(HERE + "/song.lua").read(), timeout=90)
            if not song
            else s.L('r.Main_openProject("noprompt:' + song + '/song.rpp")'),
            flush=True,
        )

    def __enter__(s):
        return s

    def __exit__(s, *a):
        s.r.stop()

    def cmd(s, c):
        s.L(
            f'r.Main_OnCommand(r.NamedCommandLookup("{c}"),0)'
            if isinstance(c, str)
            else f"r.Main_OnCommand({c},0)"
        )
        time.sleep(1.2)

    def panel(s, n, on=True):
        c = "_RSREAPERTINO_" + n
        if (s.L(f'return r.GetToggleCommandState(r.NamedCommandLookup("{c}"))')[:1] == "1") != on:
            s.cmd(c)

    def view(s, a=1, b=37):
        s.L(f"r.GetSet_ArrangeView2(0,true,0,0,{(a - 1) * BAR},{(b - 1) * BAR}) r.UpdateArrange()")
        time.sleep(0.5)

    def cursor(s, bar):
        s.L(f"r.SetEditCurPos({(bar - 1) * BAR},false,false)")

    def shot(s, p, crop=None):
        s.k.move(1900 * 2, 1078 * 2)
        time.sleep(0.4)
        s.r.shot(p, crop)
        print(p, flush=True)


TOP = 34  # the menu bar of REAPER is cut off
FULL = f"3840x{2160 - TOP}+0+{TOP}"


def select(s, track, item=None):
    s.L(
        'local t for i=0,r.CountTracks(0)-1 do local x=r.GetTrack(0,i) local _,n=r.GetTrackName(x) if n=="'
        + track
        + '" then t=x end end r.SetOnlyTrackSelected(t) r.SelectAllMediaItems(0,false) '
        + (
            f"r.SetMediaItemSelected(r.GetTrackMediaItem(t,{item}),true)"
            if item is not None
            else ""
        )
        + " r.UpdateArrange()"
    )
    time.sleep(0.6)


def play(s, bar):
    s.L(f"r.SetEditCurPos({(bar - 1) * BAR},false,true) r.OnPlayButton()")


def playing(s, out, name, bar, sec=2.2):
    """a picture while the song plays, so the meters show something"""
    s.k.move(1900 * 2, 1078 * 2)
    play(s, bar)
    time.sleep(sec)
    s.r.shot(f"{out}/{name}.png", FULL)
    s.L("r.OnStopButton()")


def film(s, out, name, bar, bars):
    """so many bars while the cycle goes round, so the film starts again without a jump"""
    s.L(
        f'r.SNM_SetIntConfigVar("vuupdfreq",60) r.GetSet_LoopTimeRange(true,true,{(bar - 1) * BAR},{(bar - 1 + bars) * BAR},false)'
    )
    s.k.move(1900 * 2, 1078 * 2)
    play(s, bar)
    time.sleep(bars * BAR - 1)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "x11grab",
            "-framerate",
            "60",
            "-video_size",
            f"3840x{2160 - TOP}",
            "-draw_mouse",
            "0",
            "-i",
            f"{s.r.d}+0,{TOP}",
            "-t",
            f"{bars * BAR:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-qp",
            "8",
            "-pix_fmt",
            "yuv420p",
            f"{out}/{name}.mkv",
        ],
        env=s.r.env,
        check=True,
    )
    s.L("r.OnStopButton()")


def hero(out, name):
    """tracks and mixer, still and film. The film is four bars long and starts again without a jump"""
    with Studio("dark13", dock=300) as s:
        s.view()
        time.sleep(1)
        playing(s, out, "hero", 19)
        film(s, out, name, 17, 4)


def classic(out, name):
    with Studio("classic", dock=300) as s:
        s.view()
        time.sleep(1)
        playing(s, out, name, 19)


def stock(out, name):
    """the same song in REAPER as it comes"""
    with Studio(None) as s:
        s.view()
        time.sleep(1)
        playing(s, out, name, 19)


def steps(out, name):
    with Studio("dark13") as s:
        s.view(15, 31)
        s.L(f'''PE=dofile("{ROOT}/scripts/reapertino_pattern.lua") local t=r.GetTrack(0,0) local it=r.CreateNewMIDIItemInProj(t,{16 * BAR},{24 * BAR},false) local k=r.GetActiveTake(it) r.GetSetMediaItemTakeInfo_String(k,"P_NAME","Main Beat",true) r.SetMediaItemInfo_Value(it,"B_LOOPSRC",1)
          PE.write(k,PE.decode([==[1|len=16;rate=240;mode=fwd;swing=54;div=240;ch=10;seed=5;ids=20|id=1;kind=note;num=36;name=Kick:1x,5x,9x,13x,16x|id=2;kind=note;num=38;name=Snare:5x,13x|id=3;kind=note;num=39;name=Clap:5x,13x,15x|id=4;kind=note;num=42;name=Hi-Hat:1x,2x,3x,5x,6x,7x,9x,10x,11x,13x,14x,15x|id=5;kind=note;num=46;name=Open%20Hat:4x,8x,12x,16x|id=6;kind=note;num=70;name=Shaker:1x,2x,3x,4x,5x,6x,7x,8x,9x,10x,11x,12x,13x,14x,15x,16x|id=7;kind=note;num=56;name=Cowbell:3x,6x,11x,14x]==]))''')
        select(s, "Drums", 0)
        s.panel("STEPS")
        time.sleep(1.5)
        s.cursor(17)
        playing(s, out, name, 17, 1.6)
        film(s, out, name, 17, 2)


def smart(out, name):
    with Studio("dark13") as s:
        s.view(1, 33)
        select(s, "Sub Bass", 1)
        s.panel("SMART")
        time.sleep(1.5)
        s.L(f'''local E=dofile("{ROOT}/scripts/reapertino_smart_engine.lua") local t=r.GetSelectedTrack(0,0) local function ctl(l,n) n=n or 1 for _,b in ipairs(E.layout(t).blocks) do for _,g in ipairs(b.groups) do for _,c in ipairs(g) do if c.label==l then n=n-1 if n==0 then return c end end end end end end
          E.pick(t,ctl("Type"),.066) for _,q in ipairs{{{{"Shape",.62}},{{"Voices",.3}},{{"Unison Detune",.4}},{{"Cutoff",.42}},{{"Resonance",.35}},{{"Env Amount",.72}},{{"Attack",.12}},{{"Sustain",.45}},{{"Decay",.5}},{{"Release",.35}},{{"Decay",.55,2}},{{"Sustain",.6,2}},{{"Portamento",.2}}}} do local c=ctl(q[1],q[3]) if c then E.jump(t,c,q[2]) end end''')
        time.sleep(1.5)
        playing(s, out, name, 17, 1.2)


def piano(out, name):
    with Studio("dark13") as s:
        s.view(9, 31)
        select(s, "Synth Lead", 1)
        s.cursor(17)
        s.k.press("p")
        time.sleep(2.5)
        s.L("for i=1,5 do r.MIDIEditor_OnCommand(r.MIDIEditor_GetActive(),40111) end")
        time.sleep(0.8)
        playing(s, out, name, 18, 0.8)


def library(out, name):
    def sounds(r):
        h = r.dir + "/home/.local/share"
        os.makedirs(h)
        os.symlink(os.path.expanduser("~/.local/share/surge-xt"), h + "/surge-xt")

    with Studio("dark13", dock=300, prepare=sounds) as s:
        s.view(1, 31)
        select(s, "Synth Lead", 1)
        s.panel("LIBRARY")
        time.sleep(8)
        s.shot(f"{out}/{name}.png", FULL)


LOOPS = {
    "Drums": [
        "Midnight Groove 118bpm",
        "Dusty Break 92bpm",
        "Tape Kit 104bpm",
        "Neon Shuffle 122bpm",
        "Brushes 88bpm",
        "Warehouse 126bpm",
    ],
    "Bass": ["Rubber Bass 118bpm Fm", "Low Tide 92bpm Am", "Analog Pulse 120bpm Cm"],
    "Synth": [
        "Glass Arp 118bpm Fm",
        "Slow Bloom 90bpm Ab",
        "Night Bus 110bpm Dm",
        "Polar Pad 118bpm Db",
    ],
    "Guitar": ["Palm Mute 118bpm Fm", "Clean Chorus 100bpm C"],
    "Vocals": ["Ooh Stack 118bpm Ab", "Breathy Hook 104bpm Fm"],
    "Piano": ["Felt Chords 82bpm Eb", "House Piano 122bpm Cm"],
    "Strings": ["Slow Swell 76bpm Fm"],
}


def loops(out, name):
    def files(r):
        i = 0
        for d, l in LOOPS.items():
            for n in l:
                bpm = int(re.search(r"(\d+)bpm", n)[1])
                i += 1
                p = f"{r.dir}/home/Loops/{d}/{n}.wav"
                a = [0.0] * round(16 * 60 / bpm * SR)
                R = random.Random(i)
                for q in range(32):
                    if R.random() < 0.72 or q % 8 == 0:
                        st = round(q / 32 * len(a))
                        f = R.choice((55, 110, 165, 220))
                        l2 = int(SR * R.uniform(0.08, 0.3))
                        for x in range(min(l2, len(a) - st)):
                            a[st + x] += (
                                math.sin(math.tau * f * x / SR)
                                * math.exp(-x / l2 * 4)
                                * R.uniform(0.7, 1)
                            )
                save(p, a)

    with Studio("dark13", dock=300, prepare=files) as s:
        s.view(1, 31)
        select(s, "Electric Guitar", 1)
        s.panel("LOOPS")
        time.sleep(6)
        s.shot(f"{out}/{name}.png", FULL)


def lists(out, name):
    with Studio("dark13", dock=300) as s:
        s.view(1, 31)
        select(s, "Synth Lead", 1)
        s.panel("LISTS")
        time.sleep(2)
        s.cursor(17)
        s.shot(f"{out}/{name}.png", FULL)


MICS = (
    ("Kick In", (214, 92, 74)),
    ("Snare Top", (222, 164, 62)),
    ("Overheads", (86, 140, 206)),
    ("Room", (110, 170, 104)),
)


def flex(out, name):
    """four bars of drums over four microphones, played by a human and moved to the grid"""

    def files(r):
        R = random.Random(9)
        d = r.dir + "/audio"
        one = {}
        for n in ("Kick", "Snare", "Hi-Hat"):
            # the end of a sound cut off would be a hit of its own
            with wave.open(f"{d}/{n}.wav") as w:
                x = array.array("h", w.readframes(w.getnframes()))
                one[n] = [v / 32768 * min(1, (len(x) - i) / len(x) * 3) for i, v in enumerate(x)]
        hits = [
            (b * 16 + q, n, v)
            for b in range(4)
            for n, l in (
                ("Kick", ((0, 1), (7, 0.8), (10, 0.95)) + (((13, 0.7),) if b % 2 else ())),
                ("Snare", ((4, 1), (12, 1)) + (((9, 0.22), (15, 0.3)) if b % 2 else ((6, 0.2),))),
                ("Hi-Hat", tuple((i, 0.5 if i % 4 else 0.8) for i in range(0, 16, 2))),
            )
            for q, v in l
        ]
        level = {
            "Kick In": (1, 0.05, 0.02),
            "Snare Top": (0.07, 1, 0.09),
            "Overheads": (0.22, 0.6, 0.8),
            "Room": (0.5, 0.55, 0.28),
        }
        late = [R.gauss(3, 9.5) / 1000 for _ in range(64)]
        for n, _ in MICS:
            a = [0.0] * int(4 * BAR * SR)
            far = {"Overheads": 0.003, "Room": 0.009}.get(n, 0)
            tail = n == "Room"
            for q, k, v in hits:
                g = level[n][("Kick", "Snare", "Hi-Hat").index(k)] * v
                st = int((q * BAR / 16 + max(-q, late[q]) + far) * SR)
                for m, (dt, x) in enumerate(
                    ((0, 1), (0.031, 0.34), (0.057, 0.22), (0.093, 0.13)) if tail else ((0, 1),)
                ):
                    for i, y in enumerate(one[k]):
                        j = st + int(dt * SR) + i
                        if j < len(a):
                            a[j] += y * g * x
            save(f"{d}/{n}.wav", a)

    with Studio("dark13", prepare=files) as s:
        for i, (n, c) in enumerate(MICS):
            s.L(f'''r.InsertTrackAtIndex({i},true) local t=r.GetTrack(0,{i}) r.GetSetMediaTrackInfo_String(t,"P_NAME","{n}",true) r.SetTrackColor(t,r.ColorToNative({c[0]},{c[1]},{c[2]})) local it=r.AddMediaItemToTrack(t) local k=r.AddTakeToMediaItem(it)
              r.SetMediaItemTake_Source(k,r.PCM_Source_CreateFromFile([[{s.r.dir}/audio/{n}.wav]])) r.GetSetMediaItemTakeInfo_String(k,"P_NAME","{n}",true) r.SetMediaItemInfo_Value(it,"D_POSITION",{16 * BAR}) r.SetMediaItemInfo_Value(it,"D_LENGTH",{4 * BAR})''')
        s.view(16, 22)
        s.cmd(40047)
        s.L(
            "r.SelectAllMediaItems(0,false) for i=0,3 do local t=r.GetTrack(0,i) r.SetMediaItemSelected(r.GetTrackMediaItem(t,0),true) if i==0 then r.SetOnlyTrackSelected(t) end end r.UpdateArrange()"
        )
        s.cursor(17)
        s.panel("FLEX")
        time.sleep(5)
        s.shot(f"{out}/{name}-played.png", FULL)
        s.k.click(2 * 596, 2 * (1080 - 398 + 20))
        time.sleep(1.5)
        s.shot(f"{out}/{name}.png", FULL)


def newtracks(out, name):
    with Studio("dark13", dock=300) as s:
        s.view()
        s.panel("NEW_TRACKS")
        time.sleep(2)
        s.shot(f"{out}/{name}.png", FULL)


def main():
    out = os.path.abspath(sys.argv[1])
    os.makedirs(out, exist_ok=True)
    for n in (
        sys.argv[2:]
        or "hero classic stock steps smart piano library loops lists newtracks flex".split()
    ):
        globals()[n](out, n)


if __name__ == "__main__":
    main()
